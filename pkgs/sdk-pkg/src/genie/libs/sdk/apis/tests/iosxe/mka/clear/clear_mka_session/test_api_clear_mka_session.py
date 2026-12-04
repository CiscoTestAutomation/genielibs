from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mka.clear import clear_mka_session


class TestClearMkaSession(TestCase):

    def test_clear_mka_session(self):
        device = Mock()
        result = clear_mka_session(device, 30)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'clear mka sessions', timeout=30
        )
