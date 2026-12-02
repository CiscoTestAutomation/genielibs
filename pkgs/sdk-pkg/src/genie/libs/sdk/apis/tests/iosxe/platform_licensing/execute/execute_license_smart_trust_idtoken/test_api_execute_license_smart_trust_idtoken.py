from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    execute_license_smart_trust_idtoken,
)


class TestExecuteLicenseSmartTrustIdtoken(TestCase):

    def test_execute_license_smart_trust_idtoken(self):
        device = Mock()
        result = execute_license_smart_trust_idtoken(device, 'test', 'all')

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'license smart trust idtoken test all force'
        )
