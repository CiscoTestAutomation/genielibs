import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    debug_lfd_label_statistics,
)


class TestDebugLfdLabelStatistics(TestCase):

    def test_debug_lfd_label_statistics(self):
        device = Mock()
        device.execute.return_value = None

        result = debug_lfd_label_statistics(
            device,
            19,
        )

        self.assertIsNone(result)
        device.execute.assert_called_once()
        commands = device.execute.call_args.args[0]
        self.assertIsInstance(commands, str)
        expected_commands = "debug mpls lfd local-label 19 statistics-enable"
        self.assertEqual(commands, expected_commands)
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
