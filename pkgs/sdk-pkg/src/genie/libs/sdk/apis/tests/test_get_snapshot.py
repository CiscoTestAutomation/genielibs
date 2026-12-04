"""Unit tests for the IOSXR get_snapshot support API."""

import importlib
import tempfile
import unittest
from unittest.mock import MagicMock, patch


class TestGetSnapshot(unittest.TestCase):

    def setUp(self):
        self.module = importlib.import_module(
            'genie.libs.sdk.apis.iosxr.support.tech_support')
        self.device = MagicMock()
        self.device.name = self.device.hostname = 'Router'
        self.device.execute.return_value = (
            'Output: /harddisk:/snapshot.tar.gz')
        self.device.api.copy_from_device.return_value = True

    def test_remote_server_without_remote_path_returns_false(self):
        """A remote_server without a remote_path must not collect anything."""
        result = self.module.get_snapshot(
            self.device, remote_server='scp-1')

        self.assertIs(result, False)
        # The snapshot command is never executed on the device because the
        # upload destination is invalid.
        self.device.execute.assert_not_called()
        self.device.api.copy_from_device.assert_not_called()

    def test_named_server_copy_via_fileutils(self):
        """With a valid server/path the snapshot is collected and uploaded."""
        with patch.object(self.module.FileUtils, 'from_device') as from_device:
            result = self.module.get_snapshot(
                self.device, remote_server='scp-1', remote_path='/tmp')

        self.assertIs(result, True)
        from_device.assert_called_once_with(self.device)
        from_device.return_value.copyfile.assert_called_once()
        # The collected file is removed from the device after upload.
        self.device.execute.assert_any_call(
            'delete harddisk:/snapshot.tar.gz', reply=unittest.mock.ANY)

    def test_local_copy_uses_copy_from_device(self):
        """Without a remote_server the local copy_from_device path is used."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.module.get_snapshot(
                self.device, remote_path=directory)

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once()
        self.assertEqual(
            self.device.api.copy_from_device.call_args.kwargs['remote_path'],
            f'{directory}/Router_snapshot.tar.gz')

    def test_local_copy_without_remote_path_uses_default_directory(self):
        """Without a remote_path, the prefixed filename is written locally."""
        result = self.module.get_snapshot(self.device)

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once_with(
            local_path='harddisk:/snapshot.tar.gz',
            remote_path='Router_snapshot.tar.gz',
            protocol='scp',
            timeout=600)

    def test_local_copy_forwards_protocol(self):
        """Without a remote_server, protocol is forwarded to copy_from_device."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.module.get_snapshot(
                self.device, remote_path=directory, protocol='http')

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once()
        self.assertEqual(
            self.device.api.copy_from_device.call_args.kwargs['protocol'],
            'http')

    def test_local_copy_forwards_timeout(self):
        """Without a remote_server, timeout is forwarded to copy_from_device."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.module.get_snapshot(
                self.device, remote_path=directory, timeout=300)

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once()
        self.assertEqual(
            self.device.api.copy_from_device.call_args.kwargs['timeout'],
            300)

    def test_local_copy_forwards_protocol_and_timeout(self):
        """Without a remote_server, both protocol and timeout are forwarded."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.module.get_snapshot(
                self.device, remote_path=directory, protocol='tftp', timeout=120)

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once()
        call_kwargs = self.device.api.copy_from_device.call_args.kwargs
        self.assertEqual(call_kwargs['protocol'], 'tftp')
        self.assertEqual(call_kwargs['timeout'], 120)
    def test_local_copy_applies_default_prefix(self):
        """Without a prefix, device name is used as prefix for copied filename."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.module.get_snapshot(
                self.device, remote_path=directory)

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once()
        remote_path_arg = self.device.api.copy_from_device.call_args.kwargs['remote_path']
        # Filename should be prefixed with device name
        self.assertTrue(remote_path_arg.endswith('Router_snapshot.tar.gz'))

    def test_local_copy_applies_custom_prefix(self):
        """With a custom prefix, it is applied to the copied filename."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.module.get_snapshot(
                self.device, remote_path=directory, prefix='backup')

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once()
        remote_path_arg = self.device.api.copy_from_device.call_args.kwargs['remote_path']
        # Filename should be prefixed with custom prefix
        self.assertTrue(remote_path_arg.endswith('backup_snapshot.tar.gz'))

    def test_local_copy_applies_prefix_with_trailing_underscore(self):
        """With a prefix ending in underscore, it is applied as-is."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.module.get_snapshot(
                self.device, remote_path=directory, prefix='test_')

        self.assertIs(result, True)
        self.device.api.copy_from_device.assert_called_once()
        remote_path_arg = self.device.api.copy_from_device.call_args.kwargs['remote_path']
        # Existing separators are preserved without replacing the custom prefix.
        self.assertTrue(remote_path_arg.endswith('test_snapshot.tar.gz'))

    def test_remote_server_applies_default_prefix(self):
        """With a remote server and no prefix, device name is used as prefix."""
        with patch.object(self.module.FileUtils, 'from_device') as from_device:
            result = self.module.get_snapshot(
                self.device, remote_server='scp-1', remote_path='/tmp')

        self.assertIs(result, True)
        from_device.return_value.copyfile.assert_called_once()
        copy_kwargs = from_device.return_value.copyfile.call_args.kwargs
        # Destination should contain prefixed filename
        self.assertIn('Router_snapshot.tar.gz', copy_kwargs['destination'])

    def test_remote_server_applies_custom_prefix(self):
        """With a remote server and custom prefix, it is applied to the filename."""
        with patch.object(self.module.FileUtils, 'from_device') as from_device:
            result = self.module.get_snapshot(
                self.device, remote_server='scp-1', remote_path='/tmp', prefix='archive')

        self.assertIs(result, True)
        from_device.return_value.copyfile.assert_called_once()
        copy_kwargs = from_device.return_value.copyfile.call_args.kwargs
        # Destination should contain prefixed filename
        self.assertIn('archive_snapshot.tar.gz', copy_kwargs['destination'])

    def test_failed_collection_returns_false(self):
        """A failure to execute the snapshot command returns False."""
        self.device.execute.side_effect = Exception('boom')

        result = self.module.get_snapshot(
            self.device, remote_path='/tmp')

        self.assertIs(result, False)

    def test_missing_filename_in_output_returns_false(self):
        """If the output has no archive filename the API returns False."""
        self.device.execute.return_value = 'no filename here'

        result = self.module.get_snapshot(
            self.device, remote_path='/tmp')

        self.assertIs(result, False)

    def test_failed_local_copy_returns_false(self):
        """A failed local copy keeps the file and returns False."""
        self.device.api.copy_from_device.return_value = False

        result = self.module.get_snapshot(
            self.device, remote_path='/tmp')

        self.assertIs(result, False)

    def test_local_copy_exception_returns_false(self):
        """A transfer exception follows the documented boolean failure contract."""
        self.device.api.copy_from_device.side_effect = OSError('copy failed')

        result = self.module.get_snapshot(self.device, remote_path='/tmp')

        self.assertIs(result, False)


if __name__ == '__main__':
    unittest.main()
