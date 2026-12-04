import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_static_channel_group_members,
)


class TestConfigureStaticChannelGroupMembers(TestCase):

    def test_configure_static_channel_group_members(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_static_channel_group_members(
            device, ["Te1/0/1", "Te1/0/2"], 7)

        self.assertIsNone(result)
        self.assertEqual(device.configure.call_count, 2)
        device.configure.assert_any_call([
            "interface Te1/0/1", "no shutdown", "channel-group 7"])
        device.configure.assert_any_call([
            "interface Te1/0/2", "no shutdown", "channel-group 7"])


if __name__ == "__main__":
    unittest.main()
