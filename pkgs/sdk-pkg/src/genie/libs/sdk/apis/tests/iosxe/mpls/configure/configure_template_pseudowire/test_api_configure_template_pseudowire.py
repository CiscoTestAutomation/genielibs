import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_template_pseudowire,
)


class TestConfigureTemplatePseudowire(TestCase):

    def test_configure_template_pseudowire(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_template_pseudowire(
            device,
            "pseudowire",
            "vpls-template",
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, list)
        expected_commands = [
            "template type pseudowire vpls-template",
            "encapsulation mpls",
        ]
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
