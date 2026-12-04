from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.hw_module.execute import (
    hw_module_filesystem_security_lock,
)


class TestHwModuleFilesystemSecurityLock(TestCase):

    def test_hw_module_filesystem_security_lock(self):
        device = Mock()
        device.execute.return_value = 'SUCCESS'
        result = hw_module_filesystem_security_lock(
            device, 'bootflash', 'disable'
        )

        self.assertEqual(result, 'SUCCESS')
        device.execute.assert_called_once_with(
            'hw-module bootflash security-lock disable'
        )

    def test_hw_module_filesystem_security_lock_1(self):
        device = Mock()
        device.execute.return_value = 'SUCCESS'
        result = hw_module_filesystem_security_lock(
            device, 'bootflash', 'enable'
        )

        self.assertEqual(result, 'SUCCESS')
        device.execute.assert_called_once_with(
            'hw-module bootflash security-lock enable'
        )
