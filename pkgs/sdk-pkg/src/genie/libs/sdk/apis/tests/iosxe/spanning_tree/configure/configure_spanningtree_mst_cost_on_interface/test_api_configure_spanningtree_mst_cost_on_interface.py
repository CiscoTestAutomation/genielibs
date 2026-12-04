from unittest import TestCase
from genie.libs.sdk.apis.iosxe.spanning_tree.configure import configure_spanningtree_mst_cost_on_interface
from unittest.mock import Mock


class TestConfigureSpanningtreeMstCostOnInterface(TestCase):

    def test_configure_spanningtree_mst_cost_on_interface(self):
        self.device = Mock()
        result = configure_spanningtree_mst_cost_on_interface(self.device, 'FiftyGigE1/1/3', '1', '10000')
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['interface FiftyGigE1/1/3', 'spanning-tree mst 1 cost 10000'],)
        )
