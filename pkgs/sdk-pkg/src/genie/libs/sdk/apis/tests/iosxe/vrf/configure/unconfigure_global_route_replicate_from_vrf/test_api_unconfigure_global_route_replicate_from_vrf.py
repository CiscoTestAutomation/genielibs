from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.vrf.configure import (
    unconfigure_global_route_replicate_from_vrf,
)


class TestUnconfigureGlobalRouteReplicateFromVrf(TestCase):

    def test_unconfigure_bgp_route_replicate(self):
        device = Mock()

        unconfigure_global_route_replicate_from_vrf(
            device=device,
            address_family='ipv4',
            source_vrf='tc16_vrf',
            route_protocol='bgp',
            bgp_as=65001,
            route_map='TC16-VRF-TO-GRT')

        device.configure.assert_called_once_with([
            'global-address-family ipv4',
            'no route-replicate from vrf tc16_vrf unicast bgp 65001 '
            'route-map TC16-VRF-TO-GRT',
        ])

    def test_unconfigure_connected_route_replicate(self):
        device = Mock()

        unconfigure_global_route_replicate_from_vrf(
            device=device,
            address_family='ipv4',
            source_vrf='tc16_vrf',
            route_protocol='connected')

        device.configure.assert_called_once_with([
            'global-address-family ipv4',
            'no route-replicate from vrf tc16_vrf unicast connected',
        ])

    def test_unconfigure_global_route_replicate_from_vrf(self):
        self.device = Mock()
        unconfigure_global_route_replicate_from_vrf(
            self.device,
            address_family='ipv4',
            source_vrf='global',
            route_protocol='ospf',
            route_map='RMAP1',
            ospf_process_id=140)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['global-address-family ipv4',
              'no route-replicate from vrf global unicast ospf 140 route-map RMAP1'],)
        )
