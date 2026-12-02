from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.vrf.configure import (
    configure_vrf_route_replicate_from_vrf,
)


class TestConfigureVrfRouteReplicateFromVrf(TestCase):

    def test_configure_bgp_route_replicate(self):
        device = Mock()

        configure_vrf_route_replicate_from_vrf(
            device=device,
            vrf_name='tc13_external',
            address_family='ipv4',
            source_vrf='green',
            route_protocol='bgp',
            bgp_as=65001,
            route_map='TC13-GREEN-TO-EXTERNAL')

        device.configure.assert_called_once_with([
            'vrf definition tc13_external',
            'address-family ipv4',
            'route-replicate from vrf green unicast bgp 65001 '
            'route-map TC13-GREEN-TO-EXTERNAL',
            'exit-address-family',
        ])

    def test_configure_connected_route_replicate(self):
        device = Mock()

        configure_vrf_route_replicate_from_vrf(
            device=device,
            vrf_name='green',
            address_family='ipv4',
            source_vrf='tc13_external',
            route_protocol='connected',
            route_map='TC13-EXTERNAL-TO-GREEN')

        device.configure.assert_called_once_with([
            'vrf definition green',
            'address-family ipv4',
            'route-replicate from vrf tc13_external unicast connected '
            'route-map TC13-EXTERNAL-TO-GREEN',
            'exit-address-family',
        ])

    def test_configure_bgp_route_replicate_requires_bgp_as(self):
        with self.assertRaisesRegex(ValueError, 'bgp_as is required'):
            configure_vrf_route_replicate_from_vrf(
                device=Mock(),
                vrf_name='tc13_external',
                address_family='ipv4',
                source_vrf='green',
                route_protocol='bgp')

    def test_configure_vrf_route_replicate_from_vrf(self):
        self.device = Mock()
        configure_vrf_route_replicate_from_vrf(self.device,
                                               vrf_name='green',
                                               address_family='ipv4', 
                                               source_vrf='global',
                                               route_protocol='ospf',
                                               route_map='RMAP1',
                                               ospf_process_id=140)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['vrf definition green', 'address-family ipv4', 'route-replicate from vrf global unicast ospf 140 route-map RMAP1', 'exit-address-family'],)
        )

    def test_configure_vrf_route_replicate_from_vrf_1(self):
        self.device = Mock()
        configure_vrf_route_replicate_from_vrf(self.device, 
            vrf_name='tc13_external', 
            address_family='ipv4',
            source_vrf='green',
            route_protocol='bgp',
            route_map='TC13-GREEN-TO-EXTERNAL',
            bgp_as=65001)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['vrf definition tc13_external', 'address-family ipv4', 'route-replicate from vrf green unicast bgp 65001 route-map TC13-GREEN-TO-EXTERNAL', 'exit-address-family'],)
        )

    def test_configure_vrf_route_replicate_from_vrf_2(self):
        self.device = Mock()
        configure_vrf_route_replicate_from_vrf(self.device, 
            vrf_name='green',
            address_family='ipv4',
            source_vrf='tc13_external',
            route_protocol='connected',
            route_map='TC13-EXTERNAL-TO-GREEN')
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['vrf definition green', 'address-family ipv4', 'route-replicate from vrf tc13_external unicast connected route-map TC13-EXTERNAL-TO-GREEN', 'exit-address-family'],)
        )

    def test_configure_ospf_route_replicate_requires_ospf_process_id(self):
        with self.assertRaisesRegex(ValueError, 'ospf_process_id is required'):
            configure_vrf_route_replicate_from_vrf(
                device=Mock(),
                vrf_name='tc13_external',
                address_family='ipv4',
                source_vrf='green',
                route_protocol='ospf')
