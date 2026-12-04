import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.execute import (
    execute_test_idprom_fake_insert,
)


class TestExecuteTestIdpromFakeInsert(TestCase):

    def test_execute_test_idprom_fake_insert(self):
        device = Mock()
        expected_output = ""
        device.execute.return_value = expected_output

        result = execute_test_idprom_fake_insert(
            device,
            "HundredGigE1/0/10",
        )

        self.assertEqual(result, expected_output)
        expected_commands = (
            "test idprom interface HundredGigE1/0/10 fake-insert"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
