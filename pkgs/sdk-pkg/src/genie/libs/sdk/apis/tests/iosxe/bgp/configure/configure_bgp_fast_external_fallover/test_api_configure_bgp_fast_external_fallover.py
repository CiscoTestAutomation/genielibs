from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.bgp.configure import (
    configure_bgp_fast_external_fallover,
)


class TestConfigureBgpFastExternalFallover(TestCase):

    def test_configure_bgp_fast_external_fallover(self):
        device = Mock()

        configure_bgp_fast_external_fallover(device, 1)

        device.configure.assert_called_once_with([
            "router bgp 1",
            " bgp fast-external-fallover",
        ])
