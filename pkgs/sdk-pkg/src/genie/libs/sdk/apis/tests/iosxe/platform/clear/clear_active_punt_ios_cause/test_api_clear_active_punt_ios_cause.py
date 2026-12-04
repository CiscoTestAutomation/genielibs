import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.clear import (
    clear_active_punt_ios_cause,
)


class TestClearActivePuntIosCause(TestCase):

    def test_clear_active_punt_ios_cause(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_active_punt_ios_cause(
            device,
            "active",
        )

        self.assertIsNone(result)
        expected_commands = (
            "show platform software fed switch active punt ios-cause clear"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
