from unittest import TestCase
from unittest.mock import Mock, call, patch

from genie.metaparser.util.exceptions import SchemaMissingKeyError
from genie.libs.sdk.apis.iosxe.apphosting.execute import (
    execute_change_installed_application_state,
)


class TestExecuteChangeInstalledApplicationState(TestCase):

    def test_change_execute_cases(self):
        device = Mock()

        def app_state(state):
            return {'app_id': {'1keyes': {'state': state}}}

        device.parse.side_effect = [
            SchemaMissingKeyError([], ['app_id']),
            app_state('STOPPED'),
            app_state('DEPLOYED'),
            app_state('DEPLOYED'),
            app_state('ACTIVATED'),
            app_state('RUNNING'),
            app_state('RUNNING'),
            app_state('RUNNING'),
            app_state('STOPPED'),
            app_state('DEPLOYED'),
        ]

        with patch(
            'genie.libs.sdk.apis.iosxe.apphosting.execute.time.sleep'
        ) as sleep:
            result = execute_change_installed_application_state(
                device, '1keyes', 'RUNNING'
            )
            self.assertFalse(result)

            result = execute_change_installed_application_state(
                device, '1keyes', 'DEPLOYED', 4
            )
            self.assertTrue(result)

            result = execute_change_installed_application_state(
                device, '1keyes', 'running'
            )
            self.assertTrue(result)

            result = execute_change_installed_application_state(
                device, '1keyes', 'UNINSTALLED', 5
            )
            self.assertTrue(result)

        device.execute.assert_has_calls(
            [
                call('app-hosting deactivate appid 1keyes'),
                call('app-hosting activate appid 1keyes'),
                call('app-hosting start appid 1keyes'),
                call('app-hosting stop appid 1keyes'),
                call('app-hosting deactivate appid 1keyes'),
                call('app-hosting uninstall appid 1keyes'),
            ]
        )
        self.assertEqual(device.execute.call_count, 6)
        self.assertEqual(device.parse.call_count, 10)
        self.assertEqual(
            sleep.call_args_list,
            [call(4), call(5), call(5), call(5)],
        )
