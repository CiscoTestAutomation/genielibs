import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.linux.sipp.execute import run_sipp_client


class TestRunSippClient(unittest.TestCase):

    def test_runs_foreground_client(self):
        device = Mock()
        device.execute.return_value = 'sipp_exit:0'
        output = run_sipp_client(
            device, '/opt/sipp', 'uac_msg', '20.21.28.36', '20.21.3.216',
            transport='un', call_count=2, timeout=35)
        self.assertEqual(output, 'sipp_exit:0')
        device.execute.assert_called_once_with(
            'cd /opt/sipp && sipp -sf uac_msg.xml -i 20.21.28.36 -p 5060 '
            '-s 2001 20.21.3.216:5060 -t un -m 2 -timeout 35; '
            'echo "sipp_exit:$?"', timeout=65)


if __name__ == '__main__':
    unittest.main()
