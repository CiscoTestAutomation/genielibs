from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    enable_license_smart_authorization_return,
)


class TestEnableLicenseSmartAuthorizationReturn(TestCase):

    def test_enable_license_smart_authorization_return(self):
        device = Mock()
        result = enable_license_smart_authorization_return(
            device, 'all', 'offline', 'test_path'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'license smart authorization return all offline test_path'
        )
