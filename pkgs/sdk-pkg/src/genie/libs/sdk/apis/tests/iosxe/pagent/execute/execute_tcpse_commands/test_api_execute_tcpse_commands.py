from unittest import TestCase
from unittest.mock import Mock, call

from genie.libs.sdk.apis.iosxe.pagent.execute import execute_tcpse_commands


class TestExecuteTcpseCommands(TestCase):

    def test_executes_commands_in_order(self):
        device = Mock(name="pagent")
        device.name = "pagent"
        device.execute.side_effect = ["stopped", "cleared"]

        output = execute_tcpse_commands(
            device,
            ["tcpse stop reset", "tcpse clear all"],
        )

        self.assertEqual(output, ["stopped", "cleared"])
        self.assertEqual(
            device.execute.call_args_list,
            [call("tcpse stop reset"), call("tcpse clear all")],
        )

    def test_rejects_non_tcpse_command(self):
        device = Mock()

        with self.assertRaises(ValueError):
            execute_tcpse_commands(device, ["show version"])

        device.execute.assert_not_called()

    def test_validates_all_commands_before_execution(self):
        device = Mock()

        with self.assertRaises(ValueError):
            execute_tcpse_commands(
                device, ["tcpse stop reset", "show version"]
            )

        device.execute.assert_not_called()

    def test_rejects_multiline_command(self):
        device = Mock()

        with self.assertRaises(ValueError):
            execute_tcpse_commands(device, ["tcpse stop\ntcpse start"])

        device.execute.assert_not_called()
