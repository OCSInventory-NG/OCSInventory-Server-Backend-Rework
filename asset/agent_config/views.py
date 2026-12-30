from config.constants import AGENT_CONFIG_SECTIONS
from config.models import Config
from config.serializers import ConfigSerializer
from ocsinventory_backend.ocs_framework import viewsets
from rest_framework import permissions
from rest_framework.response import Response


class CanReadAgentConfig(permissions.BasePermission):
    """Require the dedicated agent permission instead of view_config.

    view_config also grants the whole configuration table through /config/
    (blacklist, security, server sections), which agents must not read.
    """

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_perm("config.view_agent_config")
        )


class AgentConfigViewSet(viewsets.OCSViewSet):
    """
    Allow read of agent config
    This view is reachable at the /asset/configs/ endpoint.

    GET:
    List agent configuration
    """

    # Config.value is a JSONField, which django-filter can't auto-filter on
    filter_backends = []

    # Dedicated agent permission, see CanReadAgentConfig
    permission_classes = [CanReadAgentConfig]
    queryset = Config.objects.all()
    serializer_class = ConfigSerializer
    http_method_names = ["get"]

    def get_queryset(self):
        # The section whitelist must apply to the detail route too:
        # filtering only in list() let /asset/configs/<name>/ serve any
        # config section (blacklist, server...) to agent accounts.
        return super().get_queryset().filter(name__in=AGENT_CONFIG_SECTIONS)

    def list(self, request, *args, **kwargs):
        serializer = ConfigSerializer(self.get_queryset(), many=True)
        return Response(serializer.data, status=200)
