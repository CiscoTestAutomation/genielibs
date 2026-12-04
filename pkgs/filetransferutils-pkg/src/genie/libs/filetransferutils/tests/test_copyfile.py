import contextlib
import unittest
from unittest.mock import Mock, patch

from unicon.core.errors import SubCommandFailure, TimeoutError as UniconTimeoutError

from genie.libs.filetransferutils.exceptions import TimeLimitExceededOnFileTransfer
from genie.libs.filetransferutils.plugins.fileutils import FileUtils
from genie.libs.filetransferutils.plugins.apic.fileutils import FileUtils as ApicFileUtils
from genie.libs.filetransferutils.plugins.linux.fileutils import FileUtils as LinuxFileUtils


class TestCopyFile(unittest.TestCase):

    def setUp(self):
        self.fu = FileUtils(_parent=True)
        self.fu.file_transfer_config = Mock(return_value=contextlib.nullcontext())
        self.fu.send_cli_to_device = Mock()
        self.device = Mock()
        self.device.name = 'router'

    def copyfile(self, protocol, **kwargs):
        source = '{}://user:do-not-log@192.0.2.1/image.bin?token=keep-out'.format(protocol)
        return self.fu.copyfile(
            source=source, destination='bootflash:image.bin', timeout_seconds=3600,
            cmd='copy {} bootflash:image.bin'.format(source), used_server=None,
            device=self.device, **kwargs)

    def test_copyfile_timeout(self):
        self.fu.send_cli_to_device.side_effect = FileUtils.send_cli_to_device.__get__(self.fu)
        for protocol in ('scp', 'sftp', 'ftp', 'tftp', 'http', 'https'):
            for wrapped, return_result in ((False, False), (False, True), (True, False), (True, True)):
                with self.subTest(protocol=protocol, wrapped=wrapped, return_result=return_result):
                    self.fu.send_cli_to_device.reset_mock()
                    self.device.execute.reset_mock()
                    error = UniconTimeoutError('timeout occurred')
                    if wrapped:
                        error = SubCommandFailure('Command execution failed', error)
                    self.device.execute.side_effect = error
                    with patch('genie.libs.filetransferutils.plugins.fileutils.time.monotonic',
                               side_effect=(0, 3600.1)):
                        with self.assertLogs('genie.libs.filetransferutils.plugins.fileutils', level='DEBUG') as logs:
                            with self.assertRaises(TimeLimitExceededOnFileTransfer) as caught:
                                self.copyfile(protocol, prompt_recovery=True, return_result=return_result)

                    message = str(caught.exception)
                    self.assertIn('copy {}://****:****@192.0.2.1/image.bin'.format(protocol), message)
                    self.assertIn("device 'router'", message)
                    self.assertIn('configured timeout: 3600 seconds', message)
                    self.assertIn('timed out after 3600.1 seconds', message)
                    self.assertIn(message, '\n'.join(logs.output))
                    self.assertNotIn('do-not-log', '\n'.join(logs.output))
                    self.assertNotIn('keep-out', '\n'.join(logs.output))
                    self.fu.send_cli_to_device.assert_called_once()
                    self.assertTrue(self.device.execute.call_args.kwargs['prompt_recovery'])
                    self.assertIsNone(self.device.execute.call_args.kwargs['reply'].timeout_statement)

    def test_copyfile_failure(self):
        error = SubCommandFailure('Permission denied password=do-not-log')
        self.fu.send_cli_to_device.side_effect = error
        with self.assertLogs('genie.libs.filetransferutils.plugins.fileutils', level='DEBUG') as logs:
            with self.assertRaises(SubCommandFailure) as caught:
                self.copyfile('tftp')
        self.assertIs(caught.exception, error)
        self.assertIn('SubCommandFailure', '\n'.join(logs.output))
        self.assertIn('configured timeout: 3600 seconds', '\n'.join(logs.output))
        self.assertNotIn('do-not-log', '\n'.join(logs.output))

    def test_scp_credentials(self):
        for password in ('do-not-log@:/?#% with spaces', 'do-not-log\r\nsecret-tail', 'do-not-log://secret-tail'):
            remote = 'scp://alice:{}@192.0.2.1//image.bin'.format(password)
            for plugin in (LinuxFileUtils, ApicFileUtils):
                for upload in (False, True):
                    with self.subTest(plugin=plugin.__module__, upload=upload, password=password):
                        fu = plugin(_parent=True)
                        fu.get_server = Mock(return_value=None)
                        fu.get_auth = Mock(return_value=('alice', password))
                        fu.file_transfer_config = Mock(return_value=contextlib.nullcontext())
                        fu.send_cli_to_device = Mock(side_effect=UniconTimeoutError('timeout occurred'))
                        source, destination = (('/tmp/image.bin', remote) if upload else
                                               (remote, '/tmp/image.bin'))
                        with self.assertLogs('genie.libs.filetransferutils.plugins.fileutils', level='DEBUG') as logs:
                            with self.assertRaises(TimeLimitExceededOnFileTransfer) as caught:
                                fu.copyfile(source, destination, timeout_seconds=30, device=self.device)
                        self.assertIn('scp ', '\n'.join(logs.output))
                        self.assertIn('192.0.2.1', '\n'.join(logs.output))
                        self.assertNotIn('alice', '\n'.join(logs.output))
                        self.assertNotIn('do-not-log', '\n'.join(logs.output))
                        self.assertNotIn('secret-tail', '\n'.join(logs.output))
                        self.assertNotIn('\r', str(caught.exception))
                        self.assertNotIn('\n', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
