from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.qos.configure import configure_plim_qos_on_interface


class TestConfigurePlimQosOnInterface(TestCase):

    def test_configure_and_remove_plim_qos_settings(self):
        device = Mock()

        configure_plim_qos_on_interface(
            device,
            interface="GigabitEthernet3/0/4",
            strict_priority_pause_enable=False,
            ip_dscp_based=True,
            ipv_tc_zero_strict_priority=True,
        )

        self.assertEqual(
            device.configure.call_args.args[0],
            [
                "interface GigabitEthernet3/0/4",
                " no plim qos input queue strict-priority pause enable",
                " plim qos in map ip dscp-based",
                " plim qos in map ipv tc 0 queue strict-priority",
            ],
        )

        configure_plim_qos_on_interface(
            device,
            interface="GigabitEthernet3/0/4",
            ip_dscp_based=False,
            ipv_tc_zero_strict_priority=False,
        )

        self.assertEqual(
            device.configure.call_args.args[0],
            [
                "interface GigabitEthernet3/0/4",
                " no plim qos in map ip dscp-based",
                " no plim qos in map ipv tc 0 queue strict-priority",
            ],
        )
