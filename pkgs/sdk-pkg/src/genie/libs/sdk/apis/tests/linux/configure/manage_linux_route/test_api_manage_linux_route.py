import unittest
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure

from genie.libs.sdk.apis.linux.configure import manage_linux_route


class TestManageLinuxRoute(unittest.TestCase):

    def test_add_route(self):
        device = Mock()
        device.execute.return_value = ''
        manage_linux_route(
            device, 'add', '20.21.3.0', '255.255.255.0',
            '20.21.28.245', 'ens224')
        device.execute.assert_called_once_with(
            'route add -net 20.21.3.0 netmask 255.255.255.0 '
            'gw 20.21.28.245 dev ens224')

    def test_delete_route(self):
        device = Mock()
        device.execute.return_value = ''
        manage_linux_route(
            device, 'delete', '20.21.3.0', '255.255.255.0',
            '20.21.28.245', 'ens224')
        self.assertIn('route del -net', device.execute.call_args.args[0])

    def test_existing_matching_route_is_idempotent(self):
        device = Mock()
        device.execute.side_effect = [
            'SIOCADDRT: File exists',
            '20.21.3.0/24 via 20.21.28.245 dev ens224',
        ]
        result = manage_linux_route(
            device, 'add', '20.21.3.0', '255.255.255.0',
            '20.21.28.245', 'ens224')
        self.assertEqual(result, '20.21.3.0/24 via 20.21.28.245 dev ens224')
        self.assertEqual(device.execute.call_count, 2)

    def test_conflicting_existing_route_is_rejected(self):
        device = Mock()
        device.execute.side_effect = [
            'SIOCADDRT: File exists',
            '20.21.3.0/24 via 20.21.28.1 dev ens224',
        ]
        with self.assertRaises(SubCommandFailure):
            manage_linux_route(
                device, 'add', '20.21.3.0', '255.255.255.0',
                '20.21.28.245', 'ens224')

    def test_invalid_operation_does_not_execute(self):
        device = Mock()
        with self.assertRaises(ValueError):
            manage_linux_route(
                device, 'replace', '20.21.3.0', '255.255.255.0',
                '20.21.28.245', 'ens224')
        device.execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
