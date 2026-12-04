import unittest
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.iosxe.routing.configure import (
    configure_routing_ip_route_vrf
)


class TestConfigureRoutingIpRouteVrf(unittest.TestCase):

    def test_configure_routing_ip_route_vrf(self):
        device = Mock()

        result = configure_routing_ip_route_vrf(
            device,
            '1.0.0.1',
            '255.0.0.0',
            'UNDERLAY',
            'GigabitEthernet10',
            '11.11.11.2'
        )

        self.assertEqual(result, None)
        self.assertEqual(
            device.configure.mock_calls[0].args,
            ('ip route vrf UNDERLAY 1.0.0.1 255.0.0.0 GigabitEthernet10 11.11.11.2',)
        )

    def test_configure_routing_ip_route_vrf_global(self):
        device = Mock()

        result = configure_routing_ip_route_vrf(
            device,
            '3.3.3.0',
            '255.255.255.0',
            'green',
            'GigabitEthernet0/1/3',
            '3.3.3.2',
            global_next_hop=True
        )

        self.assertEqual(result, None)
        self.assertEqual(
            device.configure.mock_calls[0].args,
            ('ip route vrf green 3.3.3.0 255.255.255.0 GigabitEthernet0/1/3 3.3.3.2 global',)
        )

    def test_configure_routing_ip_route_vrf_interface_only_no_global(self):
        device = Mock()

        configure_routing_ip_route_vrf(
            device,
            '1.0.0.1',
            '255.0.0.0',
            'UNDERLAY',
            interface='GigabitEthernet10'
        )

        self.assertEqual(
            device.configure.mock_calls[0].args,
            ('ip route vrf UNDERLAY 1.0.0.1 255.0.0.0 GigabitEthernet10',)
        )

    def test_configure_routing_ip_route_vrf_no_interface_no_dest(self):
        device = Mock()

        with self.assertRaises(SubCommandFailure):
            configure_routing_ip_route_vrf(
                device, '1.0.0.1', '255.0.0.0', 'UNDERLAY'
            )
        device.configure.assert_not_called()

    def test_configure_routing_ip_route_vrf_global_without_next_hop(self):
        device = Mock()

        with self.assertRaises(SubCommandFailure):
            configure_routing_ip_route_vrf(
                device,
                '1.0.0.1',
                '255.0.0.0',
                'UNDERLAY',
                interface='GigabitEthernet10',
                global_next_hop=True
            )
        device.configure.assert_not_called()
