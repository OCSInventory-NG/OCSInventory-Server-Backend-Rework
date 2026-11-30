from config.models import Config
from config.serializers import (
    ConfigSerializer,
    ServerInfoSerializer,
    TelemetrySettingsSerializer,
)
from config.services import ServerInfoService, TelemetrySettingsService
from drf_spectacular.utils import extend_schema
from ocsinventory_backend.ocs_framework import viewsets
from permission.permissions import DefaultModelPermissions
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response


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

    # Need to be authenticated to consult
    permission_classes = [DefaultModelPermissions]

    queryset = Config.objects.all()
    serializer_class = ConfigSerializer
    model = Config

    @extend_schema(
        description="Telemetry switch and sampling rate in percent, readable by "
        "any logged-in user. A missing or invalid setting reads as disabled.",
        responses=TelemetrySettingsSerializer,
    )
    @action(
        detail=False,
        methods=["get"],
        permission_classes=[IsAuthenticated],
        url_path="telemetry-settings",
    )
    def telemetry_settings(self, request):
        return Response(TelemetrySettingsService.get_telemetry_settings())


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
