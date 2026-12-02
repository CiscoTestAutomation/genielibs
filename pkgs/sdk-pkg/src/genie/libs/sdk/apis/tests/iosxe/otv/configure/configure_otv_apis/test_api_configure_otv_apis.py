import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.otv.configure import (
    configure_otv_bridge_domain,
    configure_otv_overlay,
    configure_otv_site,
    unconfigure_otv_site,
)


class TestConfigureOtvApis(TestCase):

    def test_configure_otv_site(self):
        device = Mock()
        configure_otv_site(device, "0000.0000.0001", 2)
        device.configure.assert_called_once_with([
            "otv site bridge-domain 2",
            "otv site-identifier 0000.0000.0001",
        ])

    def test_unconfigure_otv_site(self):
        device = Mock()
        unconfigure_otv_site(device, "0000.0000.0002", 2)
        device.configure.assert_called_once_with([
            "no otv site bridge-domain 2",
            "no otv site-identifier 0000.0000.0002",
        ])

    def test_configure_unicast_otv_overlay(self):
        device = Mock()
        configure_otv_overlay(
            device,
            overlay_id=1,
            join_interface="GigabitEthernet0/0/1",
            mode="unicast",
            adjacency_server=True,
        )
        device.configure.assert_called_once_with([
            "interface Overlay 1",
            "otv join-interface GigabitEthernet0/0/1",
            "otv adjacency-server unicast-only",
        ])

    def test_configure_multicast_otv_overlay(self):
        device = Mock()
        configure_otv_overlay(
            device,
            overlay_id=1,
            join_interface="GigabitEthernet0/0/1",
            mode="multicast",
            control_group="239.1.1.1",
            data_group="232.1.1.0",
        )
        device.configure.assert_called_once_with([
            "interface Overlay 1",
            "otv join-interface GigabitEthernet0/0/1",
            "otv control-group 239.1.1.1",
            "otv data-group 232.1.1.0/24",
        ])

    def test_configure_otv_bridge_domain(self):
        device = Mock()
        configure_otv_bridge_domain(
            device,
            age_time=30,
            overlay="Overlay1",
            delayed_deletion_interval=10,
        )
        device.configure.assert_called_once_with([
            "bridge-domain otv default age-time 30",
            "otv isis Overlay1",
            " delayed-deletion-interval 10",
        ])


if __name__ == "__main__":
    unittest.main()
