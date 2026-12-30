import logging

from asset.inventory_base.models import InventoryBase
from asset.reconciliation.serializers import (
    ReconciliationErrorSerializer,
    ReconciliationRequestSerializer,
    ReconciliationResponseSerializer,
)
from asset.services import ReconciliationService
from drf_spectacular.utils import extend_schema
from permission.permissions import DefaultModelPermissions
from rest_framework.response import Response
from rest_framework.views import APIView


class ReconciliationView(APIView):
    """
    Check the asset existence based on reconciliation criteria.
    This view is reachable at the /asset/reconciliation/ endpoint.

    POST:
    Check if an asset exists based on reconciliation criteria.
    Returns {"id": asset_id} if found, else {"id": False}.
    """

    # The endpoint reveals asset existence (and the asset id) based on
    # reconciliation data: only authenticated inventory writers may ask.
    # POST maps to add_inventorybase in perms_map, so a custom update-only
    # agent group (change without add) also needs add_inventorybase here.
    permission_classes = [DefaultModelPermissions]

    queryset = InventoryBase.objects.none()

    LOGGER = logging.getLogger(__name__)

    @extend_schema(
        description="Check whether an asset exists based on reconciliation "
        "criteria. Returns {'id': asset_id} if found, else {'id': False}.",
        request=ReconciliationRequestSerializer,
        responses={
            200: ReconciliationResponseSerializer,
            400: ReconciliationErrorSerializer,
        },
    )
    def post(self, request, *args, **kwargs):
        """
        Checks if an asset exists based on the provided data and reconciliation
        fields. Does not create or modify any data.

        args:
            request: request object
            args: args
            kwargs: kwargs

        returns:
            Response object
        """
        data = request.data

        try:
            reconciliation_filter = ReconciliationService().get_reconciliation_filter(
                data
            )
        except ValueError as e:
            self.LOGGER.warning(f"Reconciliation failed: {e}")
            return Response({"error": str(e)}, status=400)

        asset = InventoryBase.objects.filter(**reconciliation_filter).first()

        if asset:
            return Response({"id": asset.id}, status=200)
        else:
            return Response({"id": False}, status=200)
