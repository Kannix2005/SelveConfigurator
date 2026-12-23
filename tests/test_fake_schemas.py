"""The input rules of the fake against the real ones of the integration.

Needs a Python with Home Assistant and the integration repository as working directory:
    cd ../homeassistant-selve && <venv>/bin/python -m unittest discover -s ../SelveConfigurator-main/tests
Skipped otherwise.
"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "dev"))
import fake_ha  # noqa: E402

sys.path.append(os.getcwd())
try:
    from custom_components.selve import SERVICE_SCHEMAS
    import voluptuous as vol  # after Home Assistant, which may put its own in this place
except ImportError:
    SERVICE_SCHEMAS = None

PROBES = (0, 1, 5, 63, 64, -1, 1.5, True, None, "", "3", " 3 ", "abc", "1.5", "0,1", "0,64", "on", "off",
          "true", [], [0, 1], ["2"], [64], {}, "SHUTTER", "UNKNOWN", "DEVICE", "COMMEO", "IVEO", "GROUP",
          "SELECT", "STOREPOSITION", "STOP", "UP", "DRIVEUP", "POSITION_1", "POS1", "MANUAL", "FORCED",
          "NONE", "MULTIREPEAT", "UP_ON")


def _accepted(check, data):
    try:
        check(data)
        return True
    except Exception:  # the fake raises ValueError / TypeError, the schemas their own Invalid
        return False


def _valid_value(check):
    return next(probe for probe in PROBES if _accepted(check, probe))


@unittest.skipIf(SERVICE_SCHEMAS is None, "Home Assistant and the integration are not available")
class FakeSchemas(unittest.TestCase):
    def test_services_with_fields_are_the_same(self):
        self.assertEqual(set(fake_ha.RULES), {name for name, schema in SERVICE_SCHEMAS.items() if schema})

    def test_fields_and_values_are_judged_alike(self):
        for service, fields in fake_ha.RULES.items():
            schema = SERVICE_SCHEMAS[service]
            real = {str(key): isinstance(key, vol.Required) for key in schema.schema}
            self.assertEqual({k: d is fake_ha.REQUIRED for k, (_, d) in fields.items()}, real, service)
            base = {name: _valid_value(check) for name, (check, _) in fields.items()}

            def fake(data):
                return fake_ha.validate(service, data)

            for data in [base, {}] + [{**base, name: probe} for name in fields for probe in PROBES]:
                self.assertEqual(_accepted(fake, data), _accepted(schema, data), (service, data))


if __name__ == "__main__":
    unittest.main()
