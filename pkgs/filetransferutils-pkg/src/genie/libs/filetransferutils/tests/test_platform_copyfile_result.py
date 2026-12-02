#!/usr/bin/env python

import unittest
from unittest.mock import Mock, patch

from genie.libs.filetransferutils.plugins.apic.fileutils import (
    FileUtils as ApicFileUtils,
)
from genie.libs.filetransferutils.plugins.junos.fileutils import (
    FileUtils as JunosFileUtils,
)
from genie.libs.filetransferutils.plugins.linux.fileutils import (
    FileUtils as LinuxFileUtils,
)
from genie.libs.filetransferutils.plugins.fileutils import (
    FileUtils as DeviceFileUtils,
)


class TestPlatformCopyfileResult(unittest.TestCase):

    result = {
        'status': 'success',
        'verified': True,
        'bytes_copied': 12,
    }

    def _new_wrapper(self, file_utils_class):
        file_utils = object.__new__(file_utils_class)
        file_utils.get_server = Mock(return_value='server')
        file_utils.get_auth = Mock(return_value=('user', 'password'))
        file_utils.validate_and_update_url = Mock(
            side_effect=lambda url, **kwargs: url)
        file_utils._resolve_server_route_url = Mock(
            side_effect=lambda url, **kwargs: url)
        return file_utils

    def _assert_structured_result_is_returned(self, file_utils_class,
                                              source, destination):
        file_utils = self._new_wrapper(file_utils_class)
        device = Mock()

        with patch.object(DeviceFileUtils, 'copyfile',
                          return_value=self.result) as copyfile:
            result = file_utils.copyfile(
                source=source,
                destination=destination,
                device=device,
                return_result=True,
                verify_transfer=True,
            )

        self.assertIs(result, self.result)
        self.assertTrue(copyfile.call_args.kwargs['return_result'])
        self.assertTrue(copyfile.call_args.kwargs['verify_transfer'])

    def test_apic_copyfile_preserves_structured_result(self):
        self._assert_structured_result_is_returned(
            ApicFileUtils,
            'flash:/source.txt',
            'scp://server//results/source.txt',
        )

    def test_linux_copyfile_preserves_structured_result(self):
        self._assert_structured_result_is_returned(
            LinuxFileUtils,
            '/tmp/source.txt',
            'scp://server//results/source.txt',
        )

    def test_junos_copyfile_preserves_structured_result(self):
        self._assert_structured_result_is_returned(
            JunosFileUtils,
            'flash:/source.txt',
            'ftp://server//results/source.txt',
        )


if __name__ == '__main__':
    unittest.main()
