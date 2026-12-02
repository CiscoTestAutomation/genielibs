from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    configure_platform_urpf_loose_counter,
    unconfigure_platform_urpf_loose_counter,
)


class TestPlatformUrpfLooseCounter(TestCase):

    def test_configure_ipv4(self):
        device = Mock()

        configure_platform_urpf_loose_counter(device, 'ipv4')

        device.configure.assert_called_once_with(
            'platform urpf loose counter ipv4 supress asymmetric_only')

    def test_unconfigure_ipv6(self):
        device = Mock()

        unconfigure_platform_urpf_loose_counter(
            device, 'ipv6', suppression_mode='asymmetric_only')

        device.configure.assert_called_once_with(
            'no platform urpf loose counter ipv6 supress asymmetric_only')

    def test_reject_invalid_address_family(self):
        device = Mock()

        with self.assertRaises(ValueError):
            configure_platform_urpf_loose_counter(device, 'ip')

        device.configure.assert_not_called()
