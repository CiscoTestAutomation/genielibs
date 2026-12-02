from unittest import TestCase
from genie.libs.sdk.apis.iosxe.spanning_tree.configure import unconfigure_spanning_tree_mst_priority_configuration
from unittest.mock import Mock


class TestUnconfigureSpanningTreeMstPriorityConfiguration(TestCase):

    def test_unconfigure_spanning_tree_mst_priority_configuration(self):
        self.device = Mock()
        result = unconfigure_spanning_tree_mst_priority_configuration(self.device, '1', 0)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['no spanning-tree mst 1 priority 0'],)
        )
