from unittest import TestCase
from unittest.mock import Mock, patch

from genie.libs.sdk.apis.iosxe.apphosting.execute import (
    execute_install_application_bootflash,
)


class TestExecuteInstallApplicationBootflash(TestCase):

    def test_execute_install_application_bootflash(self):
        device = Mock()
        with patch(
            'genie.libs.sdk.apis.iosxe.apphosting.execute.time.sleep'
        ) as sleep:
            result = execute_install_application_bootflash(
                device,
                '1keyes',
                'thousandeyes-enterprise-agent-4.3.0.cisco.tar',
                60,
                10,
            )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'app-hosting install appid 1keyes package bootflash:'
            'thousandeyes-enterprise-agent-4.3.0.cisco.tar',
            timeout=60,
        )
        sleep.assert_called_once_with(10)
