from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.apphosting.execute import (
    execute_app_hosting_appid,
)


class TestExecuteAppHostingAppid(TestCase):

    def test_execute_app_hosting_appid(self):
        device = Mock()
        result = execute_app_hosting_appid(device, 12, 'activate', None)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'app-hosting activate appid 12'
        )

    def test_execute_app_hosting_appid_1(self):
        device = Mock()
        result = execute_app_hosting_appid(
            device, 9, 'install', 'flash:test.txt'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'app-hosting install appid 9 package flash:test.txt'
        )
