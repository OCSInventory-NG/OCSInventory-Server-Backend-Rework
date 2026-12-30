import pytest
from config.models import Config
from rest_framework.test import APIClient


@pytest.mark.django_db
class TestAgentConfigList:
    def test_list_only_returns_agent_facing_configs(self, api_client):
        response = api_client.get("/asset/configs/")

        assert response.status_code == 200
        names = {item["name"] for item in response.data}
        assert names == {"agent", "deployment", "snmp"}

    def test_list_requires_authentication(self):
        response = APIClient().get("/asset/configs/")

        assert response.status_code == 401

    def test_list_excludes_other_configs(self, api_client):
        response = api_client.get("/asset/configs/")

        names = {item["name"] for item in response.data}
        assert "server" not in names
        assert "blacklist" not in names


@pytest.mark.django_db
class TestAgentConfigPermissions:
    def test_agent_permission_grants_list(self, make_api_client):
        client = make_api_client("view_agent_config")

        response = client.get("/asset/configs/")

        assert response.status_code == 200
        assert {item["name"] for item in response.data} == {
            "agent",
            "deployment",
            "snmp",
        }

    def test_console_config_permission_is_not_enough(self, make_api_client):
        """view_config grants the whole table, not the agent endpoint."""
        client = make_api_client("view_config")

        response = client.get("/asset/configs/")

        assert response.status_code == 403


@pytest.mark.django_db
class TestAgentConfigMethodRestrictions:
    def test_create_is_rejected(self, api_client):
        # AgentConfigViewSet is read-only (http_method_names = ["get"]),
        # so POST must be rejected outright.
        response = api_client.post(
            "/asset/configs/",
            {"name": "custom", "value": {}},
            format="json",
        )

        assert response.status_code == 405
        assert not Config.objects.filter(name="custom").exists()


@pytest.mark.django_db
class TestAgentConfigDetailRoute:
    def test_agent_permission_reads_whitelisted_section(self, make_api_client):
        client = make_api_client("view_agent_config")

        response = client.get("/asset/configs/agent/")

        assert response.status_code == 200
        assert response.data["name"] == "agent"

    def test_detail_route_does_not_bypass_the_section_whitelist(self, make_api_client):
        """Regression: list() filtered the sections but the default
        retrieve() did not, so /asset/configs/blacklist/ served the
        blacklist section to agent accounts."""
        client = make_api_client("view_agent_config")

        for name in ("blacklist", "server", "ipdiscover"):
            response = client.get(f"/asset/configs/{name}/")

            assert response.status_code == 404
