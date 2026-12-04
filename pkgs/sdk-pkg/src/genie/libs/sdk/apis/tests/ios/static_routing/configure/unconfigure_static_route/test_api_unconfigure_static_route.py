from unittest import TestCase
from unittest.mock import Mock
from genie.libs.sdk.apis.ios.static_routing.configure import unconfigure_static_route
from unicon.core.errors import SubCommandFailure


class TestUnconfigureStaticRoute(TestCase):

    def test_unconfigure_static_route(self):
        self.device = Mock()
        unconfigure_static_route(
            self.device, '10.2.0.0', '255.255.255.0', '10.1.1.1'
        )
        self.device.configure.assert_called_once_with(
            "no ip route 10.2.0.0 255.255.255.0 10.1.1.1"
        )

    def test_unconfigure_static_route_by_interface(self):
        self.device = Mock()
        unconfigure_static_route(
            self.device, '10.2.0.0', '255.255.255.0', interface='Tunnel0'
        )
        self.device.configure.assert_called_once_with(
            "no ip route 10.2.0.0 255.255.255.0 Tunnel0"
        )

    def test_unconfigure_static_route_by_interface_and_next_hop(self):
        device = Mock()
        unconfigure_static_route(
            device, '10.2.0.0', '255.255.255.0', '10.1.1.1', 'Tunnel0'
        )
        device.configure.assert_called_once_with(
            "no ip route 10.2.0.0 255.255.255.0 Tunnel0 10.1.1.1"
        )

    def test_unconfigure_static_route_requires_interface_or_next_hop(self):
        device = Mock()
        with self.assertRaises(ValueError):
            unconfigure_static_route(device, '10.2.0.0', '255.255.255.0')
        device.configure.assert_not_called()

    def test_unconfigure_static_route_raises_on_device_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            unconfigure_static_route(
                device, '10.2.0.0', '255.255.255.0', '10.1.1.1'
            )
