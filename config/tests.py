import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
class TestConfigPermissions:
    def test_console_user_lists_every_section(self, make_api_client):
        client = make_api_client("view_config")

        response = client.get("/config/")

        assert response.status_code == 200
        names = {item["name"] for item in response.data}
        assert {"agent", "server", "snmp", "blacklist", "deployment"} <= names

    def test_agent_permission_cannot_list(self, make_api_client):
        """Agents read their sections, never the whole table."""
        client = make_api_client("view_agent_config")

        response = client.get("/config/")

        assert response.status_code == 403

    def test_agent_permission_reads_agent_sections(self, make_api_client):
        client = make_api_client("view_agent_config")

        for name in ("agent", "deployment", "snmp"):
            response = client.get(f"/config/{name}/")

            assert response.status_code == 200
            assert response.data["name"] == name

    def test_agent_permission_cannot_read_other_sections(self, make_api_client):
        client = make_api_client("view_agent_config")

        for name in ("blacklist", "server", "ipdiscover"):
            response = client.get(f"/config/{name}/")

            assert response.status_code == 403

    def test_anonymous_is_rejected(self):
        response = APIClient().get("/config/")

        assert response.status_code == 401
