#!/usr/bin/env python3
"""
Pull the inventories of a source OCS Inventory backend into a destination one.

Both sides are only reached through their REST API, and every connection is
opened by the host running the script. See README.md for the setup.

Every setting is read from the command line, then from the environment variable
of the same name: --src-url or SRC_URL. Run with --help for the list.
"""

import argparse
import json
import logging
import os
import ssl
import sys
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.request import Request, urlopen

LOGGER = logging.getLogger("ocspull")

CREDENTIALS = ("url", "user", "password")
BASE_FIELDS = (
    "name",
    "description",
    "serial",
    "osname",
    "osversion",
    "uuid",
    "srcip",
    "srcmac",
    "domain",
    "agent",
)
# An agent sends its inventory in several requests: wait before copying an
# asset, so a half received one is never pulled.
SETTLE = timedelta(minutes=10)
# The writes send an empty document: permissions are checked first, then it is
# refused with an HTTP 400, so nothing is ever stored.
CHECKS = {
    "SRC": (
        ("view assets", "GET", "/asset/bases/?limit=1"),
        ("view inventory sections", "GET", "/asset/sections/?limit=1"),
        ("view templates", "GET", "/templates/?limit=1"),
    ),
    "DST": (
        ("view assets", "GET", "/asset/bases/?limit=1"),
        ("add assets", "POST", "/asset/collection/"),
        ("change assets", "PUT", "/asset/collection/"),
    ),
}


class ApiError(RuntimeError):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


class Api:
    def __init__(self, url, user, password, tls):
        self.url = url.rstrip("/")
        self.tls = tls
        self.token = None
        self.now = None
        self.token = self.call(
            "POST",
            "/api-auth/token",
            {"username": user, "password": password},
        )["token"]

    def call(self, method, path, body=None):
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Token {self.token}"
        data = None if body is None else json.dumps(body).encode()
        req = Request(self.url + path, data, headers, method=method)
        try:
            with urlopen(req, timeout=300, context=self.tls) as resp:
                self.now = parsedate_to_datetime(resp.headers["Date"])
                raw = resp.read()
        except HTTPError as e:
            detail = e.read()[:300].decode(errors="replace")
            raise ApiError(f"{method} {self.url}{path}: HTTP {e.code} {detail}", e.code)
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            raise ApiError(f"{method} {self.url}{path}: not a JSON answer", 200)

    def logout(self):
        try:
            self.call("POST", "/api-auth/token/logout")
        except (ApiError, OSError):
            pass  # the token expires on its own


def updated(asset):
    return datetime.strptime(asset["last_update"], "%Y-%m-%dT%H:%M:%S%z")


def template_fields(src, template_id):
    """Return {field id: (section name, field name)}, ids differ between servers"""
    template = src.call("GET", f"/templates/{template_id}/?expand=*")
    return {
        field["id"]: (section["name"], field["name"])
        for section in template["sections"]
        if section["is_active"]
        for field in section["fields"]
    }


def build_payload(asset, sections, names):
    inventory = {}
    for section in sections:
        item, section_name = {}, None
        for field in section["fields"]:
            if field["template_field"] in names:
                section_name, name = names[field["template_field"]]
                item[name] = field["value"]
        if item:
            inventory.setdefault(section_name, []).append(item)
    payload = {key: asset[key] for key in BASE_FIELDS}
    # Leave the key out when the source has no detail: an empty one would make
    # the PUT wipe the inventory stored on the destination.
    if inventory:
        payload["template_inventory"] = inventory
    return payload


def save_state(state, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, path)


def sync(src, dst, state, state_file):
    assets = src.call("GET", "/asset/bases/")
    limit = src.now - SETTLE
    known = {a["uuid"]: a for a in dst.call("GET", "/asset/bases/")}
    templates, done, errors = {}, 0, 0

    for asset in assets:
        uuid = asset["uuid"]
        if state.get(uuid) == asset["last_update"] or updated(asset) > limit:
            continue
        # First sight: keep the destination inventory when it is more recent
        if (
            uuid not in state
            and uuid in known
            and updated(known[uuid]) > updated(asset)
        ):
            continue
        try:
            sections = []
            template = asset["template"]
            if template:
                if template not in templates:
                    templates[template] = template_fields(src, template)
                sections = src.call(
                    "GET", f"/asset/sections/?base={asset['id']}&expand=fields"
                )
            payload = build_payload(asset, sections, templates.get(template, {}))
            found = dst.call("POST", "/asset/reconciliation/", payload)["id"]
            result = dst.call("PUT" if found else "POST", "/asset/collection/", payload)
            # The backend answers 200/201 without "id" when a section or a field
            # is missing from the destination template.
            if "id" not in result:
                LOGGER.warning("PARTIAL %s: %s", asset["name"], str(result)[:500])
            else:
                LOGGER.info("%s %s", "Updated" if found else "Created", asset["name"])
            state[uuid] = asset["last_update"]
            done += 1
        except (ApiError, OSError) as e:
            state[uuid] = ""  # retried on the next run
            errors += 1
            LOGGER.error("%s: %s", asset["name"], e)
        save_state(state, state_file)

    LOGGER.info(
        "%d inventories synchronized, %d errors, %d assets on the source",
        done,
        errors,
        len(assets),
    )
    return errors


