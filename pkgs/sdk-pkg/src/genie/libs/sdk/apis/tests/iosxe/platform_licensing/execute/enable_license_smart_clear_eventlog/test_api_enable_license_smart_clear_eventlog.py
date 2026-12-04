from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    enable_license_smart_clear_eventlog,
)


class TestEnableLicenseSmartClearEventlog(TestCase):

    def test_enable_license_smart_clear_eventlog(self):
        device = Mock()
        result = enable_license_smart_clear_eventlog(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'license smart clear eventlog'
        )
