import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.execute import (
    execute_test_cable_diagnostics_tdr_interface,
)


class TestExecuteTestCableDiagnosticsTdrInterface(TestCase):

    def test_execute_test_cable_diagnostics_tdr_interface(self):
        device = Mock()
        expected_output = (
            "TDR test started on interface Gi1/4\r\n"
            "A TDR test can take a few seconds to run on an interface\r\n"
            "Use 'show cable-diagnostics tdr' to read the TDR results."
        )
        device.execute.return_value = expected_output

        result = execute_test_cable_diagnostics_tdr_interface(
            device,
            "GigabitEthernet1/4",
        )

        self.assertEqual(result, expected_output)
        expected_commands = (
            "test cable-diagnostics tdr interface GigabitEthernet1/4"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
