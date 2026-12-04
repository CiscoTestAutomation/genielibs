import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_rsvp_gracefull_restart,
)


class TestConfigureRsvpGracefullRestart(TestCase):

    def test_configure_rsvp_gracefull_restart(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_rsvp_gracefull_restart(
            device,
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, str)
        expected_commands = (
            "ip rsvp signalling hello graceful-restart mode help-neighbor"
        )
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
