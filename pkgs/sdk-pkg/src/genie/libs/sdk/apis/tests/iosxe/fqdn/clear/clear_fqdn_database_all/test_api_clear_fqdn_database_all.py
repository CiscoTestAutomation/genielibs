import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.fqdn.clear import (
    clear_fqdn_database_all,
)


class TestClearFqdnDatabaseAll(TestCase):

    def test_clear_fqdn_database_all(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_fqdn_database_all(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "clear fqdn database all"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
