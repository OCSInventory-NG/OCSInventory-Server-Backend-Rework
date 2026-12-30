import logging

from asset.inventory_base.scope import visible_asset_ids_for
from deployment.action.models import DeploymentAction
from deployment.action.serializers import ActionSerializer
from ocsinventory_backend.ocs_framework import viewsets
from permission.permissions import DefaultModelPermissions


class ActionViewSet(viewsets.OCSViewSet):
    """
    View behavior

    Args:
        viewsets ([OCSVIewSet])
    """

    LOGGER = logging.getLogger(__name__)

    # Need to have permissions to consult
    permission_classes = [DefaultModelPermissions]

    queryset = DeploymentAction.objects.all()
    serializer_class = ActionSerializer
    model = DeploymentAction
    filterset_fields = [
        "id",
        "package",
        "name",
        "priority",
        "date_created",
        "action_type",
        "command",
    ]

    def get_queryset(self):
        """GroupAssetScope applies here too: a scoped user only sees the
        actions of the packages targeted at the machines they may see.
        """
        queryset = super().get_queryset()
        ids = visible_asset_ids_for(self.request)
        if ids is None:
            return queryset
        return queryset.filter(package__result__asset__in=ids).distinct()
