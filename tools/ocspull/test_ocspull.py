from datetime import datetime, timedelta, timezone

import pytest

import ocspull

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
            raise RuntimeError("HTTP 500")
        self.sent.append((method, body["uuid"]))
        return {"id": 1}


@pytest.fixture(autouse=True)
def state_file(tmp_path, monkeypatch):
    monkeypatch.setattr(ocspull, "STATE_FILE", str(tmp_path / "state.json"))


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


def test_sync_only_sends_settled_and_newer_assets():
    src = FakeApi([asset("new", 30), asset("fresh", 1), asset("old", 60)])
    dst = FakeApi([asset("old", 20)])
    state = {}

    assert ocspull.sync(src, dst, state) == 0
    ocspull.sync(src, dst, state)

    assert dst.sent == [("POST", "new")]


def test_failed_asset_is_retried_even_if_destination_looks_newer():
    src = FakeApi([asset("a", 30)])
    state = {}
    assert ocspull.sync(src, FakeApi([], fail=True), state) == 1

    dst = FakeApi([asset("a", 0)])
    assert ocspull.sync(src, dst, state) == 0
    assert dst.sent == [("PUT", "a")]
