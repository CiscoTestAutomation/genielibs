import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.execute import (
    execute_test_fru_fake_insert,
)


class TestExecuteTestFruFakeInsert(TestCase):

    def test_execute_test_fru_fake_insert(self):
        device = Mock()
        expected_output = ""
        device.execute.return_value = expected_output

        result = execute_test_fru_fake_insert(
            device,
            "active",
        )

        self.assertEqual(result, expected_output)
        expected_commands = (
            "test platform software fed switch active fru fake-insert"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
