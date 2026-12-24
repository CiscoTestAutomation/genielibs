--------------------------------------------------------------------------------
                                Fix
--------------------------------------------------------------------------------
* IOSXR
    * Modified Bgp Ops:
        * Normalized Bgp.table prefixes index locprf (str) to localpref (int) via to_int action from ShowBgpInstanceAllAll to align IOS-XR CLI and YANG Bgp.table with IOS-XE, IOS, and NX-OS.
