import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.telemetry.execute import (
    execute_clear_platform_software_product_analytics_report,
)


class TestExecuteClearPlatformSoftwareProductAnalyticsReport(TestCase):

    def test_execute_clear_platform_software_product_analytics_report(self):
        device = Mock()
        expected_output = ""
        device.execute.return_value = expected_output

        result = execute_clear_platform_software_product_analytics_report(
            device,
        )

        self.assertEqual(result, expected_output)
        expected_commands = "clear platform software product-analytics report"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
