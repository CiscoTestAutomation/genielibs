from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from genie.libs.sdk.apis.iosxe.management import configure as configure_module
from genie.libs.sdk.apis.iosxe.management.configure import (
    ManagementPortError,
    configure_management_port,
    restore_management_port,
)


class TestConfigureManagementPort(unittest.TestCase):

    def setUp(self):
        self.device = SimpleNamespace(
            name='uut', os='iosxe', type=None, custom={},
            connections={'netconf': {'port': 830}},
            parse=Mock(), configure=Mock(),
        )

    @staticmethod
    def status(port, status='enabled'):
        return {'status': status, 'ssh_port': str(port)}

    def _tunnel_fixture(self):
        connection = {
            'ip': '192.0.2.10', 'port': 830,
            'sshtunnel': {'host': 'jump-host'},
        }
        self.device.connections = {'netconf': connection}
        lease = SimpleNamespace(
            created=True, bind_address='127.0.0.1', port=20002,
            proxy_host='jump-host', target_address='192.0.2.10',
            target_port=8830, forwarding_id='original-forwarding',
        )
        tunnel_api = SimpleNamespace(
            auto_tunnel_add=Mock(return_value=lease),
            auto_tunnel_release=Mock(return_value=True),
        )
        return connection, lease, tunnel_api

    def test_configure_uses_parser_and_verifies_requested_port(self):
        self.device.parse.side_effect = [self.status(830), self.status(8830)]

        state = configure_management_port(
            self.device, service='netconf', port=8830
        )

        self.device.configure.assert_called_once_with(
            'netconf-yang ssh port 8830'
        )
        self.device.parse.assert_has_calls([
            unittest.mock.call('show netconf-yang status'),
            unittest.mock.call('show netconf-yang status'),
        ])
        self.assertEqual(state.service_port, 8830)
        self.assertEqual(state.effective_port, 8830)
        self.assertEqual(state.original_service_state['ssh_port'], 830)

    def test_rejects_disabled_service_without_configuring(self):
        self.device.parse.return_value = self.status(830, status='disabled')

        with self.assertRaisesRegex(ManagementPortError, 'not enabled'):
            configure_management_port(self.device, 'netconf', 8830)

        self.device.configure.assert_not_called()

    def test_rolls_back_when_parser_does_not_report_requested_port(self):
        self.device.parse.side_effect = [
            self.status(830), self.status(8831), self.status(830),
        ]

        with self.assertRaises(ManagementPortError) as raised:
            configure_management_port(self.device, 'netconf', 8830)

        self.assertIsNotNone(raised.exception.operation_error)
        self.assertEqual(raised.exception.rollback_errors, [])
        self.assertEqual(self.device.configure.call_args_list, [
            unittest.mock.call('netconf-yang ssh port 8830'),
            unittest.mock.call('netconf-yang ssh port 830'),
        ])

    def test_rolls_back_when_post_change_status_parsing_fails(self):
        self.device.parse.side_effect = [
            self.status(830),
            RuntimeError('post-change parser failure'),
            RuntimeError('rollback verification parser failure'),
        ]

        with self.assertRaises(ManagementPortError) as raised:
            configure_management_port(self.device, 'netconf', 8830)

        self.assertEqual(self.device.configure.call_args_list, [
            unittest.mock.call('netconf-yang ssh port 8830'),
            unittest.mock.call('netconf-yang ssh port 830'),
        ])
        self.assertEqual(len(raised.exception.rollback_errors), 1)
        self.assertIn(
            'rollback verification parser failure',
            str(raised.exception.rollback_errors[0]),
        )

    def test_listener_configuration_can_defer_endpoint_preparation(self):
        connection = {
            'ip': '192.0.2.10',
            'port': 830,
            'sshtunnel': {'host': 'jump-host'},
        }
        self.device.connections = {'netconf': connection}
        self.device.parse.side_effect = [self.status(830), self.status(8830)]

        with patch(
            'unicon.sshutils.sshtunnel.auto_tunnel_add'
        ) as add_tunnel:
            result = configure_module._configure_iosxe_netconf_management_port(
                self.device,
                'netconf',
                8830,
                connection,
                prepare_endpoint=False,
            )

        self.assertEqual(result['service_port'], 8830)
        self.assertEqual(connection['port'], 830)
        self.assertEqual(result['endpoint_state']['port'], 830)
        self.assertEqual(result['owned_resources'], [])
        add_tunnel.assert_not_called()

    def test_restore_returns_to_original_port_and_is_idempotent(self):
        self.device.parse.side_effect = [
            self.status(830), self.status(8830), self.status(8830),
            self.status(830),
        ]
        state = configure_management_port(self.device, 'netconf', 8830)

        self.assertTrue(restore_management_port(self.device, state))
        self.assertFalse(restore_management_port(self.device, state))
        self.assertEqual(self.device.configure.call_args_list, [
            unittest.mock.call('netconf-yang ssh port 8830'),
            unittest.mock.call('netconf-yang ssh port 830'),
        ])

    def test_restore_retry_skips_tunnel_already_released(self):
        connection = {
            'ip': '192.0.2.10',
            'port': 830,
            'sshtunnel': {'host': 'jump-host'},
        }
        self.device.connections = {'netconf': connection}
        self.device.parse.side_effect = [
            self.status(830), self.status(8830),
            self.status(8830), self.status(830),
            self.status(830), self.status(830),
        ]
        lease = SimpleNamespace(
            created=True,
            bind_address='127.0.0.1',
            port=20002,
            proxy_host='jump-host',
            target_address='192.0.2.10',
            target_port=8830,
        )
        original_set_value = configure_module._set_connection_value
        fail_once = {'enabled': True}

        def fail_during_first_endpoint_restore(block, key, value):
            if key == 'port' and value == 830 and fail_once['enabled']:
                fail_once['enabled'] = False
                raise RuntimeError('temporary endpoint restore failure')
            original_set_value(block, key, value)

        release_tunnel = Mock(return_value=True)
        tunnel_api = SimpleNamespace(
            auto_tunnel_add=Mock(return_value=lease),
            auto_tunnel_release=release_tunnel,
        )
        with patch(
            'unicon.sshutils.sshtunnel', tunnel_api,
        ), patch.object(
            configure_module,
            '_set_connection_value',
            side_effect=fail_during_first_endpoint_restore,
        ):
            state = configure_management_port(
                self.device, service='netconf', port=8830
            )

            with self.assertRaisesRegex(
                ManagementPortError, 'temporary endpoint restore failure'
            ):
                restore_management_port(self.device, state)

            self.assertFalse(state.restored)
            self.assertIn(
                id(lease), state.endpoint_state['released_leases']
            )
            self.assertTrue(restore_management_port(self.device, state))

        release_tunnel.assert_called_once_with(
            self.device, lease, missing_ok=True
        )
        self.assertEqual(connection['port'], 830)
        self.assertEqual(connection['sshtunnel'], {'host': 'jump-host'})
        self.assertTrue(state.restored)

    def test_retry_skips_completed_endpoint_and_preserves_replacement(self):
        connection, lease, tunnel_api = self._tunnel_fixture()
        self.device.parse.side_effect = [
            self.status(830), self.status(8830), self.status(8830),
            RuntimeError('temporary listener verification failure'),
            self.status(830), self.status(830),
        ]
        replacement = {
            'host': 'jump-host', 'connected': True,
            'forwarding_id': 'replacement-forwarding', 'target_port': 830,
        }

        with patch('unicon.sshutils.sshtunnel', tunnel_api):
            state = configure_management_port(self.device, 'netconf', 8830)
            with self.assertRaisesRegex(
                    ManagementPortError, 'listener verification failure'):
                restore_management_port(self.device, state)

            self.assertTrue(state.endpoint_state['restored'])
            self.assertFalse(state.restored)
            connection['sshtunnel'] = replacement
            self.assertTrue(restore_management_port(self.device, state))

        self.assertIs(connection['sshtunnel'], replacement)
        self.assertEqual(connection['port'], 830)
        tunnel_api.auto_tunnel_release.assert_called_once_with(
            self.device, lease, missing_ok=True
        )

    def test_incomplete_restore_preserves_replacement_on_retry(self):
        connection, lease, tunnel_api = self._tunnel_fixture()
        self.device.parse.side_effect = [
            self.status(830), self.status(8830), self.status(8830),
            self.status(830), self.status(830), self.status(830),
        ]
        original_set_value = configure_module._set_connection_value
        fail_once = {'enabled': True}

        def fail_first_port_restore(block, key, value):
            if key == 'port' and value == 830 and fail_once['enabled']:
                fail_once['enabled'] = False
                raise RuntimeError('temporary endpoint failure')
            original_set_value(block, key, value)

        replacement = {
            'host': 'jump-host', 'connected': True,
            'forwarding_id': 'replacement-forwarding', 'target_port': 8830,
        }
        with patch('unicon.sshutils.sshtunnel', tunnel_api), patch.object(
                configure_module, '_set_connection_value',
                side_effect=fail_first_port_restore):
            state = configure_management_port(self.device, 'netconf', 8830)
            with self.assertRaisesRegex(
                    ManagementPortError, 'temporary endpoint failure'):
                restore_management_port(self.device, state)

            connection['sshtunnel'] = replacement
            with self.assertRaisesRegex(
                    ManagementPortError, 'ownership changed'):
                restore_management_port(self.device, state)

        self.assertIs(connection['sshtunnel'], replacement)
        self.assertEqual(connection['port'], 8830)
        self.assertFalse(state.endpoint_state['restored'])
        self.assertFalse(state.restored)
        tunnel_api.auto_tunnel_release.assert_called_once_with(
            self.device, lease, missing_ok=True
        )

    def test_release_conflict_preserves_current_endpoint(self):
        connection, _, tunnel_api = self._tunnel_fixture()
        self.device.parse.side_effect = [
            self.status(830), self.status(8830), self.status(8830),
            self.status(830),
        ]
        tunnel_api.auto_tunnel_release.return_value = False
        replacement = {
            'host': 'jump-host', 'connected': True,
            'forwarding_id': 'replacement-forwarding',
        }

        with patch('unicon.sshutils.sshtunnel', tunnel_api):
            state = configure_management_port(self.device, 'netconf', 8830)
            connection['sshtunnel'] = replacement
            with self.assertRaisesRegex(
                    ManagementPortError, 'could not confirm release'):
                restore_management_port(self.device, state)

        self.assertIs(connection['sshtunnel'], replacement)
        self.assertEqual(connection['port'], 8830)
        self.assertFalse(state.restored)

    def test_restore_after_recreated_tunnel_owner_disconnects(self):
        connection, lease, tunnel_api = self._tunnel_fixture()
        self.device.parse.side_effect = [
            self.status(830), self.status(8830), self.status(8830),
            self.status(830),
        ]

        with patch('unicon.sshutils.sshtunnel', tunnel_api):
            state = configure_management_port(self.device, 'netconf', 8830)
            # Yang recreated the forwarding after a proxy reconnect, then
            # disconnected and released its own forwarding. Unicon confirms
            # that the API's original lease is already gone.
            connection['sshtunnel'] = {
                'host': 'jump-host', 'connected': False,
                'forwarding_id': 'yang-replacement', 'target_port': 8830,
            }
            self.assertTrue(restore_management_port(self.device, state))
            self.assertFalse(restore_management_port(self.device, state))

        self.assertEqual(connection['port'], 830)
        self.assertEqual(connection['sshtunnel'], {'host': 'jump-host'})
        self.assertTrue(state.restored)
        tunnel_api.auto_tunnel_release.assert_called_once_with(
            self.device, lease, missing_ok=True
        )

    def test_restore_retries_after_recreated_tunnel_owner_disconnects(self):
        connection, lease, tunnel_api = self._tunnel_fixture()
        self.device.parse.side_effect = [
            self.status(830), self.status(8830), self.status(8830),
            self.status(830), self.status(830), self.status(830),
        ]
        replacement = {
            'host': 'jump-host', 'connected': True,
            'forwarding_id': 'yang-replacement', 'target_port': 8830,
        }

        with patch('unicon.sshutils.sshtunnel', tunnel_api):
            state = configure_management_port(self.device, 'netconf', 8830)
            connection['sshtunnel'] = replacement
            with self.assertRaisesRegex(
                    ManagementPortError, 'ownership changed'):
                restore_management_port(self.device, state)

            self.assertIs(connection['sshtunnel'], replacement)
            self.assertEqual(connection['port'], 8830)
            self.assertFalse(state.restored)
            # Only the replacement's owner disconnects it. Retrying restore
            # must use the saved completion of the original API-owned lease.
            replacement['connected'] = False
            self.assertTrue(restore_management_port(self.device, state))
            self.assertFalse(restore_management_port(self.device, state))

        self.assertEqual(connection['sshtunnel'], {'host': 'jump-host'})
        self.assertEqual(connection['port'], 830)
        self.assertTrue(state.restored)
        tunnel_api.auto_tunnel_release.assert_called_once_with(
            self.device, lease, missing_ok=True
        )

    def test_tunnel_setup_failure_rolls_back_endpoint_and_listener(self):
        class Connections(dict):
            __getattr__ = dict.__getitem__

        connection = {
            'ip': '192.0.2.10',
            'port': 830,
            'sshtunnel': {'host': 'jump-host'},
        }
        self.device.connections = Connections(netconf=connection)
        self.device.parse.side_effect = [
            self.status(830), self.status(8830), self.status(830),
        ]

        with patch(
            'unicon.sshutils.sshtunnel.auto_tunnel_add',
            side_effect=RuntimeError('proxy unavailable'),
        ):
            with self.assertRaisesRegex(
                ManagementPortError, 'Could not prepare NETCONF SSH tunnel'
            ):
                configure_management_port(
                    self.device, service='netconf', port=8830
                )

        self.assertEqual(connection['port'], 830)
        self.assertEqual(self.device.configure.call_args_list, [
            unittest.mock.call('netconf-yang ssh port 8830'),
            unittest.mock.call('netconf-yang ssh port 830'),
        ])

if __name__ == '__main__':
    unittest.main()
