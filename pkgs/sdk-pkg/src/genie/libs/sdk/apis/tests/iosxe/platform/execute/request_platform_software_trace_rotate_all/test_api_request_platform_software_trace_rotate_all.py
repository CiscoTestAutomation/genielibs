import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    request_platform_software_trace_rotate_all,
)


class TestRequestPlatformSoftwareTraceRotateAll(TestCase):

    def test_request_platform_software_trace_rotate_all(self):
        device = Mock()
        device.execute.return_value = None

        result = request_platform_software_trace_rotate_all(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "request platform software trace rotate all"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
