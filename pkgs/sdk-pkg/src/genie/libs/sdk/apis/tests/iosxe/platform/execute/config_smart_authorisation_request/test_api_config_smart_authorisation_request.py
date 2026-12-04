import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    config_smart_authorisation_request,
)


class TestConfigSmartAuthorisationRequest(TestCase):

    def test_config_smart_authorisation_request(self):
        device = Mock()
        device.execute.return_value = None

        result = config_smart_authorisation_request(
            device,
            "test",
            "local",
        )

        self.assertIsNone(result)
        expected_commands = "license smart authorization request add test local"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
