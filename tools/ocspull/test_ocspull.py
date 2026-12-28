from datetime import datetime, timedelta, timezone

import ocspull
import pytest

NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def asset(uuid, minutes_old):
    last_update = (NOW - timedelta(minutes=minutes_old)).strftime("%Y-%m-%dT%H:%M:%S%z")
    return {
        **dict.fromkeys(ocspull.BASE_FIELDS, ""),
        "id": 1,
        "uuid": uuid,
        "name": uuid,
        "template": None,
        "last_update": last_update,
    }


class FakeApi:
    now = NOW

    def __init__(self, assets, fail=False):
        self.assets = assets
        self.fail = fail
        self.sent = []

    def call(self, method, path, body=None):
        if path == "/asset/bases/":
            return self.assets
        if path == "/asset/reconciliation/":
            return {"id": any(a["uuid"] == body["uuid"] for a in self.assets)}
        if self.fail:
            raise ocspull.ApiError("HTTP 500", 500)
        self.sent.append((method, body["uuid"]))
        return {"id": 1}


@pytest.fixture
def state_file(tmp_path):
    return str(tmp_path / "state.json")


def test_payload_groups_items_by_section_name():
    names = {1: ("CPU", "NAME"), 2: ("DISK", "SIZE")}
    sections = [
        {"fields": [{"template_field": 1, "value": "x86"}]},
        {"fields": [{"template_field": 2, "value": "10"}]},
        {"fields": [{"template_field": 2, "value": "20"}]},
        {"fields": [{"template_field": 99, "value": "inactive section"}]},
    ]

    payload = ocspull.build_payload(asset("a", 30), sections, names)

    assert payload["template_inventory"] == {
        "CPU": [{"NAME": "x86"}],
        "DISK": [{"SIZE": "10"}, {"SIZE": "20"}],
    }


def test_payload_without_detail_never_wipes_the_destination():
    assert "template_inventory" not in ocspull.build_payload(asset("a", 30), [], {})


def test_sync_only_sends_settled_and_newer_assets(state_file):
    src = FakeApi([asset("new", 30), asset("fresh", 1), asset("old", 60)])
    dst = FakeApi([asset("old", 20)])
    state = {}

    assert ocspull.sync(src, dst, state, state_file) == 0
    ocspull.sync(src, dst, state, state_file)

    assert dst.sent == [("POST", "new")]


def test_failed_asset_is_retried_even_if_destination_looks_newer(state_file):
    src = FakeApi([asset("a", 30)])
    state = {}
    assert ocspull.sync(src, FakeApi([], fail=True), state, state_file) == 1

    dst = FakeApi([asset("a", 0)])
    assert ocspull.sync(src, dst, state, state_file) == 0
    assert dst.sent == [("PUT", "a")]


class DeniedApi:
    def __init__(self, status):
        self.status = status

    def call(self, method, path, body=None):
        if method == "GET":
            return {"count": 3, "results": []}
        assert body == {}
        raise ocspull.ApiError("refused", self.status)


@pytest.mark.parametrize("status, failures", [(400, 0), (403, 2), (500, 2)])
def test_check_only_accepts_the_validation_error_on_writes(status, failures):
    assert ocspull.check("DST", DeniedApi(status)) == failures


def test_command_line_wins_over_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("LOG_FILE", str(tmp_path / "ocspull.log"))
    for prefix in ("SRC", "DST"):
        for name in ("URL", "USER", "PASSWORD"):
            monkeypatch.setenv(f"{prefix}_{name}", f"env-{prefix}-{name}")
    monkeypatch.setattr("sys.argv", ["ocspull.py", "--test", "--src-url", "arg"])
    seen = []
    monkeypatch.setattr(ocspull, "run_test", lambda args, tls: seen.append(args))

    assert ocspull.main() == 0
    assert (seen[0].src_url, seen[0].dst_url) == ("arg", "env-DST-URL")


def test_missing_setting_is_refused(monkeypatch, capsys):
    for prefix in ("SRC", "DST"):
        for name in ("URL", "USER", "PASSWORD"):
            monkeypatch.delenv(f"{prefix}_{name}", raising=False)
    monkeypatch.setattr("sys.argv", ["ocspull.py", "--src-url", "arg"])

    with pytest.raises(SystemExit):
        ocspull.main()
    assert "missing settings: --src-user" in capsys.readouterr().err
