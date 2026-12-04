import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_install_label,
)


class TestExecuteInstallLabel(TestCase):

    def test_execute_install_label(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_install_label(
            device,
            3,
            "baseImageId_3",
            None,
            "",
        )

        self.assertIsNone(result)
        expected_commands = "install label 3 label-name baseImageId_3 "
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
