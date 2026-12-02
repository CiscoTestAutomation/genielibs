import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    show_switch_redirect,
)


class TestShowSwitchRedirect(TestCase):

    def test_show_switch_redirect(self):
        device = Mock()
        device.execute.return_value = None

        result = show_switch_redirect(
            device,
            "flash",
            "test.txt",
        )

        self.assertIsNone(result)
        expected_commands = "show switch | redirect flash:test.txt"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
