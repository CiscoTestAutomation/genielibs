from unittest import TestCase
from unittest.mock import ANY, MagicMock, call, patch
from unicon.core.errors import SubCommandFailure, TimeoutError

from genie.metaparser.util.exceptions import SchemaEmptyParserError
from genie.testbed import load
from genie.libs.sdk.apis.iosxe.platform.execute import (
    _get_child_directory,
    delete_unprotected_files,
)


class TestDeleteUnprotectedFiles(TestCase):

    def test_recursive_cleanup_quotes_paths_and_respects_protected_list(self):
        device = MagicMock()
        device.parse.side_effect = [
            {'dir': {'dir': 'sdflash:/', 'sdflash:/': {'files': {
                'System Volume Information': {'permissions': 'drwx', 'size': '32768'},
                'keep files': {'permissions': 'drwx', 'size': '32768'},
            }}}},
            {'dir': {'dir': 'sdflash:/System Volume Information/',
                     'sdflash:/System Volume Information/': {'files': {
                'old image.bin': {'permissions': '-rwx', 'size': '1024'},
            }}}},
        ]
        device.execute.side_effect = ['root listing', 'child listing']
        file_utils = MagicMock()
        with patch(
                'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
                return_value=file_utils):
            delete_unprotected_files(
                device, directory='sdflash:/', protected=['keep files'],
                destination='sdflash:/', recursive=True)

        self.assertEqual(device.execute.call_args_list, [
            call('dir sdflash:/', timeout=300),
            call('dir "sdflash:/System Volume Information/"', timeout=300),
        ])
        self.assertEqual(device.parse.call_args_list, [
            call('dir sdflash:/', output='root listing'),
            call('dir', output='child listing'),
        ])
        file_utils.deletefile.assert_called_once()
        self.assertEqual(file_utils.deletefile.call_args.args,
                         ('sdflash:/System Volume Information/old image.bin',))

    def test_spaced_path_uses_real_dir_parser(self):
        device = load({'devices': {'uut': {
            'os': 'iosxe', 'platform': 'ie3k', 'connections': {}}}}).devices['uut']
        device.execute = MagicMock(return_value=(
            'Directory of sdflash:/work files/\n\n'
            '10 -rwx 1024 Nov 1 2026 02:20:56 +00:00 old image.bin\n\n'
            '3972005888 bytes total (3247341568 bytes free)'))
        file_utils = MagicMock()
        with patch(
                'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
                return_value=file_utils):
            delete_unprotected_files(
                device, directory='sdflash:/work files/', protected=[],
                destination='sdflash:/work files/')
        device.execute.assert_called_once_with(
            'dir "sdflash:/work files/"', timeout=300)
        file_utils.deletefile.assert_called_once()
        self.assertEqual(file_utils.deletefile.call_args.args,
                         ('sdflash:/work files/old image.bin',))

    def test_recursive_listing_errors_propagate(self):
        for error in (SubCommandFailure('Invalid input'),
                      TimeoutError('Device timed out'),
                      ConnectionError('Connection lost')):
            for allow_failure in (False, True):
                with self.subTest(error=type(error).__name__, allow_failure=allow_failure):
                    device = MagicMock()
                    device.execute.side_effect = error
                    with patch(
                            'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device'), \
                            self.assertRaises(type(error)):
                        delete_unprotected_files(
                            device, directory='sdflash:/work files/',
                            protected=[], recursive=True,
                            allow_failure=allow_failure)
                    device.parse.assert_not_called()

    def test_get_child_directory_normalizes_separator(self):
        self.assertEqual(
            _get_child_directory('bootflash:', 'core'),
            'bootflash:/core/')
        self.assertEqual(
            _get_child_directory('bootflash:/', 'core'),
            'bootflash:/core/')
        self.assertEqual(
            _get_child_directory('bootflash:/core', 'modules/'),
            'bootflash:/core/modules/')

    def test_non_recursive_deletion_skips_directory(self):
        device = MagicMock()
        device.parse.return_value = {
            'dir': {
                'dir': 'bootflash:/',
                'bootflash:/': {
                    'files': {
                        'core': {
                            'permissions': 'drwx',
                            'size': '4096',
                        },
                        'old-crashinfo.log': {
                            'permissions': '-rw-',
                            'size': '1024',
                        },
                        'unknown-entry': {
                            'permissions': '',
                            'size': '2048',
                        },
                    },
                },
            },
        }
        file_utils = MagicMock()

        with patch(
            'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
            return_value=file_utils,
        ):
            delete_unprotected_files(
                device,
                directory='bootflash:/',
                protected=[],
                destination='bootflash:/',
            )

        file_utils.deletefile.assert_called_once_with(
            'bootflash:/old-crashinfo.log', timeout_seconds=300,
            force=True, device=device)

    def test_deletion_timeout_is_capped_by_cleanup_deadline(self):
        device = MagicMock()
        device.parse.return_value = {
            'dir': {
                'dir': 'bootflash:/',
                'bootflash:/': {
                    'files': {
                        'old.log': {
                            'permissions': '-rw-',
                            'size': '1024',
                        },
                    },
                },
            },
        }
        file_utils = MagicMock()

        with patch(
                'genie.libs.sdk.apis.iosxe.platform.execute.'
                'FileUtils.from_device',
                return_value=file_utils), patch(
                    'genie.libs.sdk.apis.iosxe.platform.execute.'
                    'time.monotonic',
                    side_effect=[100, 101, 102]):
            delete_unprotected_files(
                device,
                directory='bootflash:/',
                protected=[],
                files_to_delete=['old.log'],
                dir_output='captured output',
                destination='bootflash:/',
                deadline=110,
            )

        file_utils.deletefile.assert_called_once_with(
            'bootflash:/old.log', timeout_seconds=9,
            force=True, device=device)

    def test_recursive_deletion_traverses_directory(self):
        device = MagicMock()
        device.parse.side_effect = [
            {
                'dir': {
                    'dir': 'bootflash:/',
                    'bootflash:/': {
                        'files': {
                            'core': {
                                'permissions': 'drwx',
                                'size': '4096',
                            },
                        },
                    },
                },
            },
            {
                'dir': {
                    'dir': 'bootflash:/core/',
                    'bootflash:/core/': {
                        'files': {
                            'crashinfo.log': {
                                'permissions': '-rw-',
                                'size': '1024',
                            },
                            'nested': {
                                'permissions': 'drwx',
                                'size': '512',
                            },
                        },
                    },
                },
            },
            {
                'dir': {
                    'dir': 'bootflash:/core/nested/',
                    'bootflash:/core/nested/': {
                        'files': {
                            'nested-crashinfo.log': {
                                'permissions': '-rw-',
                                'size': '512',
                            },
                        },
                    },
                },
            },
        ]
        file_utils = MagicMock()

        with patch(
            'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
            return_value=file_utils,
        ):
            delete_unprotected_files(
                device,
                directory='bootflash:/',
                protected=[],
                files_to_delete=['core'],
                dir_output='root dir output',
                destination='bootflash:/',
                recursive=True,
            )

        device.parse.assert_has_calls([
            call('dir bootflash:/', output='root dir output'),
            call('dir bootflash:/core/', output=ANY),
            call('dir bootflash:/core/nested/', output=ANY),
        ])
        device.execute.assert_has_calls([
            call('dir bootflash:/core/', timeout=300),
            call('dir bootflash:/core/nested/', timeout=300),
        ])
        file_utils.deletefile.assert_has_calls([
            call('bootflash:/core/crashinfo.log', timeout_seconds=300,
                 force=True, device=device),
            call(
                'bootflash:/core/nested/nested-crashinfo.log',
                timeout_seconds=300,
                force=True,
                device=device),
        ])
        self.assertEqual(file_utils.deletefile.call_count, 2)

    def test_recursive_deletion_skips_child_directory_that_disappeared(self):
        device = MagicMock()
        device.parse.side_effect = [
            {
                'dir': {
                    'dir': 'bootflash:/',
                    'bootflash:/': {
                        'files': {
                            'missing': {
                                'permissions': 'drwx',
                                'size': '20',
                            },
                            'existing': {
                                'permissions': 'drwx',
                                'size': '10',
                            },
                        },
                    },
                },
            },
            SchemaEmptyParserError('Parser Output is empty'),
            {
                'dir': {
                    'dir': 'bootflash:/existing/',
                    'bootflash:/existing/': {
                        'files': {
                            'old.log': {
                                'permissions': '-rw-',
                                'size': '1024',
                            },
                        },
                    },
                },
            },
        ]
        device.execute.side_effect = [
            '%Error opening bootflash:/missing/ (No such file or directory)',
            'existing directory output',
        ]
        file_utils = MagicMock()

        with patch(
            'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
            return_value=file_utils,
        ):
            delete_unprotected_files(
                device,
                directory='bootflash:/',
                protected=[],
                files_to_delete=['missing', 'existing'],
                dir_output='root directory output',
                destination='bootflash:/',
                recursive=True,
            )

        device.parse.assert_has_calls([
            call('dir bootflash:/', output='root directory output'),
            call('dir bootflash:/missing/', output=ANY),
            call('dir bootflash:/existing/', output=ANY),
        ])
        file_utils.deletefile.assert_called_once_with(
            'bootflash:/existing/old.log', timeout_seconds=300,
            force=True, device=device)

    def test_recursive_deletion_normalizes_filesystem_root_path(self):
        device = MagicMock()
        device.parse.side_effect = [
            {
                'dir': {
                    'dir': 'bootflash:',
                    'bootflash:': {
                        'files': {
                            'core': {
                                'permissions': 'drwx',
                                'size': '4096',
                            },
                        },
                    },
                },
            },
            {
                'dir': {
                    'dir': 'bootflash:/core/',
                    'bootflash:/core/': {
                        'files': {
                            'big.core.gz': {
                                'permissions': '-rw-',
                                'size': '900',
                            },
                            'modules': {
                                'permissions': 'drwx',
                                'size': '100',
                            },
                        },
                    },
                },
            },
            {
                'dir': {
                    'dir': 'bootflash:/core/modules/',
                    'bootflash:/core/modules/': {
                        'files': {
                            'module.log': {
                                'permissions': '-rw-',
                                'size': '100',
                            },
                        },
                    },
                },
            },
        ]
        file_utils = MagicMock()

        with patch(
            'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
            return_value=file_utils,
        ):
            delete_unprotected_files(
                device,
                directory='bootflash:',
                protected=[],
                files_to_delete=['core'],
                destination='bootflash:',
                recursive=True,
            )

        device.parse.assert_has_calls([
            call('dir bootflash:', output=ANY),
            call('dir bootflash:/core/', output=ANY),
            call('dir bootflash:/core/modules/', output=ANY),
        ])
        device.execute.assert_has_calls([
            call('dir bootflash:', timeout=300),
            call('dir bootflash:/core/', timeout=300),
            call('dir bootflash:/core/modules/', timeout=300),
        ])
        file_utils.deletefile.assert_has_calls([
            call('bootflash:/core/big.core.gz', timeout_seconds=300,
                 force=True, device=device),
            call(
                'bootflash:/core/modules/module.log',
                timeout_seconds=300,
                force=True,
                device=device),
        ])
        self.assertEqual(file_utils.deletefile.call_count, 2)

    def test_recursive_deletion_preserves_protected_files(self):
        device = MagicMock()
        device.parse.side_effect = [
            {
                'dir': {
                    'dir': 'bootflash:/',
                    'bootflash:/': {
                        'files': {
                            'core': {
                                'permissions': 'drwx',
                                'size': '4096',
                            },
                        },
                    },
                },
            },
            {
                'dir': {
                    'dir': 'bootflash:/core/',
                    'bootflash:/core/': {
                        'files': {
                            'keep.log': {
                                'permissions': '-rw-',
                                'size': '1024',
                            },
                            'delete.log': {
                                'permissions': '-rw-',
                                'size': '1024',
                            },
                        },
                    },
                },
            },
        ]
        file_utils = MagicMock()

        with patch(
            'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
            return_value=file_utils,
        ):
            delete_unprotected_files(
                device,
                directory='bootflash:/',
                protected=['keep.log'],
                files_to_delete=['core'],
                destination='bootflash:/',
                recursive=True,
            )

        file_utils.deletefile.assert_called_once_with(
            'bootflash:/core/delete.log', timeout_seconds=300,
            force=True, device=device)

    def test_recursive_deletion_stops_when_stop_check_succeeds(self):
        device = MagicMock()
        device.parse.side_effect = [
            {
                'dir': {
                    'dir': 'bootflash:/',
                    'bootflash:/': {
                        'files': {
                            'core': {
                                'permissions': 'drwx',
                                'size': '4096',
                            },
                        },
                    },
                },
            },
            {
                'dir': {
                    'dir': 'bootflash:/core/',
                    'bootflash:/core/': {
                        'files': {
                            'first.log': {
                                'permissions': '-rw-',
                                'size': '1024',
                            },
                            'second.log': {
                                'permissions': '-rw-',
                                'size': '2048',
                            },
                        },
                    },
                },
            },
        ]
        file_utils = MagicMock()
        stop_check = MagicMock(return_value=True)

        with patch(
            'genie.libs.sdk.apis.iosxe.platform.execute.FileUtils.from_device',
            return_value=file_utils,
        ):
            result = delete_unprotected_files(
                device,
                directory='bootflash:/',
                protected=[],
                files_to_delete=['core'],
                destination='bootflash:/',
                recursive=True,
                stop_check=stop_check,
            )

        self.assertTrue(result)
        file_utils.deletefile.assert_called_once_with(
            'bootflash:/core/second.log', timeout_seconds=300,
            force=True, device=device)
        stop_check.assert_called_once()
