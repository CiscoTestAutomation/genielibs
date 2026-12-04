import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.clear import (
    execute_clear,
)


class TestExecuteClear(TestCase):

    def test_execute_clear(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_clear(
            device,
            "ipv6 pim reset",
        )

        self.assertIsNone(result)
        expected_commands = [
            "clear ipv6 pim reset",
        ]
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
