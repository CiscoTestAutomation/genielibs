import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.linux.sipp.execute import start_sipp_server


class TestStartSippServer(unittest.TestCase):

    def test_starts_background_server(self):
        device = Mock()
        device.execute.return_value = ''
        start_sipp_server(
            device, '/opt/sipp', 'uas_msg', '20.21.3.216',
            remote_address='20.21.3.246:5060')
        device.execute.assert_called_once_with(
            'cd /opt/sipp && sipp -bg -sf uas_msg.xml -i 20.21.3.216 '
            '-p 5060 -rsa 20.21.3.246:5060 -timeout 30 -nostdin',
            timeout=15)


if __name__ == '__main__':
    unittest.main()