def check(prefix, api):
    failures = 0
    for label, method, path in CHECKS[prefix]:
        write = method != "GET"
        detail = ""
        try:
            result = api.call(method, path, {} if write else None)
            if path.startswith("/asset/bases/"):
                detail = f" ({result['count']} visible)"
        except (ApiError, OSError) as e:
            if not (write and getattr(e, "status", None) == 400):
                failures += 1
                LOGGER.error("%s %s: %s", prefix, label, e)
                continue
        LOGGER.info("%s %s: OK%s", prefix, label, detail)
    return failures


def connect(args, prefix, tls):
    return Api(*(getattr(args, f"{prefix}_{n}".lower()) for n in CREDENTIALS), tls)


def run_test(args, tls):
    failures = 0
    for prefix in CHECKS:
        try:
            api = connect(args, prefix, tls)
        except (ApiError, OSError) as e:
            failures += 1
            LOGGER.error("%s connection: %s", prefix, e)
            continue
        LOGGER.info("%s connection: OK (%s)", prefix, api.url)
        failures += check(prefix, api)
        api.logout()
    LOGGER.info("Test %s", "failed" if failures else "passed")
    return failures


def run_sync(args, tls):
    os.makedirs(os.path.dirname(os.path.abspath(args.state_file)), exist_ok=True)
    try:
        with open(args.state_file) as f:
            state = json.load(f)
    except FileNotFoundError:
        state = {}

    apis = []
    try:
        for prefix in ("SRC", "DST"):
            apis.append(connect(args, prefix, tls))
        return sync(*apis, state, args.state_file)
    except (ApiError, OSError) as e:
        LOGGER.error("%s", e)
        return 1
    finally:
        for api in apis:
            api.logout()


def main():
    parser = argparse.ArgumentParser(
        description="Pull the inventories of a source backend into another one.",
        epilog="Each option but --test can also be set by an environment variable: "
        "SRC_URL for --src-url. The command line wins.",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="check the connection and permissions on both sides, copy nothing",
    )
    for prefix, role in (("SRC", "read from"), ("DST", "written to")):
        for name in CREDENTIALS:
            parser.add_argument(
                f"--{prefix}-{name}".lower(),
                default=os.getenv(f"{prefix}_{name}".upper()),
                help=f"{name} of the backend the inventories are {role}",
            )
    parser.add_argument(
        "--ca-file",
        metavar="PATH",
        default=os.getenv("CA_FILE"),
        help="additional CA certificate to trust",
    )
    parser.add_argument(
        "--state-file",
        metavar="PATH",
        default=os.getenv("STATE_FILE")
        or "/usr/lib/ocsinventory-backend/ocspull-state.json",
        help="file remembering what was already pulled",
    )
    parser.add_argument(
        "--log-file",
        metavar="PATH",
        default=os.getenv("LOG_FILE")
        or "/usr/share/ocsinventory-backend/logs/ocspull.log",
        help="log to this file in addition to the console",
    )
    args = parser.parse_args()
    missing = [
        f"--{prefix}-{name}".lower()
        for prefix in CHECKS
        for name in CREDENTIALS
        if not getattr(args, f"{prefix}_{name}".lower())
    ]
    if missing:
        parser.error(f"missing settings: {', '.join(missing)}")
    try:
        logging.basicConfig(
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler(args.log_file),
            ],
            level=logging.INFO,
            format="[%(levelname)s][%(asctime)s]: %(message)s",
        )
    except OSError as e:
        parser.error(f"cannot open the log file: {e}")

    tls = ssl.create_default_context()
    if args.ca_file:
        try:
            tls.load_verify_locations(args.ca_file)
        except OSError as e:
            parser.error(f"cannot load the CA file {args.ca_file}: {e}")
    return 1 if (run_test if args.test else run_sync)(args, tls) else 0


if __name__ == "__main__":
    sys.exit(main())
