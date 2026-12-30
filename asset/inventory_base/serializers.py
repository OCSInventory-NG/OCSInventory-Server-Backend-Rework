from accountinfo.models import AccountinfoConfig, AccountinfoData, AccountinfoValue
from accountinfo.serializers import AccountinfoDataSerializer
from asset.inventory_base.models import InventoryBase
from inventory.template.serializers import TemplateSerializer
from ocsinventory_backend.ocs_framework.viewsets import ExpandableFieldsMixin
from rest_framework.serializers import ModelSerializer, SerializerMethodField


class InventoryBaseSerializer(ExpandableFieldsMixin, ModelSerializer):
    """
    Serializer class for Base
    """

    matched = SerializerMethodField()

    class Meta:
        """Define the linked model and the fields registered in the API"""

        model = InventoryBase
        fields = [
            "id",
            "name",
            "description",
            "serial",
            "osname",
            "osversion",
            "uuid",
            "srcip",
            "srcmac",
            "domain",
            "agent",
            "template",
            "last_update",
            "is_template_forced",
            "matched",
        ]

        expandable_fields = {
            "template": TemplateSerializer,
        }
        extra_kwargs = {"last_update": {"read_only": True}}
        http_method_names = ["get", "post", "patch", "delete"]

    def get_matched(self, obj):
        match_map = self.context.get("match_map", {})
        return match_map.get(obj.pk, {})

    def to_representation(self, instance):
        """
        Customize the representation to include additional fields
        based on the 'accountinfo' URL parameter.
        """
        representation = super().to_representation(instance)

        # resolved per page by the viewset, nothing is queried per asset here
        # every asked column is present, empty when the template has no value
        virtual_col_map = self.context.get("virtual_col_map")
        if virtual_col_map is not None:
            values = virtual_col_map.get(instance.pk, {})
            representation["virtual_cols"] = {
                key: values.get(key) for key in self.context.get("virtual_col_keys", [])
            }

        request = self.context.get("request")
        accountinfo = None

        if request is not None:
            accountinfo = request.query_params.get("accountinfo")

        if not (accountinfo and accountinfo.lower() == "true"):
            return representation

        # accountinfo holds administrative data (TAG, location...): only
        # readers holding the accountinfo permission get it, so a user
        # (or agent account) with view_inventorybase alone cannot read it
        if not (
            request is not None
            and request.user.is_authenticated
            and request.user.has_perm("accountinfo.view_accountinfodata")
        ):
            return representation

        # get the accountinfo data first return if not found
        data = AccountinfoData.objects.filter(object_id=representation["id"]).first()
        if not data:
            return representation

        # get serialized data
        serialized_data = AccountinfoDataSerializer(data).data
        accountdata = serialized_data["accountdata"]

        if not accountdata:
            return representation

        # get config and value records based on accountdata
        config_ids = [int(key) for key in accountdata.keys()]
        configs = AccountinfoConfig.objects.filter(id__in=config_ids)
        config_mapping = {str(config.id): config.name for config in configs}

        # collect value ids
        value_ids = []
        for value in accountdata.values():
            if isinstance(value, list):
                value_ids.extend(int(val) for val in value)

        values_mapping = {}
        if value_ids:
            values = AccountinfoValue.objects.filter(id__in=value_ids)
            values_mapping = {str(value.id): value.value for value in values}

        # using a specific format for the accountinfo data (frontend requirement)
        account_data = {}
        for key, value in accountdata.items():
            field_name = config_mapping.get(key, key)
            # select
            if isinstance(value, dict):
                account_data[field_name] = value["text"]
            # checkboxes
            elif isinstance(value, list):
                transformed_values = []
                for val in value:
                    transformed_values.append(values_mapping.get(str(val), val))
                account_data[field_name] = ", ".join(transformed_values)
            # text
            else:
                account_data[field_name] = value

        representation["accountinfo"] = account_data
        return representation
