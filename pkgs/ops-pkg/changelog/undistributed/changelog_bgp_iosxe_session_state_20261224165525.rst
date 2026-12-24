--------------------------------------------------------------------------------
                                Fix
--------------------------------------------------------------------------------
* IOSXE
    * Modified Bgp Ops:
        * Normalized neighbor `session_state`, `bgp_session_transport.connection.state`, and per-address-family `session_state` to lowercase via `lower_case` action to align IOS-XE and IOS with IOS-XR and NX-OS.
