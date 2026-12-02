import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.acl.clear import (
    clear_access_list_counters,
)


class TestClearAccessListCounters(TestCase):

    def test_clear_access_list_counters(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_access_list_counters(
            device,
            "",
        )

        self.assertIsNone(result)
        expected_commands = "clear access-list counters "
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
