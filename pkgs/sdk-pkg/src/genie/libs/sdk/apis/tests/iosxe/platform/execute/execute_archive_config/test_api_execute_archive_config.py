import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_archive_config,
)


class TestExecuteArchiveConfig(TestCase):

    def test_execute_archive_config(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_archive_config(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "archive config"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
