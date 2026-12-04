from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_clear_parser_statistics,
)


class TestExecuteClearParserStatistics(TestCase):

    def test_execute_clear_parser_statistics(self):
        device = Mock()
        result = execute_clear_parser_statistics(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('clear parser statistics')
