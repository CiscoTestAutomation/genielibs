from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.switch.execute import execute_switch_renumber


class TestExecuteSwitchRenumber(TestCase):

    def test_execute_switch_renumber(self):
        device = Mock()
        result = execute_switch_renumber(device, '1', '2')

        self.assertIsNone(result)
        device.execute.assert_called_once()
        args, kwargs = device.execute.call_args
        self.assertEqual(args, ('switch 1 renumber 2',))
        self.assertEqual(
            kwargs['error_pattern'],
            ['% No such resource', '% Invalid input detected .*'],
        )
        self.assertIsNotNone(kwargs['reply'])
