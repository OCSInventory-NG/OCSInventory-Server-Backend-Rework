import pytest
from config.models import Config
from rest_framework.test import APIClient

URL = "/config/telemetry-settings/"
OFF = {"enabled": False, "sample_rate": 0}


def telemetry_row(enabled=True, sample_rate=25):
    return [
        {"name": "telemetry_enabled", "value": enabled, "type": "switch"},
        {"name": "telemetry_sample_rate", "value": sample_rate, "type": "number input"},
    ]


def set_telemetry(value):
    Config.objects.update_or_create(name="telemetry", defaults={"value": value})


@pytest.mark.django_db
class TestTelemetrySettings:
    def test_requires_login(self):
        assert APIClient().get(URL).status_code == 401

    def test_user_without_permission_reads_seeded_defaults(self, make_api_client):
        response = make_api_client().get(URL)

        assert response.status_code == 200
        assert response.json() == {"enabled": False, "sample_rate": 100}

    def test_seeded_row_shape(self):
        parameters = Config.objects.get(name="telemetry").value

        assert [(p["name"], p["type"], p["value"], p["unit"]) for p in parameters] == [
            ("telemetry_enabled", "switch", False, ""),
            ("telemetry_sample_rate", "number input", 100, "percent"),
        ]
        assert all("." not in p["description"] for p in parameters)

    @pytest.mark.parametrize(
        "enabled, sample_rate",
        [(True, 25), (True, 0), (True, 100), (True, 12.5), (False, 50)],
    )
    def test_valid_row(self, make_api_client, enabled, sample_rate):
        set_telemetry(telemetry_row(enabled, sample_rate))

        assert make_api_client().get(URL).json() == {
            "enabled": enabled,
            "sample_rate": sample_rate,
        }

    def test_missing_row(self, make_api_client):
        Config.objects.filter(name="telemetry").delete()

        assert make_api_client().get(URL).json() == OFF

    @pytest.mark.parametrize(
        "value",
        [
            {"telemetry_enabled": True, "telemetry_sample_rate": 25},
            "on",
            [],
            ["telemetry_enabled", "telemetry_sample_rate"],
            telemetry_row()[:1],
            telemetry_row()[1:],
            [{"name": "telemetry_enabled", "type": "switch"}, telemetry_row()[1]],
        ],
    )
    def test_broken_row_shape(self, make_api_client, value):
        set_telemetry(value)

        assert make_api_client().get(URL).json() == OFF

    @pytest.mark.parametrize("enabled", ["true", 1, None, [True]])
    def test_switch_not_a_boolean(self, make_api_client, enabled):
        set_telemetry(telemetry_row(enabled=enabled))

        assert make_api_client().get(URL).json() == OFF

    @pytest.mark.parametrize("sample_rate", [150, 100.5, -1, "50", True, False, None])
    def test_rate_not_a_number_from_0_to_100(self, make_api_client, sample_rate):
        set_telemetry(telemetry_row(sample_rate=sample_rate))

        assert make_api_client().get(URL).json() == OFF
