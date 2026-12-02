"""APIC copy options are passed to the shared ACI copy implementation."""

import unittest
from unittest.mock import MagicMock, patch

from genie.libs.sdk.apis.apic.utils import copy_from_device


class TestCopyFromDevice(unittest.TestCase):

    @patch('genie.libs.sdk.apis.apic.utils.aci_copy_from_device')
    def test_optional_filename_result_is_forwarded(self, shared_copy):
        shared_copy.return_value = 'actual.tar.gz'
        device = MagicMock()

        self.assertEqual(copy_from_device(
            device, local_path='/tmp/techsupport.tar.gz',
            return_filename=True), 'actual.tar.gz')
        self.assertIs(shared_copy.call_args.kwargs['return_filename'], True)


if __name__ == '__main__':
    unittest.main()
