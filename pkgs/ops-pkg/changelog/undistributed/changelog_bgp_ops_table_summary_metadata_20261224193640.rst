--------------------------------------------------------------------------------
                                Fix
--------------------------------------------------------------------------------
* IOSXE
    * Modified Bgp Ops:
        * Fixed show bgp all summary src paths for Bgp.table local_as and routing_table_version (inherited by IOS), merging only into existing table VRF/AF entries without creating phantom empty AFs.
* NXOS
    * Modified Bgp Ops:
        * Fixed malformed regex group and scalar path in ShowBgpVrfAllAllSummary add_leaf mappings for Bgp.table route_identifier and local_as (inherited by XML/YANG), merging only into existing table VRF/AF entries.
