from unittest import TestCase
from genie.libs.sdk.apis.iosxe.routing.configure import unconfigure_routing_static_route
from unittest.mock import Mock


class TestUnconfigureRoutingStaticRoute(TestCase):

    def test_unconfigure_routing_static_route(self):
        self.device = Mock()
        result = unconfigure_routing_static_route(self.device, '0.0.0.0', '0.0.0.0', 'WAN_VRF', None, '17.17.17.1')
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['no ip route vrf WAN_VRF 0.0.0.0 0.0.0.0 17.17.17.1'],)
        )

    def test_unconfigure_vrf_static_route_with_interface_and_next_hop(self):
        device = Mock()

        unconfigure_routing_static_route(
            device,
            '144.1.1.0',
            '255.255.255.0',
            vrf='red',
            interface='GigabitEthernet3.100',
            destination_address='133.1.1.2',
        )

        self.assertEqual(
            device.configure.call_args.args,
            ([
                'no ip route vrf red 144.1.1.0 255.255.255.0 '
                'GigabitEthernet3.100 133.1.1.2'
            ],),
        )
