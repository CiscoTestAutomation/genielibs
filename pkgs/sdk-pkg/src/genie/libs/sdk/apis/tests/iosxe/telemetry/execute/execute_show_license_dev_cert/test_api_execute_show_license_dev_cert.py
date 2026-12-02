import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.telemetry.execute import (
    execute_show_license_dev_cert,
)


class TestExecuteShowLicenseDevCert(TestCase):

    def test_execute_show_license_dev_cert(self):
        device = Mock()
        expected_output = (
            "License Certificates\r\n"
            "Production Cert: False\r\n"
            "SmartAgentDelayCertValidation: False"
        )
        device.execute.return_value = expected_output

        result = execute_show_license_dev_cert(
            device,
        )

        self.assertEqual(result, expected_output)
        expected_commands = "show license tech support | inc Cert"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
