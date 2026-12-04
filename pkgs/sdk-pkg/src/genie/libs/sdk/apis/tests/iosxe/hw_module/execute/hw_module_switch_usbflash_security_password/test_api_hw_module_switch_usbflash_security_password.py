from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.hw_module.execute import (
    hw_module_switch_usbflash_security_password,
)


class TestHwModuleSwitchUsbflashSecurityPassword(TestCase):

    def test_hw_module_switch_usbflash_security_password(self):
        device = Mock()
        expected_output = 'Error: USB Not Present in this Switch 1'
        device.execute.return_value = expected_output
        result = hw_module_switch_usbflash_security_password(
            device, 1, 'enable', 'password'
        )

        self.assertEqual(result, expected_output)
        device.execute.assert_called_once_with(
            'hw-module switch 1 usbflash1 security enable password password'
        )
