import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_explicit_path,
)


class TestConfigureExplicitPath(TestCase):

    def test_configure_explicit_path(self):
        device = Mock()
        device.config.return_value = None

        result = configure_explicit_path(
            device,
            "sample",
            ['2.2.2.2'],
            "loose",
        )

        self.assertIsNone(result)
        device.config.assert_called_once()
        commands = device.config.call_args.args[0]
        self.assertIsInstance(commands, list)
        expected_commands = [
            "ip explicit-path name sample enable",
            "index 1 next-address loose 2.2.2.2",
        ]
        self.assertEqual(commands, expected_commands)
        device.config.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
