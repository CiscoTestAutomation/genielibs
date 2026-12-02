from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.udld.execute import execute_udld_tx_drop


class TestExecuteUdldTxDrop(TestCase):

    def test_execute_udld_tx_drop(self):
        device = Mock()
        result = execute_udld_tx_drop(device, 'GigabitEthernet3/0/1')

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'test udld int GigabitEthernet3/0/1 tx-drop'
        )
