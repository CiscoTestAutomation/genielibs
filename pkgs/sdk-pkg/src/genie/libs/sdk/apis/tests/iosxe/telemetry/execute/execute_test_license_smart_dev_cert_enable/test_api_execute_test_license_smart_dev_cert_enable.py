import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.telemetry.execute import (
    execute_test_license_smart_dev_cert_enable,
)


class TestExecuteTestLicenseSmartDevCertEnable(TestCase):

    def test_execute_test_license_smart_dev_cert_enable(self):
        device = Mock()
        expected_output = ""
        device.execute.return_value = expected_output

        result = execute_test_license_smart_dev_cert_enable(
            device,
        )

        self.assertEqual(result, expected_output)
        expected_commands = "test license smart dev-cert Enable"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
