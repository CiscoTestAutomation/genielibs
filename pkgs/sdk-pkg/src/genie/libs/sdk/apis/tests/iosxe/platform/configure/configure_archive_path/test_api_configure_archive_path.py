from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    configure_archive_path,
)


class TestConfigureArchivePath(TestCase):

    def test_configure_archive_path(self):
        device = Mock()
        result = configure_archive_path(device, 'flash:')

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            ['archive', 'path flash:']
        )
