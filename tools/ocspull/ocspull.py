#!/usr/bin/env python3
"""
Pull the inventories of a source OCS Inventory backend into a destination one.

Both sides are only reached through their REST API, and every connection is
opened by the host running the script. See README.md for the setup.

Environment variables:
    SRC_URL, SRC_USER, SRC_PASSWORD: backend the inventories are read from
    DST_URL, DST_USER, DST_PASSWORD: backend the inventories are written to
    CA_FILE: optional, additional CA certificate to trust
    STATE_FILE: optional, defaults to /var/lib/ocspull/state.json
"""

import json
import os
import ssl
import sys
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.request import Request, urlopen

STATE_FILE = os.getenv("STATE_FILE", "/var/lib/ocspull/state.json")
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


class Api:
    """Authenticated client of one backend"""

    def __init__(self, prefix, tls):
        self.url = os.environ[f"{prefix}_URL"].rstrip("/")
        self.tls = tls
        self.token = None
        self.now = None  # server time, read from the Date header
        self.token = self.call(
            "POST",
            "/api-auth/token",
            {
                "username": os.environ[f"{prefix}_USER"],
                "password": os.environ[f"{prefix}_PASSWORD"],
            },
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
            raise RuntimeError(f"{method} {self.url}{path}: HTTP {e.code} {detail}")
        return json.loads(raw) if raw else None


def updated(asset):
    """Parse the last update of an asset"""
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
    """Rebuild the JSON document an agent sends to /asset/collection/"""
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


def save_state(state):
    """Write the state file atomically"""
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, STATE_FILE)


def sync(src, dst, state):
    """Copy the new and updated assets, return the number of errors"""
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
                print(f"PARTIAL {asset['name']}: {str(result)[:500]}", file=sys.stderr)
            state[uuid] = asset["last_update"]
            done += 1
        except (RuntimeError, OSError) as e:
            state[uuid] = ""  # retried on the next run
            errors += 1
            print(f"ERROR {asset['name']}: {e}", file=sys.stderr)
        save_state(state)

    print(
        f"{done} inventories synchronized, {errors} errors, "
        f"{len(assets)} assets on the source"
    )
    return errors


def main():
    tls = ssl.create_default_context()
    if os.getenv("CA_FILE"):
        tls.load_verify_locations(os.environ["CA_FILE"])
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    try:
        with open(STATE_FILE) as f:
            state = json.load(f)
    except FileNotFoundError:
        state = {}

    apis = []
    try:
        for prefix in ("SRC", "DST"):
            apis.append(Api(prefix, tls))
        return 1 if sync(*apis, state) else 0
    except (RuntimeError, OSError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    finally:
        for api in apis:
            try:
                api.call("POST", "/api-auth/token/logout")
            except (RuntimeError, OSError):
                pass  # the token expires on its own


if __name__ == "__main__":
    sys.exit(main())
