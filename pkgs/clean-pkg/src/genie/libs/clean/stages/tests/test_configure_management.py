import unittest

from unittest.mock import call, Mock
from pyats.aetest.signals import TerminateStepSignal
from pyats.aetest.steps import Steps
from pyats.results import Failed, Passed

from genie.libs.clean.stages.stages import ConfigureInterfaces
from genie.libs.clean.stages.tests.utils import create_test_device
from genie.libs.clean.stages.stages import ConfigureManagement


class TestConfigureManagement(unittest.TestCase):

    def setUp(self):
        self.cls = ConfigureManagement()
        self.device = create_test_device(name='aDevice',
                                         os='iosxe',
                                         alias="deviceAlias")

    def test_configure_management(self):
        self.device.management = {
            'interface': 'Gi0/0',
            'vrf': 'Mgmt-vrf',
            'address': {
                'ipv4': '1.1.1.1/24'
            }
        }
        steps = Steps()
        self.device.execute = Mock(return_value='')
        self.device.enable = Mock()
        self.cls.configure_management(device=self.device, steps=steps)
        # Check that the result is expected
        self.assertEqual(Passed, steps.details[0].result)
        self.device.configure.assert_has_calls([
            call([
                'vrf definition Mgmt-vrf', 'address-family ipv4',
                'exit-address-family', 'address-family ipv6',
                'exit-address-family'
            ]),
            call([
                'vrf definition Mgmt-vrf', 'address-family ipv4',
                'exit-address-family', 'address-family ipv6',
                'exit-address-family'
            ]),
            call([
                'interface Gi0/0', 'vrf forwarding Mgmt-vrf',
                'ip address 1.1.1.1 255.255.255.0', 'no shutdown'
            ])
        ])

    def test_configure_management_2(self):
        self.device.management = {
            'interface': 'Gi1/0',
            'vrf': 'Mgmt-vrf',
            'dhcp_timeout': 15,
            'address': {
                'ipv4': '2.2.2.2/24'
            },
            'routes': {
                'ipv4': [{
                    'subnet': '192.168.1.0 255.255.255.0',
                    'next_hop': '172.16.1.1'
                }],
            },
            'protocols': ['http'],
        }
        steps = Steps()
        self.device.execute = Mock(return_value='')
        self.device.enable = Mock()
        self.cls.configure_management(device=self.device,
                                      steps=steps,
                                      set_hostname=True)
        # Check that the result is expected
        self.assertEqual(Passed, steps.details[0].result)
        self.device.configure.assert_has_calls([
            call('hostname aDevice'),
            call([
                'vrf definition Mgmt-vrf', 'address-family ipv4',
                'exit-address-family', 'address-family ipv6',
                'exit-address-family'
            ]),
            call([
                'vrf definition Mgmt-vrf', 'address-family ipv4',
                'exit-address-family', 'address-family ipv6',
                'exit-address-family'
            ]),
            call([
                'interface Gi1/0', 'vrf forwarding Mgmt-vrf',
                'ip address 2.2.2.2 255.255.255.0', 'no shutdown'
            ]),
            call([
                'ip route vrf Mgmt-vrf 192.168.1.0 255.255.255.0 172.16.1.1'
            ]),
            call(['ip http client source-interface Gi1/0'])
        ])

    def test_configure_management_alias_hostname(self):
        self.device.management = {
            'interface': 'Gi1/0',
            'vrf': 'Mgmt-vrf',
            'dhcp_timeout': 15,
            'address': {
                'ipv4': '2.2.2.2/24'
            },
            'routes': {
                'ipv4': [{
                    'subnet': '192.168.1.0 255.255.255.0',
                    'next_hop': '172.16.1.1'
                }],
            },
            'protocols': ['http'],
        }
        steps = Steps()
        self.device.execute = Mock(return_value='')
        self.device.enable = Mock()
        self.cls.configure_management(
            device=self.device,
            steps=steps,
            set_hostname=True,
            alias_as_hostname=True,
        )
        # Check that the result is expected
        self.assertEqual(Passed, steps.details[0].result)
        self.device.configure.assert_has_calls([call('hostname deviceAlias')])

    def test_configure_management_ping_gateway(self):
        self.device.management = {
            'interface': 'Gi1/0',
            'vrf': 'Mgmt-vrf',
            'dhcp_timeout': 15,
            'address': {
                'ipv4': '2.2.2.2/24'
            },
            'routes': {
                'ipv4': [{
                    'subnet': '192.168.1.0 255.255.255.0',
                    'next_hop': '172.16.1.1'
                }],
            },
            'gateway': {
                'ipv4': '2.2.2.2'
            },
            'protocols': ['http'],
        }
        steps = Steps()
        self.device.ping = Mock()
        self.cls.ping_gateway(
            device=self.device,
            steps=steps,
        )
        # Check that the result is expected
        self.assertEqual(Passed, steps.details[0].result)
        self.device.ping.assert_has_calls([
            call(addr='2.2.2.2',
                 vrf='Mgmt-vrf',
                 source='Gi1/0',
                 timeout=120,
                 count=5)
        ], )

    def test_configure_management_ping_gateway_without_address(self):
        self.device.management = {
            'interface': 'Gi1/0',
            'vrf': 'Mgmt-vrf',
            'gateway': {
                'ipv4': '2.2.2.1'
            },
        }
        steps = Steps()
        self.device.ping = Mock()

        with self.assertRaises(TerminateStepSignal):
            self.cls.ping_gateway(
                device=self.device,
                steps=steps,
            )

        self.assertEqual(
            "no IPv4/IPv6 management address available",
            steps.details[0].result.reason,
        )
        self.assertEqual(Failed, steps.details[0].result)
        self.device.ping.assert_not_called()

    def test_configure_management_check_management_interface_status(self):
        self.device.management = {
            'interface': 'Gi1/0',
            'vrf': 'Mgmt-vrf',
            'dhcp_timeout': 15,
            'address': {
                'ipv4': '2.2.2.2/24'
            },
            'routes': {
                'ipv4': [{
                    'subnet': '192.168.1.0 255.255.255.0',
                    'next_hop': '172.16.1.1'
                }],
            },
            'gateway': {
                'ipv4': '2.2.2.2'
            },
            'protocols': ['http'],
        }
        steps = Steps()
        self.device.parse = Mock()
        self.device.parse = Mock(return_value={
            'Gi1/0': {
                'oper_status': 'up',
                'protocol_status': 'up'
            }
        })
        self.cls.check_management_interface_status(
            device=self.device,
            steps=steps,
        )
        # Check that the result is expected
        self.assertEqual(Passed, steps.details[0].result)
        self.device.parse.assert_has_calls([call('show interface Gi1/0')])

    def test_switched_management_uses_svi_for_checks(self):
        for management in (
            {'interface': 'GigabitEthernet1/11'},
            {'interface': 'Vlan11', 'physical_interface': 'GigabitEthernet1/11'},
        ):
            with self.subTest(management=management):
                self.device.management = {
                    **management,
                    'switchport': 'access',
                    'vlan': 11,
                    'address': {'ipv4': '192.0.2.10/24'},
                    'gateway': {'ipv4': '192.0.2.1'},
                }
                self.device.parse = Mock(return_value={'Vlan11': {'oper_status': 'up'}})
                self.device.ping = Mock()
                self.cls.check_management_interface_status(device=self.device, steps=Steps())
                self.cls.ping_gateway(device=self.device, steps=Steps())
                self.device.parse.assert_called_once_with('show interface Vlan11')
                self.device.ping.assert_called_once_with(
                    addr='192.0.2.1', vrf=None, source='Vlan11', timeout=120, count=5,
                )

    def test_management_settings_use_testbed_defaults_and_stage_overrides(self):
        self.device.management = {
            'interface': 'Vlan11',
            'physical_interface': 'GigabitEthernet1/11',
            'switchport': 'access',
            'vlan': 11,
            'media_type': 'rj45',
            'address': {'ipv4': '192.0.2.10/24'},
        }
        self.device.execute = Mock(return_value='')
        self.device.api.configure_management_master_key = Mock()
        self.device.api.configure_interface_switchport_access_vlan = Mock()
        self.device.api.configure_dual_port_interface_media_type = Mock()
        self.device.api.unshut_interface = Mock()

        self.cls.configure_management(
            steps=Steps(), device=self.device, set_hostname=False,
            config_stable_time=0, media_type='sfp',
        )

        self.device.configure.assert_any_call([
            'interface Vlan11', 'ip address 192.0.2.10 255.255.255.0', 'no shutdown',
        ])
        self.device.api.configure_interface_switchport_access_vlan.assert_called_once_with(
            interface='GigabitEthernet1/11', vlan=11, mode='access',
        )
        self.device.api.configure_dual_port_interface_media_type.assert_called_once_with(
            interface='GigabitEthernet1/11', media_type='sfp',
        )

    def test_stage_options_are_passed_to_device_api(self):
        device = Mock(spec=['api', 'management'])
        device.management = {'interface': 'Vlan11'}
        device.api.configure_management = Mock()

        self.cls.configure_management(
            steps=Steps(), device=device, config_stable_time=0,
            physical_interface='GigabitEthernet1/11', switchport='access',
            vlan=11, media_type='sfp',
        )

        device.api.configure_management.assert_called_once_with(
            set_hostname=True, physical_interface='GigabitEthernet1/11',
            switchport='access', vlan=11, media_type='sfp',
        )

    def test_management_checks_use_configured_interface_on_iosxr(self):
        device = create_test_device(name='router', os='iosxr')
        interface = 'MgmtEth0/RP0/CPU0/0'
        device.management = {
            'interface': interface,
            'address': {'ipv4': '192.0.2.10/24'},
            'gateway': {'ipv4': '192.0.2.1'},
        }
        device.parse = Mock(return_value={interface: {'oper_status': 'up'}})
        device.ping = Mock()

        self.cls.check_management_interface_status(device=device, steps=Steps())
        self.cls.ping_gateway(device=device, steps=Steps())

        device.parse.assert_called_once_with(f'show interface {interface}')
        device.ping.assert_called_once_with(
            addr='192.0.2.1', vrf=None, source=interface, timeout=120, count=5,
        )

    def test_configure_management_ping_gateway_ipv6(self):
        self.device.management = {
            'interface': 'Gi1/0',
            'vrf': 'Mgmt-vrf',
            'dhcp_timeout': 15,
            'address': {
                'ipv4': '2.2.2.2/24'
            },
            'routes': {
                'ipv4': [{
                    'subnet': '192.168.1.0 255.255.255.0',
                    'next_hop': '172.16.1.1'
                }],
            },
            'gateway': {
                'ipv4': '2.2.2.2',
                'ipv6': '1.1.1.1'
            },
            'protocols': ['http'],
        }
        steps = Steps()
        self.device.ping = Mock()
        self.cls.ping_gateway(
            device=self.device,
            steps=steps,
        )
        # Check that the result is expected
        self.assertEqual(Passed, steps.details[0].result)
        self.device.ping.assert_has_calls([
            call(addr='2.2.2.2',
                 vrf='Mgmt-vrf',
                 source='Gi1/0',
                 timeout=120,
                 count=5),
            call(addr='1.1.1.1',
                 vrf='Mgmt-vrf',
                 source='Gi1/0',
                 timeout=120,
                 count=5),
        ], )


    def test_configure_management_ping_gateway_attempts(self):
        self.device.management = {
            'interface': 'Gi1/0',
            'vrf': 'Mgmt-vrf',
            'dhcp_timeout': 15,
            'address': {
                'ipv4': '2.2.2.2/24'
            },
            'routes': {
                'ipv4': [{
                    'subnet': '192.168.1.0 255.255.255.0',
                    'next_hop': '172.16.1.1'
                }],
            },
            'gateway': {
                'ipv4': '2.2.2.2',
                'ipv6': '1.1.1.1'
            },
            'protocols': ['http'],
            'ping_attempts': 5,
            'ping_sleep': 5,
        }
        steps = Steps()
        self.device.ping = Mock()
        self.cls.ping_gateway(
            device=self.device,
            steps=steps,
        )
        # Check that the result is expected
        self.assertEqual(Passed, steps.details[0].result)
        self.device.ping.assert_has_calls([
            call(addr='2.2.2.2',
                 vrf='Mgmt-vrf',
                 source='Gi1/0',
                 timeout=120,
                 count=5),
            call(addr='1.1.1.1',
                 vrf='Mgmt-vrf',
                 source='Gi1/0',
                 timeout=120,
                 count=5),
        ], )

