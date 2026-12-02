import os
import unittest
from ipaddress import IPv4Interface
from unittest.mock import Mock, patch, call
from pyats.topology import loader
from genie.libs.sdk.apis.iosxe.management.configure import configure_management


class TestConfigureManagement(unittest.TestCase):

    @classmethod
    def setUpClass(self):
        testbed = f"""
        devices:
          vmtb-isr4451:
            connections:
              defaults:
                class: unicon.Unicon
              a:
                command: mock_device_cli --os iosxe --mock_data_dir {os.path.dirname(__file__)}/mock_data --state connect
                protocol: unknown
            os: iosxe
            platform: iosxe
            type: iosxe
        """
        self.testbed = loader.load(testbed)
        self.device = self.testbed.devices['vmtb-isr4451']
        self.device.connect(
            learn_hostname=True,
            init_config_commands=[],
            init_exec_commands=[]
        )

    def setUp(self):
        self.device.api.configure_management_master_key = Mock(return_value=True)
        self.device.api.unshut_interface = Mock()

    def test_configure_management(self):
        result = configure_management(self.device)
        expected_output = None
        self.assertEqual(result, expected_output)

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_with_switchport_access(self, mock_log):
        """Test configure_management with switchport=access and vlan"""
        # Mock the API methods
        self.device.api.configure_management_vrf = Mock()
        self.device.api.configure_management_ip = Mock()
        self.device.api.configure_interface_switchport_access_vlan = Mock()
        self.device.api.configure_management_gateway = Mock()
        self.device.api.configure_management_routes = Mock()
        self.device.api.configure_management_protocols = Mock()

        # Call configure_management with switchport and vlan
        configure_management(
            self.device,
            interface='GigabitEthernet0/0',
            switchport='access',
            vlan=10,
            address={'ipv4': '192.168.1.10/24'}
        )

        # Verify configure_management_ip was called with Vlan interface
        self.device.api.configure_management_ip.assert_called_once_with(
            interface='Vlan10',
            address={'ipv4': '192.168.1.10/24'},
            vrf=None,
            dhcp_timeout=30
        )

        # Verify switchport access vlan was configured
        self.device.api.configure_interface_switchport_access_vlan.assert_called_once_with(
            interface='GigabitEthernet0/0',
            vlan=10,
            mode='access'
        )
        self.device.api.unshut_interface.assert_called_once_with(
            interface='GigabitEthernet0/0'
        )

    def test_explicit_svi_and_physical_port(self):
        device = Mock()
        device.management = {
            'interface': 'Vlan11',
            'physical_interface': 'GigabitEthernet1/11',
            'switchport': 'access',
            'vlan': 11,
            'media_type': 'sfp',
        }

        configure_management(device, protocols=['ssh'])

        self.assertEqual(device.api.configure_management_ip.call_args.kwargs['interface'], 'Vlan11')
        device.api.configure_interface_switchport_access_vlan.assert_called_once_with(
            interface='GigabitEthernet1/11', vlan=11, mode='access',
        )
        device.api.unshut_interface.assert_called_once_with(interface='GigabitEthernet1/11')
        device.api.configure_dual_port_interface_media_type.assert_called_once_with(
            interface='GigabitEthernet1/11', media_type='sfp',
        )
        device.api.configure_management_protocols.assert_called_once_with(
            protocols=['ssh'], source_interface='Vlan11',
        )

    def test_invalid_svi_and_missing_port_fail_before_configuration(self):
        device = Mock()
        device.management = {}
        for interface, error in (('Vlan12', 'does not match VLAN 11'),
                                 ('Vlan11', 'physical management port')):
            with self.subTest(interface=interface), self.assertRaisesRegex(ValueError, error):
                configure_management(device, interface=interface, switchport='access', vlan=11)
        device.api.configure_management_master_key.assert_not_called()

    def test_conflicting_switchports_fail_before_configuration(self):
        device = Mock()
        device.management = {
            'interface': 'GigabitEthernet1/11',
            'physical_interface': 'GigabitEthernet1/12',
            'vlan': 11,
        }

        for mode in ('access', 'trunk'):
            with self.subTest(mode=mode):
                with self.assertRaisesRegex(ValueError, 'must name the same switchport'):
                    configure_management(device, switchport=mode)

        device.api.configure_management_master_key.assert_not_called()

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_with_switchport_trunk(self, mock_log):
        """Test configure_management with switchport=trunk and vlan"""
        # Mock the API methods
        self.device.api.configure_management_vrf = Mock()
        self.device.api.configure_management_ip = Mock()
        self.device.api.configure_interface_switchport_trunk = Mock()
        self.device.api.configure_management_gateway = Mock()
        self.device.api.configure_management_routes = Mock()
        self.device.api.configure_management_protocols = Mock()

        # Call configure_management with switchport and vlan
        configure_management(
            self.device,
            interface='GigabitEthernet1/0',
            switchport='trunk',
            vlan=20,
            address={'ipv4': '10.0.0.1/24'}
        )

        # Verify configure_management_ip was called with Vlan interface
        self.device.api.configure_management_ip.assert_called_once_with(
            interface='Vlan20',
            address={'ipv4': '10.0.0.1/24'},
            vrf=None,
            dhcp_timeout=30
        )

        # Verify switchport trunk was configured
        self.device.api.configure_interface_switchport_trunk.assert_called_once_with(
            interfaces=['GigabitEthernet1/0'],
            vlan_id=20,
            oper='add'
        )
        self.device.api.unshut_interface.assert_called_once_with(
            interface='GigabitEthernet1/0'
        )

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_with_switchport_no(self, mock_log):
        """Test configure_management with switchport=no"""
        # Mock the API methods
        self.device.api.configure_management_vrf = Mock()
        self.device.api.configure_management_ip = Mock()
        self.device.api.configure_management_gateway = Mock()
        self.device.api.configure_management_routes = Mock()
        self.device.api.configure_management_protocols = Mock()

        # Call configure_management with switchport=no
        configure_management(
            self.device,
            interface='GigabitEthernet2/0',
            switchport='no',
            address={'ipv4': '172.16.0.1/24'}
        )

        # Verify configure_management_ip was called with no_switchport=True
        self.device.api.configure_management_ip.assert_called_once_with(
            interface='GigabitEthernet2/0',
            address={'ipv4': '172.16.0.1/24'},
            vrf=None,
            dhcp_timeout=30,
            no_switchport=True
        )
        self.device.api.unshut_interface.assert_not_called()

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_switchport_access_without_vlan_raises_exception(self, mock_log):
        """Test that switchport=access without vlan raises an exception"""
        # Mock the API methods
        self.device.api.configure_management_vrf = Mock()

        # Verify exception is raised when vlan is not provided with switchport
        with self.assertRaises(Exception) as context:
            configure_management(
                self.device,
                interface='GigabitEthernet0/0',
                switchport='access',
                address={'ipv4': '192.168.1.10/24'}
            )

        self.assertIn('VLAN ID must be specified', str(context.exception))

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_switchport_trunk_without_vlan_raises_exception(self, mock_log):
        """Test that switchport=trunk without vlan raises an exception"""
        # Mock the API methods
        self.device.api.configure_management_vrf = Mock()

        # Verify exception is raised when vlan is not provided with switchport
        with self.assertRaises(Exception) as context:
            configure_management(
                self.device,
                interface='GigabitEthernet1/0',
                switchport='trunk',
                address={'ipv4': '10.0.0.1/24'}
            )

        self.assertIn('VLAN ID must be specified', str(context.exception))

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_invalid_switchport_mode_raises_exception(self, mock_log):
        """Test that invalid switchport mode raises an exception"""
        # Mock all API methods to avoid actual device calls
        self.device.api.configure_management_vrf = Mock()
        self.device.api.configure_management_ip = Mock()
        self.device.api.configure_management_gateway = Mock()
        self.device.api.configure_management_routes = Mock()
        self.device.api.configure_management_protocols = Mock()

        # Verify exception is raised for invalid switchport mode
        with self.assertRaises(Exception) as context:
            configure_management(
                self.device,
                interface='GigabitEthernet0/0',
                switchport='invalid',
                vlan=10,
                address={'ipv4': '192.168.1.10/24'}
            )

        self.assertIn('Invalid switchport mode', str(context.exception))

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_with_switchport_from_testbed(self, mock_log):
        """Test configure_management reads switchport and vlan from testbed"""
        # Create a testbed YAML string with management section including switchport and vlan
        testbed_with_management = f"""
        devices:
          device-with-management:
            connections:
              defaults:
                class: unicon.Unicon
              a:
                command: mock_device_cli --os iosxe --mock_data_dir {os.path.dirname(__file__)}/mock_data --state connect
                protocol: unknown
            os: iosxe
            platform: iosxe
            type: iosxe
            management:
              interface: GigabitEthernet0/0
              switchport: trunk
              vlan: 100
              address:
                ipv4: 192.168.100.10/24
        """
        testbed = loader.load(testbed_with_management)
        device = testbed.devices['device-with-management']
        device.connect(
            learn_hostname=True,
            init_config_commands=[],
            init_exec_commands=[]
        )

        # Verify switchport and vlan are properly set in management
        self.assertEqual(device.management['switchport'], 'trunk')
        self.assertEqual(device.management['vlan'], 100)

        # Mock the API methods
        device.api.configure_management_master_key = Mock(return_value=True)
        device.api.configure_management_vrf = Mock()
        device.api.configure_management_ip = Mock()
        device.api.configure_interface_switchport_trunk = Mock()
        device.api.unshut_interface = Mock()
        device.api.configure_management_gateway = Mock()
        device.api.configure_management_routes = Mock()
        device.api.configure_management_protocols = Mock()

        # Call configure_management without explicit parameters
        # Should pick up switchport and vlan from testbed
        configure_management(device)

        # Verify configure_management_ip was called with Vlan interface from testbed
        # Note: address gets converted to IPv4Interface by the schema
        device.api.configure_management_ip.assert_called_once_with(
            interface='Vlan100',
            address={'ipv4': IPv4Interface('192.168.100.10/24')},
            vrf=None,
            dhcp_timeout=30
        )

        # Verify switchport trunk was configured with values from testbed
        device.api.configure_interface_switchport_trunk.assert_called_once_with(
            interfaces=['GigabitEthernet0/0'],
            vlan_id=100,
            oper='add'
        )
        device.api.unshut_interface.assert_called_once_with(
            interface='GigabitEthernet0/0'
        )

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_with_media_type(self, mock_log):
        """Test configure_management with media_type passed as kwarg"""
        # Mock the API methods
        self.device.api.configure_management_vrf = Mock()
        self.device.api.configure_management_ip = Mock()
        self.device.api.configure_dual_port_interface_media_type = Mock()
        self.device.api.configure_management_gateway = Mock()
        self.device.api.configure_management_routes = Mock()
        self.device.api.configure_management_protocols = Mock()

        # Call configure_management with media_type
        configure_management(
            self.device,
            interface='GigabitEthernet0/0/0',
            address={'ipv4': '192.168.1.10/24'},
            media_type='sfp'
        )

        # Verify configure_dual_port_interface_media_type was called on the physical port
        self.device.api.configure_dual_port_interface_media_type.assert_called_once_with(
            interface='GigabitEthernet0/0/0',
            media_type='sfp',
        )

    @patch('genie.libs.sdk.apis.iosxe.management.configure.log')
    def test_configure_management_with_media_type_from_testbed(self, mock_log):
        """Test configure_management reads media_type from testbed management"""
        testbed_with_media_type = f"""
        devices:
          device-with-media-type:
            connections:
              defaults:
                class: unicon.Unicon
              a:
                command: mock_device_cli --os iosxe --mock_data_dir {os.path.dirname(__file__)}/mock_data --state connect
                protocol: unknown
            os: iosxe
            platform: iosxe
            type: iosxe
            management:
              interface: GigabitEthernet0/0/0
              media_type: sfp
              address:
                ipv4: 172.18.238.170/16
        """
        testbed = loader.load(testbed_with_media_type)
        device = testbed.devices['device-with-media-type']
        device.connect(
            learn_hostname=True,
            init_config_commands=[],
            init_exec_commands=[]
        )

        self.assertEqual(device.management['media_type'], 'sfp')

        device.api.configure_management_master_key = Mock(return_value=True)
        device.api.configure_management_vrf = Mock()
        device.api.configure_management_ip = Mock()
        device.api.configure_dual_port_interface_media_type = Mock()
        device.api.configure_management_gateway = Mock()
        device.api.configure_management_routes = Mock()
        device.api.configure_management_protocols = Mock()

        configure_management(device)

        device.api.configure_dual_port_interface_media_type.assert_called_once_with(
            interface='GigabitEthernet0/0/0',
            media_type='sfp',
        )

