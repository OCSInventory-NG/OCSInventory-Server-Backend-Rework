import pytest
from django.core.files.base import ContentFile

from .models import FileManager


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path):
    """Keep the uploaded files out of the repository's media directory."""
    settings.MEDIA_ROOT = tmp_path


def make_file(name="package.zip"):
    return FileManager.objects.create(
        file=ContentFile(b"data", name=name),
        name=name,
        filesize=4,
        mimetype="application/zip",
        linked_model="DeploymentAction",
    )


@pytest.mark.django_db
class TestFileManagerPermissions:
    def test_authentication_alone_is_not_enough(self, make_api_client):
        """A mere agent account must not list other tenants' files."""
        client = make_api_client()

        response = client.get("/filemanager/")

        assert response.status_code == 403

    def test_view_permission_lists_files(self, make_api_client):
        make_file()
        client = make_api_client("view_filemanager")

        response = client.get("/filemanager/")

        assert response.status_code == 200
        assert len(response.data) == 1

    def test_upload_requires_add_permission(self, make_api_client):
        client = make_api_client("view_filemanager")

        response = client.post("/filemanager/", {"name": "x"}, format="json")

        assert response.status_code == 403

    def test_delete_requires_delete_permission(self, make_api_client):
        entry = make_file()
        client = make_api_client("view_filemanager", "add_filemanager")

        response = client.delete(f"/filemanager/{entry.id}/")

        assert response.status_code == 403
        assert FileManager.objects.filter(id=entry.id).exists()

    def test_delete_with_permission_removes_the_file(self, api_client):
        entry = make_file()
        storage = entry.file.storage
        assert storage.exists(entry.file.name)

        response = api_client.delete(f"/filemanager/{entry.id}/")

        assert response.status_code == 204
        assert not FileManager.objects.filter(id=entry.id).exists()
        assert not storage.exists(entry.file.name)
