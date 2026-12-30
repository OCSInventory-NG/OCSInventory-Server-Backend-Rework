from config.constants import AGENT_CONFIG_SECTIONS
from config.models import Config
from config.serializers import ConfigSerializer, ServerInfoSerializer
from config.services import ServerInfoService
from ocsinventory_backend.ocs_framework import viewsets
from permission.permissions import DefaultModelPermissions
from rest_framework.response import Response


class ConfigPermissions(DefaultModelPermissions):
    """
    Console users manage the whole configuration table with the model
    permissions (view_config and friends).

    Agents and service accounts only hold the view_agent_config permission:
    they may read the agent-facing sections (see config.constants) through
    the /config/<name>/ detail route, but never list the whole table.
    """

    def has_permission(self, request, view):
        if super().has_permission(request, view):
            return True

        return (
            request.user.is_authenticated
            and request.user.has_perm("config.view_agent_config")
            and view.action == "retrieve"
            and view.kwargs.get("pk") in AGENT_CONFIG_SECTIONS
        )


class ConfigViewSet(viewsets.OCSViewSet):
    """
    This class will define the view behavior

    Args:
        viewsets ([OCSViewSet])
    """

    # Set default filter
    filter_backends = []

    # No id for config overriding reconciliation_field
    reconciliation_field = "name"

    # Need to have permissions to consult
    permission_classes = [ConfigPermissions]

    queryset = Config.objects.all()
    serializer_class = ConfigSerializer
    model = Config


class ServerInfoViewSet(viewsets.OCSViewSet):
    filter_backends = []
    permission_classes = [DefaultModelPermissions]
    queryset = Config.objects.all()
    serializer_class = ServerInfoSerializer
    model = Config
    http_method_names = ["get"]

    def list(self, request, *args, **kwargs):
        serializer = self.get_serializer(ServerInfoService.get_server_info())
        return Response(serializer.data, status=200)
