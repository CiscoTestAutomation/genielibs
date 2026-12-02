from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_show_platform_hardware_qfp_active_feature_alg_statistics_clear,
)


class TestExecuteShowPlatformHardwareQfpActiveFeatureAlgStatisticsClear(TestCase):

    def test_executes_generic_alg_statistics_clear(self):
        device = Mock(name="uut")
        device.name = "uut"

        result = execute_show_platform_hardware_qfp_active_feature_alg_statistics_clear(
            device
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            "show platform hardware qfp active feature alg statistics clear"
        )
