--------------------------------------------------------------------------------
                                Fix
--------------------------------------------------------------------------------
* IOSXE
    * Modified Bgp Ops:
        * Mapped route_info from show bgp all detail to table prefixes index path (inherited by IOS), trimming whitespace and omitting Local placeholders to match IOS-XR and NX-OS.
* NXOS
    * Modified Bgp Ops:
        * Mapped path from ShowBgpVrfAllAll to table prefixes index path to align BGP table AS-Path exposure across IOS-XE, IOS, IOS-XR, and NX-OS.
