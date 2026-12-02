import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_port_channel_load_balancing,
)


class TestConfigurePortChannelLoadBalancing(TestCase):

    def test_configure_port_channel_load_balancing(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_port_channel_load_balancing(device, 1, "vlan")

        self.assertIsNone(result)
        device.configure.assert_called_once_with([
            "interface port-channel 1", "load-balancing vlan"])


if __name__ == "__main__":
    unittest.main()
