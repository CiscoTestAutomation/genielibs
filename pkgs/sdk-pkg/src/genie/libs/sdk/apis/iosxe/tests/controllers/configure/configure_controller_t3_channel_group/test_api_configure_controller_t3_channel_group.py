from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.controllers.configure import (
    configure_controller_t3_channel_group,
    unconfigure_controller_t3_channel_group,
)


class TestControllerT3ChannelGroup(TestCase):
    def setUp(self):
        self.device = Mock()

    def test_configure_controller_t3_channel_group(self):
        configure_controller_t3_channel_group(
            self.device, "0/0/0", "long", "1", "1", "1-24"
        )

        self.device.configure.assert_called_once_with(
            [
                "controller t3 0/0/0",
                "cablelength long",
                "t1 1 channel-group 1 timeslots 1-24",
            ]
        )

    def test_unconfigure_controller_t3_channel_group(self):
        unconfigure_controller_t3_channel_group(
            self.device, "0/0/0", "long", "1", "1", "1-24"
        )

        self.device.configure.assert_called_once_with(
            [
                "controller t3 0/0/0",
                "no cablelength long",
                "no t1 1 channel-group 1 timeslots 1-24",
            ]
        )
