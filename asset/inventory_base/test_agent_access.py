import pytest
from accountinfo.models import AccountinfoConfig, AccountinfoData
from asset.inventory_base.models import InventoryBase
from django.contrib.contenttypes.models import ContentType

SLUG = "inventory_base.inventorybase"


@pytest.fixture
def asset(db):
    return InventoryBase.objects.create(
        name="asset-1",
        serial="SER-1",
        osname="Linux",
        uuid="uuid-asset-1",
        is_template_forced=True,
    )


@pytest.fixture
def tag_data(asset):
    """One TAG accountinfo entry attached to the asset."""
    config = AccountinfoConfig.objects.create(
        name="TAG", description="TAG", datatype="TEXT", datatarget="ASSET"
    )
    return AccountinfoData.objects.create(
        accountdata={str(config.id): "internal-tag"},
        object_slug=SLUG,
        content_type=ContentType.objects.get_for_model(InventoryBase),
        object_id=asset.id,
    )


@pytest.mark.django_db
class TestAgentAssetLookup:
    def test_agent_retrieves_asset_by_id(self, make_api_client, asset):
        """The inventory agent reads its own asset before updating it."""
        client = make_api_client("view_agent_base")

        response = client.get(f"/asset/bases/{asset.id}/")

        assert response.status_code == 200
        assert response.data["id"] == asset.id
        assert response.data["name"] == "asset-1"

    def test_agent_cannot_list_assets(self, make_api_client, asset):
        """No bulk listing of every tenant's machines."""
        client = make_api_client("view_agent_base")

        response = client.get("/asset/bases/")

        assert response.status_code == 403

    def test_agent_lists_single_asset_by_uuid(self, make_api_client, asset):
        """The SNMP scanner resolves a discovered device by uuid."""
        client = make_api_client("view_agent_base")

        response = client.get("/asset/bases/", {"uuid": "uuid-asset-1"})

        assert response.status_code == 200
        assert [row["id"] for row in response.data] == [asset.id]

    def test_agent_uuid_lookup_of_unknown_asset_is_empty(self, make_api_client):
        client = make_api_client("view_agent_base")

        response = client.get("/asset/bases/", {"uuid": "nope"})

        assert response.status_code == 200
        assert response.data == []

    def test_agent_cannot_search(self, make_api_client, asset):
        """The multi-criteria search keeps requiring the console permission."""
        client = make_api_client("view_agent_base")

        response = client.post("/search/", {}, format="json")

        assert response.status_code == 403

    def test_console_user_keeps_full_access(self, make_api_client, asset):
        client = make_api_client("view_inventorybase")

        response = client.get("/asset/bases/")

        assert response.status_code == 200
        assert [row["id"] for row in response.data] == [asset.id]


@pytest.mark.django_db
class TestAccountinfoDisclosure:
    def test_reader_without_accountinfo_permission_gets_no_accountinfo(
        self, make_api_client, asset, tag_data
    ):
        """accountinfo is administrative data, view_inventorybase alone
        must not disclose it."""
        client = make_api_client("view_inventorybase")

        response = client.get("/asset/bases/", {"accountinfo": "true"})

        assert response.status_code == 200
        assert "accountinfo" not in response.data[0]

    def test_reader_with_accountinfo_permission_gets_accountinfo(
        self, make_api_client, asset, tag_data
    ):
        client = make_api_client("view_inventorybase", "view_accountinfodata")

        response = client.get("/asset/bases/", {"accountinfo": "true"})

        assert response.status_code == 200
        assert response.data[0]["accountinfo"] == {"TAG": "internal-tag"}

    def test_agent_uuid_lookup_does_not_disclose_accountinfo(
        self, make_api_client, asset, tag_data
    ):
        client = make_api_client("view_agent_base")

        response = client.get(
            "/asset/bases/", {"uuid": "uuid-asset-1", "accountinfo": "true"}
        )

        assert response.status_code == 200
        assert "accountinfo" not in response.data[0]

    def test_agent_retrieve_does_not_disclose_accountinfo(
        self, make_api_client, asset, tag_data
    ):
        client = make_api_client("view_agent_base")

        response = client.get(f"/asset/bases/{asset.id}/", {"accountinfo": "true"})

        assert response.status_code == 200
        assert "accountinfo" not in response.data

    def test_search_does_not_leak_accountinfo_matches(
        self, make_api_client, asset, tag_data
    ):
        """Regression: the quick search matched accountinfo values for
        users without the accountinfo permission, leaking which assets
        carry a given TAG."""
        client = make_api_client("view_inventorybase")

        response = client.get(
            "/asset/bases/", {"accountinfo": "true", "search": "internal-tag"}
        )

        assert response.status_code == 200
        assert [row["name"] for row in response.data] == []

    def test_search_still_matches_with_accountinfo_permission(
        self, make_api_client, asset, tag_data
    ):
        client = make_api_client("view_inventorybase", "view_accountinfodata")

        response = client.get(
            "/asset/bases/", {"accountinfo": "true", "search": "internal-tag"}
        )

        assert response.status_code == 200
        assert [row["name"] for row in response.data] == ["asset-1"]


@pytest.mark.django_db
class TestAgentWriteGuard:
    def test_agent_cannot_patch_arbitrary_asset(self, make_api_client, asset):
        """Regression: change_inventorybase alone allowed PATCHing any
        tenant's asset through the console viewset."""
        client = make_api_client("view_agent_base", "change_inventorybase")

        response = client.patch(
            f"/asset/bases/{asset.id}/", {"name": "pwned"}, format="json"
        )

        assert response.status_code == 403
        asset.refresh_from_db()
        assert asset.name == "asset-1"

    def test_agent_cannot_delete_arbitrary_asset(self, make_api_client, asset):
        client = make_api_client(
            "view_agent_base", "change_inventorybase", "delete_inventorybase"
        )

        response = client.delete(f"/asset/bases/{asset.id}/")

        assert response.status_code == 403
        assert InventoryBase.objects.filter(id=asset.id).exists()

    def test_console_user_keeps_write_access(self, make_api_client, asset):
        client = make_api_client("view_inventorybase", "change_inventorybase")

        response = client.patch(
            f"/asset/bases/{asset.id}/", {"name": "renamed"}, format="json"
        )

        assert response.status_code == 200
        asset.refresh_from_db()
        assert asset.name == "renamed"
