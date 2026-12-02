from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from genie.conf.base import Device
from genie.libs.sdk.apis import SDK_API_ABSTRACT_ORDER
from genie.libs.sdk.apis.iosxe.management import configure as iosxe_configure
from genie.libs.sdk.apis.iosxe.management.configure import (
    ManagementPortError,
    ManagementPortState,
)


class TestManagementPortApi(unittest.TestCase):

    def setUp(self):
        self.device = SimpleNamespace(
            name='uut',
            os='iosxe',
            type='qemu',
            connections={'netconf': {'port': 830}},
            configure=Mock(),
        )

    def test_shared_api_tokens_prefer_device_type(self):
        self.assertEqual(SDK_API_ABSTRACT_ORDER[:3], [
            'origin', 'os', 'type',
        ])

    def test_physical_iosxe_device_api_uses_shared_implementation(self):
        import genie.libs.sdk.apis  # noqa: F401

        device = Device('physical-uut', os='iosxe', type='router')
        state = Mock(spec=ManagementPortState)

        with patch.object(
                iosxe_configure, 'configure_management_port',
                return_value=state) as configure_api:
            self.assertIs(
                device.api.configure_management_port('netconf', 8830), state
            )
        configure_api.assert_called_once_with('netconf', 8830)

        with patch.object(
                iosxe_configure, 'restore_management_port',
                return_value=True) as restore_api:
            self.assertTrue(device.api.restore_management_port(state))
        restore_api.assert_called_once_with(state)

    @patch.object(iosxe_configure, '_get_netconf_management_port_state')
    def test_configure_returns_listener_and_effective_ports(self, get_state):
        get_state.side_effect = [
            {'status': 'enabled', 'ssh_port': 830},
            {'status': 'enabled', 'ssh_port': 8830},
        ]

        state = iosxe_configure.configure_management_port(
            self.device, 'netconf', 8830
        )

        self.assertIsInstance(state, ManagementPortState)
        self.assertEqual(state.service_port, 8830)
        self.assertEqual(state.effective_port, 8830)
        self.assertEqual(state.original_service_state['ssh_port'], 830)
        self.device.configure.assert_called_once_with(
            'netconf-yang ssh port 8830'
        )

    @patch.object(iosxe_configure, '_get_netconf_management_port_state')
    def test_parser_failure_still_configures_original_port_during_rollback(
            self, get_state):
        get_state.side_effect = [
            {'status': 'enabled', 'ssh_port': 830},
            RuntimeError('post-change parser failed'),
            RuntimeError('rollback parser failed'),
        ]

        with self.assertRaises(ManagementPortError) as raised:
            iosxe_configure._configure_iosxe_netconf_management_port(
                self.device, 'netconf', 8830,
                self.device.connections['netconf'],
            )

        self.assertEqual(
            self.device.configure.call_args_list,
            [call('netconf-yang ssh port 8830'),
             call('netconf-yang ssh port 830')],
        )
        self.assertEqual(len(raised.exception.rollback_errors), 1)
        self.assertIn('rollback parser failed',
                      str(raised.exception.rollback_errors[0]))

    def test_unsupported_service_raises_management_port_error(self):
        with self.assertRaisesRegex(
                ManagementPortError, 'service .restconf. is unsupported'):
            iosxe_configure.configure_management_port(
                self.device, 'restconf', 8443
            )

    def test_invalid_port_is_rejected_before_device_operations(self):
        with self.assertRaises(ValueError):
            iosxe_configure.configure_management_port(
                self.device, 'netconf', 65536
            )
        self.device.configure.assert_not_called()

    @patch.object(iosxe_configure, '_get_netconf_management_port_state')
    def test_restore_is_idempotent(self, get_state):
        state = ManagementPortState(
            service='netconf',
            requested_port=8830,
            service_port=8830,
            effective_port=8830,
            abstraction={'os': 'iosxe', 'type': 'qemu'},
            original_service_state={'ssh_port': 830},
        )
        get_state.side_effect = [
            {'status': 'enabled', 'ssh_port': 8830},
            {'status': 'enabled', 'ssh_port': 830},
        ]

        self.assertTrue(
            iosxe_configure.restore_management_port(self.device, state)
        )
        self.assertFalse(
            iosxe_configure.restore_management_port(self.device, state)
        )
        self.device.configure.assert_called_once_with(
            'netconf-yang ssh port 830'
        )

    def test_restore_rejects_invalid_state(self):
        with self.assertRaises(TypeError):
            iosxe_configure.restore_management_port(self.device, {})

    def test_context_manager_dispatches_through_device_api(self):
        state = Mock(spec=ManagementPortState)
        self.device.api = SimpleNamespace(
            configure_management_port=Mock(return_value=state),
            restore_management_port=Mock(),
        )

        with iosxe_configure.management_port(
                self.device, 'netconf', 8830) as result:
            self.assertIs(result, state)

        self.device.api.configure_management_port.assert_called_once_with(
            'netconf', 8830
        )
        self.device.api.restore_management_port.assert_called_once_with(state)

    def test_context_manager_preserves_body_exception_when_restore_fails(self):
        state = Mock(spec=ManagementPortState)
        self.device.api = SimpleNamespace(
            configure_management_port=Mock(return_value=state),
            restore_management_port=Mock(
                side_effect=RuntimeError('restore failed')
            ),
        )
        body_error = RuntimeError('body failed')

        with self.assertLogs(iosxe_configure.log, level='ERROR') as captured:
            with self.assertRaises(RuntimeError) as raised:
                with iosxe_configure.management_port(
                        self.device, 'netconf', 8830):
                    raise body_error

        self.assertIs(raised.exception, body_error)
        self.assertIn('Failed to restore management port', captured.output[0])
        self.assertEqual(
            str(captured.records[0].exc_info[1]), 'restore failed'
        )
        self.device.api.restore_management_port.assert_called_once_with(state)


if __name__ == '__main__':
    unittest.main()
