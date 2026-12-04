import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.telemetry.execute import (
    execute_test_platform_sw_product_analytics_send,
)


class TestExecuteTestPlatformSwProductAnalyticsSend(TestCase):

    def test_execute_test_platform_sw_product_analytics_send(self):
        device = Mock()
        expected_output = ""
        device.execute.return_value = expected_output

        result = execute_test_platform_sw_product_analytics_send(
            device,
        )

        self.assertEqual(result, expected_output)
        expected_commands = "test platform software product-analytics send"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
