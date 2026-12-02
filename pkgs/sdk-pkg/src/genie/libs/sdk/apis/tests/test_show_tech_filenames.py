"""Show tech APIs optionally return the filename reported by the copy API."""

import importlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


PLATFORMS = (
    ('iosxe', 'Router_show_tech_20250101T000000.txt',
     'Router_show_tech_20250101T000000.txt'),
    ('nxos', 'Router_show_tech_20250101T000000.tar.gz',
     'Router_show_tech_20250101T000000.tar.gz'),
    ('iosxr', 'Router_techsupport.tar.gz', 'techsupport.tar.gz'),
    ('nxos.aci', 'Router_techsupport_tar.gz', 'techsupport.tar.gz'),
    ('apic', 'Router_techsupport_tar.gz', 'techsupport.tar.gz'),
)


class TestShowTechFilenames(unittest.TestCase):

    def collect(self, os_name, remote_path, copy_result=True, remote_server=None,
                return_filename=True):
        module = importlib.import_module(
            'genie.libs.sdk.apis.{}.support.tech_support'.format(os_name))
        device = MagicMock()
        device.name = device.hostname = 'Router'
        device.api.copy_from_device.return_value = copy_result
        device.execute.return_value = (
            'Show tech output available at harddisk: techsupport.tar.gz\n'
            'Techsupport collected at /tmp/techsupport.tar.gz')

        with patch.object(module, 'datetime', create=True) as mock_datetime, \
                patch.object(module.FileUtils, 'from_device') as from_device:
            mock_datetime.now.return_value.strftime.return_value = \
                '20250101T000000000'
            mock_datetime.utcnow.return_value.strftime.return_value = \
                '20250101T000000000'
            options = {} if return_filename is None else {
                'return_filename': return_filename}
            result = module.get_show_tech(device, remote_path=remote_path,
                                          remote_server=remote_server, **options)
        return result, device, from_device

    def test_local_directory_returns_copied_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            for os_name, expected, _ in PLATFORMS:
                with self.subTest(os=os_name):
                    result, device, _ = self.collect(
                        os_name, directory, copy_result=expected)
                    self.assertEqual(result, expected)
                    self.assertEqual(
                        device.api.copy_from_device.call_args.kwargs['remote_path'],
                        directory)
                    self.assertIs(
                        device.api.copy_from_device.call_args.kwargs['return_filename'],
                        True)

    def test_explicit_destination_returns_its_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = str(Path(directory) / 'custom-tech.txt')
            for os_name, _, _ in PLATFORMS:
                with self.subTest(os=os_name):
                    result, _, _ = self.collect(
                        os_name, destination, copy_result='custom-tech.txt')
                    self.assertEqual(result, 'custom-tech.txt')

    def test_copy_api_result_is_used_without_reconstructing_it(self):
        with tempfile.TemporaryDirectory() as directory:
            copied_name = 'actual_name.tar.gz_20250101T010203000'
            for os_name, _, _ in PLATFORMS:
                with self.subTest(os=os_name):
                    result, _, _ = self.collect(
                        os_name, directory, copy_result=copied_name)
                    self.assertEqual(result, copied_name)

    def test_failed_local_copy_remains_false(self):
        with tempfile.TemporaryDirectory() as directory:
            for os_name, _, _ in PLATFORMS:
                with self.subTest(os=os_name):
                    result, _, _ = self.collect(os_name, directory,
                                                copy_result=False)
                    self.assertIs(result, False)

    def test_default_return_remains_boolean(self):
        with tempfile.TemporaryDirectory() as directory:
            for os_name, _, _ in PLATFORMS:
                with self.subTest(os=os_name, destination='local'):
                    result, device, _ = self.collect(
                        os_name, directory, return_filename=None)
                    self.assertIs(result, True)
                    self.assertIs(
                        device.api.copy_from_device.call_args.kwargs[
                            'return_filename'], False)
                with self.subTest(os=os_name, destination='server'):
                    result, _, _ = self.collect(
                        os_name, '/tmp', remote_server='scp-1',
                        return_filename=None)
                    self.assertIs(result, True)

    def test_named_server_returns_destination_filename(self):
        for os_name, _, expected in PLATFORMS:
            with self.subTest(os=os_name):
                result, device, from_device = self.collect(
                    os_name, '/tmp', remote_server='scp-1')
                self.assertEqual(result, expected)
                device.api.copy_from_device.assert_not_called()
                from_device.assert_called_once_with(device)

    def test_iosxe_forwards_copy_options(self):
        module = importlib.import_module(
            'genie.libs.sdk.apis.iosxe.support.tech_support')
        device = MagicMock()
        device.name = device.hostname = 'Router'
        device.api.copy_from_device.return_value = \
            'Router_show_tech_20250101T000000.txt'

        with tempfile.TemporaryDirectory() as directory, \
                patch.object(module, 'datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = \
                '20250101T000000000'
            result = module.get_show_tech(
                device, remote_path=directory, protocol='http', timeout=900,
                vrf='Mgmt-vrf', return_filename=True)

        self.assertEqual(result, 'Router_show_tech_20250101T000000.txt')
        self.assertEqual(
            device.api.copy_from_device.call_args.kwargs['protocol'], 'http')
        self.assertEqual(
            device.api.copy_from_device.call_args.kwargs['timeout'], 900)
        self.assertEqual(
            device.api.copy_from_device.call_args.kwargs['vrf'], 'Mgmt-vrf')
        self.assertIs(
            device.api.copy_from_device.call_args.kwargs['return_filename'],
            True)


if __name__ == '__main__':
    unittest.main()
