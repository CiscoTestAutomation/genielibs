import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_terminal_no_editing,
    execute_show_platform_hardware_qfp_active_feature_cts_datapath_cache_data,
)


class TestTerminalAndCtsCacheExecuteApis(unittest.TestCase):

    def setUp(self):
        self.device = Mock()
        self.device.name = "uut"
        self.device.execute.return_value = "output"

    def test_execute_terminal_no_editing(self):
        self.assertEqual(execute_terminal_no_editing(self.device), "output")
        self.device.execute.assert_called_once_with("terminal no editing")

    def test_execute_cts_datapath_cache_data(self):
        result = execute_show_platform_hardware_qfp_active_feature_cts_datapath_cache_data(
            self.device)
        self.assertEqual(result, "output")
        self.device.execute.assert_called_once_with(
            "show platform hardware qfp active feature cts datapath cache-data")


if __name__ == "__main__":
    unittest.main()
