import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.acl.clear import (
    clear_ip_reflexive_list,
)


class TestClearIpReflexiveList(TestCase):

    def test_clear_ip_reflexive_list(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_ip_reflexive_list(
            device,
            "*",
        )

        self.assertIsNone(result)
        expected_commands = "clear ip reflexive-list *"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
