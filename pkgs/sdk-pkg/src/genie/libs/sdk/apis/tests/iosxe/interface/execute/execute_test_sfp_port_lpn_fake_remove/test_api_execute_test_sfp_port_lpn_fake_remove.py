import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.execute import (
    execute_test_sfp_port_lpn_fake_remove,
)


class TestExecuteTestSfpPortLpnFakeRemove(TestCase):

    def test_execute_test_sfp_port_lpn_fake_remove(self):
        device = Mock()
        expected_output = ""
        device.execute.return_value = expected_output

        result = execute_test_sfp_port_lpn_fake_remove(
            device,
            "active",
            1,
        )

        self.assertEqual(result, expected_output)
        expected_commands = (
            "test platform software fed switch active sfp port 1 fake-remove"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
