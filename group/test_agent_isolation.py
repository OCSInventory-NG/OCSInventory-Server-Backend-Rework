"""End-to-end isolation tests: real stock agent groups, report probes.

Builds users through the actual migrate-command group assignment and
replays the security report's reproduction steps, so a permission
regression on any single endpoint fails here.
"""

import zlib

import pytest
from asset.inventory_base.models import InventoryBase
from django.contrib.auth.models import Group, User
from mgmt.management.commands.migrate import Command as MigrateCommand
from rest_framework.test import APIClient


def make_agent(username, *group_names):
    MigrateCommand().assign_group_permissions()
    user = User.objects.create_user(username=username, password="x")
    user.groups.add(*[Group.objects.get(name=name) for name in group_names])
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def asset(db):
    return InventoryBase.objects.create(
        name="machine",
        serial="SN",
        osname="Linux",
        uuid="uuid-machine",
        is_template_forced=True,
    )


PROLOG_XML = (
    b'<?xml version="1.0"?><REQUEST><QUERY>PROLOG</QUERY>'
    b"<DEVICEID>probe</DEVICEID></REQUEST>"
)


@pytest.mark.django_db
class TestAgentInventoryIsolation:
    @pytest.fixture
    def client(self, db):
        return make_agent("agent-inv", "AgentInventory")

    def test_report_probes_are_refused(self, client, asset):
        assert client.get("/asset/bases/?limit=100").status_code == 403
        assert client.get("/asset/bases/?accountinfo=true").status_code == 403
        assert client.get("/config/").status_code == 403
        assert client.get("/config/blacklist/").status_code == 403
        assert client.get("/server-info/").status_code == 403
        assert client.get("/filemanager/?limit=100").status_code == 403
        assert client.post("/search/", {}, format="json").status_code == 403

    def test_config_detail_routes_do_not_bypass_the_whitelist(self, client):
        assert client.get("/asset/configs/blacklist/").status_code == 404
        assert client.get("/asset/configs/server/").status_code == 404
        assert client.get("/config/blacklist/").status_code == 403

    def test_agent_cannot_write_through_the_console_viewset(self, client, asset):
        response = client.patch(
            f"/asset/bases/{asset.id}/", {"name": "pwned"}, format="json"
        )
        assert response.status_code == 403
        asset.refresh_from_db()
        assert asset.name == "machine"

    def test_agent_flows_still_work(self, client, asset):
        assert client.get(f"/asset/bases/{asset.id}/").status_code == 200
        response = client.get("/asset/bases/", {"uuid": "uuid-machine"})
        assert response.status_code == 200
        assert [row["id"] for row in response.data] == [asset.id]
        response = client.get("/asset/configs/")
        assert response.status_code == 200
        assert {item["name"] for item in response.data} == {
            "agent",
            "deployment",
            "snmp",
        }
        assert client.get("/asset/configs/agent/").status_code == 200

    def test_legacy_endpoint(self, client):
        anonymous = APIClient().post(
            "/asset/legacy/",
            data=zlib.compress(PROLOG_XML),
            content_type="application/x-compress",
        )
        assert anonymous.status_code == 401
        response = client.post(
            "/asset/legacy/",
            data=zlib.compress(PROLOG_XML),
            content_type="application/x-compress",
        )
        assert response.status_code == 200

    def test_reconciliation_endpoint(self, client, asset):
        response = client.post(
            "/asset/reconciliation/", {"uuid": "uuid-machine"}, format="json"
        )
        assert response.status_code == 200
        assert response.data["id"] == asset.id


@pytest.mark.django_db
class TestAgentDeploymentIsolation:
    @pytest.fixture
    def client(self, db):
        return make_agent("agent-dep", "AgentDeployment")

    def test_console_reads_are_refused(self, client):
        assert client.get("/config/").status_code == 403
        assert client.get("/asset/bases/").status_code == 403
        assert client.get("/filemanager/").status_code == 403

    def test_deployment_flow_still_works(self, client, asset):
        assert client.get("/deployment/results/").status_code == 200
        assert (
            client.get(
                "/deployment/results/", {"asset": asset.id, "status": 1}
            ).status_code
            == 200
        )
        assert client.get("/deployment/actions/").status_code == 200
        assert client.get("/asset/configs/").status_code == 200


@pytest.mark.django_db
class TestSnmpScannerIsolation:
    @pytest.fixture
    def client(self, db):
        return make_agent("agent-snmp", "SnmpScanner")

    def test_console_reads_are_refused(self, client, asset):
        assert client.get("/config/").status_code == 403
        assert client.get("/config/blacklist/").status_code == 403
        assert client.get("/asset/bases/").status_code == 403
        assert client.get("/asset/configs/blacklist/").status_code == 404
        assert client.get("/server-info/").status_code == 403

    def test_scanner_flow_still_works(self, client, asset):
        assert client.get("/snmp/config/").status_code == 200
        assert client.get("/snmp/scanner/").status_code == 200
        assert client.get("/config/snmp/").status_code == 200
        response = client.get("/asset/bases/", {"uuid": "uuid-machine"})
        assert response.status_code == 200
        assert [row["id"] for row in response.data] == [asset.id]
        assert client.get("/asset/configs/").status_code == 200
