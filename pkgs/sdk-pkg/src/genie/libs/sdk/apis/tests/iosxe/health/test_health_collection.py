"""Verified artifact collection through the existing Health APIs."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from genie.metaparser.util.exceptions import InvalidCommandError
from genie.libs.sdk.apis.iosxe.health.health import health_core, health_crashinfo


def parsed(*files):
    result = Mock()
    result.q.get_values.return_value = list(files)
    return result


class TestHealthCollection(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.runtime = SimpleNamespace(health_data={},
                                       synchro=SimpleNamespace(dict=dict),
                                       directory=self.temp.name)
        self.patch = patch('genie.libs.sdk.apis.iosxe.health.health.runtime', self.runtime)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.device = Mock(name='device')
        self.device.name = 'uut'
        self.device.chassis_type = None
        self.device.is_ha = False
        self.device.api.copy_from_device.side_effect = self.copy_artifact

    def copy_artifact(self, local_path, remote_path, **kwargs):
        filename = local_path.replace(':', '/').rsplit('/', 1)[-1]
        destination = Path(remote_path) / ('selected_' + filename)
        destination.write_text('controlled artifact')
        return {'status': 'success', 'verified': True,
                'resolved_destination': str(destination)}

    def collect(self, **kwargs):
        return health_core(self.device, default_dir=['flash:/core/'],
                           collect_to_runinfo=True, delete_core=True, **kwargs)

    def test_old_files_are_preserved_and_new_file_is_verified_before_delete(self):
        self.device.parse.side_effect = [parsed('old.core.gz'),
                                        parsed('old.core.gz', 'new.core.gz')]
        self.collect(baseline_only=True)
        self.device.api.copy_from_device.assert_not_called()
        result = self.collect()['health_data']
        self.assertEqual(result['num_of_cores'], 1)
        self.assertTrue(result['corefiles'][0]['copied'])
        self.assertTrue(result['corefiles'][0]['deleted'])
        destination = Path(result['corefiles'][0]['archive_path'])
        self.assertTrue(destination.is_file())
        self.assertEqual(destination.read_text(), 'controlled artifact')
        self.assertEqual(destination.name, 'selected_new.core.gz')
        self.device.execute.assert_called_once_with('delete /force flash:/core/new.core.gz')
        args = self.device.api.copy_from_device.call_args.kwargs
        self.assertTrue(args['verify_transfer'])
        self.assertTrue(args['return_result'])
        self.assertTrue(args['remote_path_is_dir'])
        self.assertEqual(args['protocol'], 'http')
        self.assertTrue(args['remote_path'].startswith(self.temp.name))
        self.assertEqual(destination.parent, Path(args['remote_path']))

    def test_failed_first_scan_is_retried_as_baseline(self):
        self.device.parse.side_effect = [RuntimeError('disconnected'),
                                        parsed('old.core.gz'),
                                        parsed('old.core.gz', 'new.core.gz')]
        self.collect(baseline_only=True)
        self.collect()
        self.device.api.copy_from_device.assert_not_called()
        self.collect()
        self.device.execute.assert_called_once_with('delete /force flash:/core/new.core.gz')

    def test_failed_and_unverified_copies_retain_files_and_retry(self):
        self.device.parse.side_effect = [parsed(), parsed('new.core.gz'),
                                        parsed('new.core.gz'), parsed('new.core.gz')]
        self.device.api.copy_from_device.side_effect = [RuntimeError('copy failed'),
            {'status': 'success', 'verified': False},
            {'status': 'success', 'verified': True,
             'resolved_destination': self.temp.name + '/renamed_new.core.gz'}]
        self.collect(baseline_only=True)
        self.collect()
        self.collect()
        self.device.execute.assert_not_called()
        self.collect()
        self.device.execute.assert_called_once()

    def test_unavailable_filesystem_does_not_block_healthy_filesystem(self):
        self.device.parse.side_effect = [parsed(), InvalidCommandError('no disk'),
                                        parsed('new.core.gz'), InvalidCommandError('no disk')]
        options = dict(default_dir=['flash:/core/', 'harddisk:/core/'],
                       collect_to_runinfo=True, delete_core=True)
        health_core(self.device, baseline_only=True, **options)
        result = health_core(self.device, **options)['health_data']
        self.assertEqual(result['scan_errors'], ['harddisk:/core/'])
        self.device.execute.assert_called_once_with('delete /force flash:/core/new.core.gz')

    def test_same_basename_on_different_filesystems_has_separate_copies(self):
        self.device.parse.side_effect = [parsed(), parsed(), parsed('new.core.gz'),
                                        parsed('new.core.gz')]
        options = dict(default_dir=['flash:/core/', 'stby-flash:/core/'],
                       collect_to_runinfo=True, delete_core=False)
        health_core(self.device, baseline_only=True, **options)
        health_core(self.device, **options)
        targets = [c.kwargs['remote_path'] for c in self.device.api.copy_from_device.call_args_list]
        self.assertEqual(len(set(targets)), 2)
        self.device.execute.assert_not_called()

    def test_crashinfo_uses_same_verified_collection(self):
        self.device.parse.side_effect = [parsed('old_crashinfo'),
                                        parsed('old_crashinfo', 'new_crashinfo')]
        options = dict(collect_to_runinfo=True, archive_dir=self.temp.name)
        health_crashinfo(self.device, copy_files=False, baseline_only=True, **options)
        result = health_crashinfo(self.device, delete_files=True, **options)['health_data']
        self.assertEqual(result['num_of_crashfiles'], 1)
        destination = Path(result['crashfiles'][0]['archive_path'])
        self.assertTrue(destination.is_file())
        self.assertEqual(destination.name, 'selected_new_crashinfo')
        self.device.execute.assert_called_once_with('delete /force crashinfo:new_crashinfo')

    def test_second_device_does_not_share_first_device_baseline(self):
        self.device.parse.side_effect = [parsed('old.core.gz'), parsed('old.core.gz')]
        self.collect(baseline_only=True)
        self.device.name = 'other'
        self.collect()
        self.device.api.copy_from_device.assert_not_called()

    def test_collection_includes_system_reports(self):
        self.device.parse.side_effect = [parsed(), parsed('router-system-report.tar.gz')]
        health_crashinfo(self.device, collect_to_runinfo=True, baseline_only=True)
        result = health_crashinfo(self.device, collect_to_runinfo=True, delete_files=True)
        self.assertEqual(result['health_data']['num_of_crashfiles'], 1)
        self.device.execute.assert_called_once_with(
            'delete /force crashinfo:router-system-report.tar.gz')


if __name__ == '__main__':
    unittest.main()
