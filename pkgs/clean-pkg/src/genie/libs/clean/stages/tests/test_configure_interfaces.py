import unittest

from unittest.mock import call, Mock
from pyats.aetest.signals import AEtestSkippedSignal
from pyats.results import Passed
from pyats.aetest.steps import Steps
from ipaddress import IPv4Address
from genie.libs.conf.interface import PhysicalInterface as BasePhysicalInterface
from genie.libs.conf.interface.iosxe.interface import PhysicalInterface
from genie.libs.conf.interface.iosxe.cat9k.c9500.c9500_28C8D.interface import PhysicalInterface as DetailedPhysicalInterface
from genie.libs.clean.stages.tests.utils import create_test_device
from genie.libs.clean.stages.stages import ConfigureInterfaces
from genie.libs.clean.stages.linux.stages import ConfigureInterfaces as LinuxConfigureInterfaces


class TestConfigureInterfaces(unittest.TestCase):

    def setUp(self):
        self.cls = ConfigureInterfaces()
        self.device = create_test_device(
            name='aDevice', os='iosxe')
        self.invalid_device = create_test_device(
            name='aDevice', os='invalid')
        self.detailed_devices = create_test_device(
            name='aDevice', os='iosxe', platform='cat9k',
            model='c9500', pid='C9500X-28C8D')
        self.svl_devices = create_test_device(
            name='aDevice', os='iosxe', platform='cat9k',
            model='c9500', chassis_type='stackwise_virtual')

    def test_configure_interfaces(self):
        intf = PhysicalInterface(device=self.device, name='GigabitEthernet0/0')
        self.device.interfaces = {
            'GigabitEthernet0/0': intf
        }
        steps = Steps()

        self.cls.configure_interfaces(
            device=self.device,
            steps=steps)

        self.assertTrue(intf.enabled)

    def test_configure_invalid_device(self):
        intf = BasePhysicalInterface(device=self.invalid_device, name='GigabitEthernet0/0')
        self.invalid_device.interfaces = {
            'GigabitEthernet0/0': intf
        }
        steps = Steps()
        with self.assertRaises(AEtestSkippedSignal):
            self.cls.configure_interfaces(
                device=self.invalid_device,
                steps=steps)

        self.assertTrue(intf.enabled)
        self.invalid_device.configure.assert_not_called()

    def test_configure_detailed_interfaces(self):
        intf = DetailedPhysicalInterface(device=self.device, name='GigabitEthernet0/0')
        intf.breakout = 'True'
        self.detailed_devices.interfaces = {
            'GigabitEthernet0/0': intf
        }
        steps = Steps()

        self.cls.configure_interfaces(
            device=self.detailed_devices,
            steps=steps)

        self.assertEqual(self.device.custom_config_cli, '\nhw-module breakout 0')
        
    def test_skip_svl_configure_interfaces(self):
        intf = DetailedPhysicalInterface(device=self.device, name='GigabitEthernet0/0')
        intf.stackwise_virtual_link = 'True'
        self.svl_devices.configure = Mock()
        
        self.svl_devices.interfaces = {
            'GigabitEthernet0/0': intf}

        steps = Steps()

        with self.assertRaises(AEtestSkippedSignal):
            self.cls.configure_interfaces(
                device=self.svl_devices,
                steps=steps)
        self.svl_devices.configure.assert_not_called()

    def test_no_interfaces_is_skipped(self):
        with self.assertRaisesRegex(
                AEtestSkippedSignal, 'No interface configuration to apply'):
            self.cls.configure_interfaces(steps=Steps(), device=self.device)

        self.device.configure.assert_not_called()

    def test_no_matching_interfaces_is_skipped(self):
        intf = PhysicalInterface(device=self.device, name='GigabitEthernet0/0')
        intf.build_config = Mock()

        for interfaces in ({}, {'Loopback.*': {'attributes': ['enabled']}}):
            with self.subTest(interfaces=interfaces):
                with self.assertRaises(AEtestSkippedSignal):
                    self.cls.configure_interfaces(
                        steps=Steps(), device=self.device, interfaces=interfaces)

        intf.build_config.assert_not_called()
        self.device.configure.assert_not_called()

    def test_empty_generated_configuration_is_skipped(self):
        intf = PhysicalInterface(device=self.device, name='GigabitEthernet0/0')

        for config in ('', '\n  \n\t'):
            with self.subTest(config=repr(config)):
                intf.build_config = Mock(return_value=config)
                with self.assertRaises(AEtestSkippedSignal):
                    self.cls.configure_interfaces(
                        steps=Steps(), device=self.device)

        self.device.configure.assert_not_called()

    def test_custom_configuration_without_interfaces_is_applied(self):
        self.device.custom_config_cli = 'hostname aDevice'
        self.device.build_config = Mock(return_value='hostname aDevice')

        self.cls.configure_interfaces(steps=Steps(), device=self.device)

        self.device.configure.assert_called_once_with(['hostname aDevice'])

    def test_configuration_failure_is_not_skipped(self):
        PhysicalInterface(device=self.device, name='GigabitEthernet0/0')
        self.device.configure.side_effect = RuntimeError('Configuration failed')

        with self.assertRaisesRegex(RuntimeError, 'Configuration failed'):
            self.cls.configure_interfaces(steps=Steps(), device=self.device)

    def test_linux_no_configuration_is_skipped(self):
        device = create_test_device(name='linuxDevice', os='linux')
        device.execute = Mock()

        with self.assertRaises(AEtestSkippedSignal):
            LinuxConfigureInterfaces().configure_interfaces(
                steps=Steps(), device=device)

        device.execute.assert_not_called()
        device.configure.assert_not_called()

    def test_linux_configuration_is_executed(self):
        device = create_test_device(name='linuxDevice', os='linux')
        device.execute = Mock()
        device.custom_config_cli = 'ip link set dev eth0 up'
        device.build_config = Mock(return_value=device.custom_config_cli)

        LinuxConfigureInterfaces().configure_interfaces(
            steps=Steps(), device=device)

        device.execute.assert_called_once_with('ip link set dev eth0 up')
        device.configure.assert_not_called()

    def test_ipv4_disables_switchport(self):

        intf = PhysicalInterface(device=self.device, name='GigabitEthernet1/0/1')
        intf.ipv4 = IPv4Address('10.1.1.1')
        self.device.interfaces = {
            'GigabitEthernet1/0/1': intf
        }
        steps = Steps()

        self.cls.configure_interfaces(
            device=self.device,
            steps=steps,
            interfaces={
                '.*': {
                    'attributes': ['enabled', 'ipv4', 'switchport', 'breakout']
                }
            })

        self.assertFalse(intf.switchport)
        self.device.configure.assert_called_once()
        config_lines = self.device.configure.call_args[0][0]
        self.assertIn('no switchport', '\n'.join(config_lines))
