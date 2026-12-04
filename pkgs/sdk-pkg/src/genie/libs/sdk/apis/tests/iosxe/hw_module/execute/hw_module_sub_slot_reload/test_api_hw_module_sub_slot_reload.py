from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.hw_module.execute import (
    hw_module_sub_slot_reload,
)


class TestHwModuleSubSlotReload(TestCase):

    def test_hw_module_sub_slot_reload(self):
        device = Mock()
        device.execute.return_value = ''
        result = hw_module_sub_slot_reload(device, '0/3')

        self.assertEqual(result, '')
        device.execute.assert_called_once_with(
            'hw-module subslot 0/3 reload force\n'
        )
