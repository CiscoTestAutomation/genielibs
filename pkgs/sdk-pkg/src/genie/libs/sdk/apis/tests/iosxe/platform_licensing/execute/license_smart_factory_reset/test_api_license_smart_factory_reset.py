from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    license_smart_factory_reset,
)


class TestLicenseSmartFactoryReset(TestCase):

    def test_license_smart_factory_reset(self):
        device = Mock()
        result = license_smart_factory_reset(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'license smart factory reset'
        )
