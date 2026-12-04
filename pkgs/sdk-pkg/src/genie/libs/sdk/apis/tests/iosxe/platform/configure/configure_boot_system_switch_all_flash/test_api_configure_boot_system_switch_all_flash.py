from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    configure_boot_system_switch_all_flash,
)


class TestConfigureBootSystemSwitchAllFlash(TestCase):

    def test_configure_boot_system_switch_all_flash(self):
        device = Mock()
        device.execute.return_value = 'Switch/Stack Mac Address'
        result = configure_boot_system_switch_all_flash(device, 'ctest.bin')

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'show switch', error_pattern=[]
        )
        device.configure.assert_called_once_with(
            'boot system switch all flash:ctest.bin'
        )