class TestConfigureInterfaces(unittest.TestCase):

    def setUp(self):
        self.cls = ConfigureInterfaces()
        self.device = Mock()
        self.device.interfaces = {}
        self.device.custom_config_cli = None
        self.device.build_config = None

    def test_configure_interfaces_name_match(self):
        # Mock interface object
        iface_obj = Mock()
        iface_obj.name = 'GigabitEthernet0/1'
        iface_obj.alias = 'mgmt0'
        iface_obj.stackwise_virtual_link = False
        iface_obj.enabled = None
        iface_obj.breakout = False
        iface_obj.build_config = Mock(return_value='interface Gi0/1\n no shutdown')

        self.device.interfaces = {'GigabitEthernet0/1': iface_obj}

        # Interface matches by name
        interfaces = {'GigabitEthernet0/1': {'attributes': ['enabled']}}
        steps = Steps()
        self.cls.configure_interfaces(device=self.device, steps=steps, interfaces=interfaces)

        iface_obj.build_config.assert_called_once_with(attributes={'enabled': True}, apply=False)
        self.device.configure.assert_called_once_with(['interface Gi0/1', ' no shutdown'])

    def test_configure_interfaces_alias_match(self):
        # Mock interface object
        iface_obj = Mock()
        iface_obj.name = 'GigabitEthernet0/2'
        iface_obj.alias = 'mgmt0'
        iface_obj.stackwise_virtual_link = False
        iface_obj.enabled = None
        iface_obj.breakout = False
        iface_obj.build_config = Mock(return_value='interface Gi0/2\n no shutdown')

        self.device.interfaces = {'GigabitEthernet0/2': iface_obj}

        # Interface matches by alias
        interfaces = {'mgmt0': {'attributes': ['enabled']}}
        steps = Steps()
        self.cls.configure_interfaces(device=self.device, steps=steps, interfaces=interfaces)

        iface_obj.build_config.assert_called_once_with(attributes={'enabled': True}, apply=False)
        self.device.configure.assert_called_once_with(['interface Gi0/2', ' no shutdown'])
