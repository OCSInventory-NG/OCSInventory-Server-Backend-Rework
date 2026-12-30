import pytest
from deployment.action.models import DeploymentAction
from deployment.package.models import Package
from deployment.result.models import Result


def make_action(package, name="cmd"):
    return DeploymentAction.objects.create(
        package=package,
        name=name,
        priority=1,
        action_type="EXEC",
        command="echo hello",
    )


@pytest.fixture
def targeted(scope_setup):
    """One package deployed on the visible asset, one on the hidden one."""
    visible_pkg = Package.objects.create(
        name="visible-pkg", description="", target_os="LIN"
    )
    hidden_pkg = Package.objects.create(
        name="hidden-pkg", description="", target_os="LIN"
    )
    Result.objects.create(asset=scope_setup.visible, package=visible_pkg, name="pkg")
    Result.objects.create(asset=scope_setup.hidden, package=hidden_pkg, name="pkg")
    make_action(visible_pkg, "visible-cmd")
    make_action(hidden_pkg, "hidden-cmd")
    return visible_pkg, hidden_pkg


@pytest.mark.django_db
class TestActionScope:
    def test_unscoped_user_lists_every_action(self, api_client, targeted):
        response = api_client.get("/deployment/actions/")

        assert response.status_code == 200
        assert [action["name"] for action in response.data] == [
            "visible-cmd",
            "hidden-cmd",
        ]

    def test_scoped_user_only_sees_visible_actions(
        self, make_scoped_user, client_for, scope_setup, targeted
    ):
        user = make_scoped_user(
            "view_deploymentaction",
            asset_groups=[scope_setup.paris],
        )

        response = client_for(user).get("/deployment/actions/")

        assert response.status_code == 200
        assert [action["name"] for action in response.data] == ["visible-cmd"]

    def test_scoped_user_cannot_retrieve_hidden_action(
        self, make_scoped_user, client_for, scope_setup, targeted
    ):
        user = make_scoped_user(
            "view_deploymentaction",
            asset_groups=[scope_setup.paris],
        )
        _, hidden_pkg = targeted
        hidden_action = DeploymentAction.objects.get(package=hidden_pkg)

        response = client_for(user).get(f"/deployment/actions/{hidden_action.id}/")

        assert response.status_code == 404

    def test_agent_reads_actions_by_package(self, make_api_client, targeted):
        """The agent deployment flow filters actions by package."""
        visible_pkg, _ = targeted
        client = make_api_client("view_deploymentaction")

        response = client.get(f"/deployment/actions/?package={visible_pkg.id}")

        assert response.status_code == 200
        assert [action["name"] for action in response.data] == ["visible-cmd"]
