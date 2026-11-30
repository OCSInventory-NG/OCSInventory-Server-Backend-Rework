from django.db import migrations

TELEMETRY_PARAMETERS = [
    {
        "name": "telemetry_enabled",
        "description": "Send anonymous console usage traces to the collector "
        "set in the console configuration file",
        "value": False,
        "type": "switch",
        "unit": "",
    },
    {
        "name": "telemetry_sample_rate",
        "description": "Percentage of console sessions that send traces",
        "value": 100,
        "type": "number input",
        "unit": "percent",
    },
]


def add_telemetry_config(apps, schema_editor):
    Config = apps.get_model("config", "Config")
    if Config.objects.filter(name="telemetry").exists():
        return

    Config.objects.create(name="telemetry", value=TELEMETRY_PARAMETERS)


def remove_telemetry_config(apps, schema_editor):
    Config = apps.get_model("config", "Config")
    Config.objects.filter(name="telemetry").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("config", "0004_legacy_reconciliation"),
    ]

    operations = [
        migrations.RunPython(add_telemetry_config, remove_telemetry_config),
    ]
