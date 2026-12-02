import unittest
from unittest.mock import Mock
from genie.libs.sdk.apis.iosxe.routing.configure import (
    configure_routing_static_route
)


class TestConfigureRoutingStaticRoute(unittest.TestCase):

    def test_configure_routing_static_route(self):
        device = Mock()

        result = configure_routing_static_route(
            device,
            '7.7.7.0',
            '255.255.255.0',
            None,
            None,
            None,
            True,
            6
        )

        self.assertEqual(result, None)
        self.assertEqual(
            device.configure.mock_calls[0].args,
             (['ip route 7.7.7.0 255.255.255.0 dhcp 6'],)
        )

    def test_configure_vrf_static_route_with_interface_and_next_hop(self):
        device = Mock()

        configure_routing_static_route(
            device,
            '144.1.1.0',
            '255.255.255.0',
            interface='GigabitEthernet3.100',
            destination_address='133.1.1.2',
            vrf='red',
        )

        self.assertEqual(
            device.configure.call_args.args,
            ([
                'ip route vrf red 144.1.1.0 255.255.255.0 '
                'GigabitEthernet3.100 133.1.1.2'
            ],),
        )
