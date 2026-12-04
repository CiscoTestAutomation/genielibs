--------------------------------------------------------------------------------
                                      Fix                                       
--------------------------------------------------------------------------------

* iosxe
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_disable_debug_all
        * test_api_enable_license_smart_authorization_return
        * test_api_enable_license_smart_clear_eventlog
        * test_api_execute_license_smart_save_usage_all_file
        * test_api_execute_license_smart_save_usage_rum_id_file
        * test_api_execute_license_smart_save_usage_unreported_file
        * test_api_execute_license_smart_trust_idtoken
        * test_api_execute_more_file_count
        * test_api_license_smart_factory_reset
        * test_api_execute_switch_renumber
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_configure_ipv6_dhcp_client_pd_on_interface
        * test_api_unconfigure_interface_span_cost
        * test_api_unconfigure_interface_split_horizon_eigrp
        * test_api_unconfigure_ipv4_dhcp_relay_helper_vrf
        * test_api_unconfigure_port_channel
        * test_api_configure_ip_prefix_list_description
        * test_api_configure_ip_prefix_list_seq
        * test_api_unconfigure_ip_prefix_list_deny_permit
        * test_api_clear_access_list_counters
        * test_api_clear_ip_reflexive_list
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Modified
        * Default local copy_to_device and copy_from_device to HTTPS when no protocol is specified. Configured-server protocols retain precedence; generic local defaults on other operating systems remain SCP.
    * Added the configure command for policy-map type control subscriber <string> for mapping
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_configure_object_list_schema_transfer_for_bulkstat
        * test_api_configure_snmp_server_enable_traps_power_ethernet_group
        * test_api_configure_snmp_server_host_trap
        * test_api_configure_snmp_server_manager
        * test_api_configure_snmp_server_view
        * test_api_disable_ietf_standard_snmp_link_traps
        * test_api_enable_ietf_standard_snmp_link_traps
        * test_api_unconfigure_debug_snmp_packets
        * test_api_unconfigure_logging_snmp_trap
        * test_api_unconfigure_snmp_server_enable_traps_power_ethernet_group
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Refactored the following MPLS API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_configure_administrative_weight
        * test_api_configure_explicit_path
        * test_api_configure_interface_path_selection_metric
        * test_api_configure_ldp_discovery_targeted_hello_accept
        * test_api_configure_member_vfi_on_vlan_configuration
        * test_api_configure_mpls_ldp_sync_under_ospf
        * test_api_configure_mpls_te_nsr
        * test_api_configure_rsvp_gracefull_restart
        * test_api_configure_template_pseudowire
        * test_api_debug_lfd_label_statistics
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_execute_app_hosting_appid
        * test_api_execute_apphosting_cli
        * test_api_execute_change_installed_application_state
        * test_api_execute_guestshell_enable
        * test_api_execute_install_application_bootflash
        * test_api_install_wcs_enable_guestshell
        * test_api_set_stack_mode
        * test_api_hw_module_filesystem_security_lock
        * test_api_hw_module_sub_slot_reload
        * test_api_hw_module_switch_usbflash_security_password
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Core and crashinfo cleanup now deletes source files only after a verified copy succeeds.
    * Default local copy_to_device and copy_from_device transfers to HTTPS when no protocol is specified; configured-server protocols retain precedence.
    * Use temporary local HTTPS certificates without downgrading to HTTP. Devices require a valid clock for certificate validation; explicit HTTP remains available.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_config_smart_authorisation_request
        * test_api_config_smart_save_license_usage
        * test_api_execute_archive_config
        * test_api_execute_clear_ip_igmp_group
        * test_api_execute_clear_ipdhcp_snooping_database_statistics
        * test_api_execute_set_platform_hardware_fed_qos
        * test_api_execute_stack_power
        * test_api_platform_hardware_fed_switch_phy_debug
        * test_api_request_platform_software_trace_rotate_all
        * test_api_show_switch_redirect
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Modified configure_routing_ip_route_vrf
        * Added optional global_next_hop argument
        * ip route vrf {vrf} {ip_address} {mask} {interface} {dest_add} global
    * Modified unconfigure_routing_ip_route_vrf
        * Added optional global_next_hop argument
        * no ip route vrf {vrf} {ip_address} {mask} {interface} {dest_add} global
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_clear_active_punt_ios_cause
        * test_api_clear_ip_arp
        * test_api_clear_platform_qos_dscp_cos_counters_interface
        * test_api_clear_platform_qos_statistics_iif_id
        * test_api_clear_platform_qos_statistics_internal_cpu_policer
        * test_api_execute_clear
        * test_api_platform_software_fed_punt_cpuq_clear
        * test_api_clear_ipv6_mld_group
        * test_api_clear_ipv6_neighbors
        * test_api_clear_ipv6_pim_topology
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_configure_archive_path
        * test_api_configure_boot_system_switch_all_flash
        * test_api_unconfigure_stack_power_mode_redundant
        * test_api_unconfigure_stack_power_switch
        * test_api_unconfigure_stack_power_switch_power_priority
        * test_api_unconfigure_stackpower_stack
        * test_api_unconfigure_stackpower_stack_switch_standalone
        * test_api_unconfigure_time_range
        * test_api_unconfigure_udld_aggressive
        * test_api_unconfigure_udld_message_time
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_clear_ip_mfib_counters
        * test_api_clear_ip_pim_rp_mapping
        * test_api_execute_clear_parser_statistics
        * test_api_execute_clear_redundancy_history
        * test_api_execute_config_confirm
        * test_api_execute_issu_set_rollback_timer
        * test_api_execute_more_file
        * test_api_terminal_no_monitor
        * test_api_hardware_qfp_active_ipsec_data_drop_clear
        * test_api_hardware_qfp_active_statistics_drop_clear
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Modified device_recovery_boot
        * Fixed an IndexError that prevented recovery of IOS XE HA devices.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_execute_monitor_capture_class_map
        * test_api_execute_monitor_capture_clear
        * test_api_execute_monitor_capture_limit_duration
        * test_api_execute_monitor_capture_start_capture_filter
        * test_api_execute_monitor_capture_vlan_in_match_any
        * test_api_execute_set_fnf_debug
        * test_api_execute_set_fnf_verbose
        * test_api_clear_interface_range
        * test_api_clear_ip_dhcp_snooping_binding_on_interface
        * test_api_configure_ip_dhcp_pool_host
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_execute_test_cable_diagnostics_tdr_interface
        * test_api_execute_test_fru_fake_insert
        * test_api_execute_test_idprom_fake_insert
        * test_api_execute_test_idprom_fake_remove
        * test_api_execute_test_platform_hardware_cman
        * test_api_execute_test_platform_hardware_fantray
        * test_api_execute_test_sfp_port_lpn_fake_insert
        * test_api_execute_test_sfp_port_lpn_fake_remove
        * test_api_execute_install_label
        * test_api_execute_platform_virtualization
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Modified config_ip_on_interface
        * Added client_id support for dhcp client-id configuration
    * Modified configure_ospf_networks
        * Added optional arguments for OSPF network configuration
    * Modified configure_global_route_replicate_from_vrf
        * Added ospf_process_id support for OSPF configuration
    * Modified configure_vrf_route_replicate_from_vrf
        * Added ospf_process_id support for OSPF configuration
    * Modified unconfigure_global_route_replicate_from_vrf
        * Added ospf_process_id support for OSPF configuration
    * Modified unconfigure_vrf_route_replicate_from_vrf
        * Added ospf_process_id support for OSPF configuration
    * Modified ``configure_dot1x_cred_profile_secure``
        * Restored ``passwd_type`` support for Type 6 credentials.
    * Modified configure_flow_monitor_cache_entry
        * Add an optional independent active timeout while preserving existing positional arguments and the previous equal-timeout default.
        * Retain the existing timeout argument name and positional order.
        * Allow active_timeout alone without configuring the inactive timer; require at least one timer value.
        * Cover separate timers, active-only configuration, existing positional and keyword calls, zero values, missing timers, and configuration failures.
    * Modified delete_unprotected_files
        * Quote and parse directory paths containing spaces during cleanup.
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_clear_fqdn_database_all
        * test_api_clear_fqdn_packet_stats
        * test_api_execute_clear_platform_software_product_analytics_report
        * test_api_execute_license_smart_sync_all
        * test_api_execute_show_license_boot_level_config
        * test_api_execute_show_license_dev_cert
        * test_api_execute_show_license_rum_id_telemetry
        * test_api_execute_test_license_smart_dev_cert_enable
        * test_api_execute_test_platform_sw_product_analytics_report
        * test_api_execute_test_platform_sw_product_analytics_send
    * Removed the mock_data.yaml files for these tests because they are no longer needed.
    * Added the configure command for netconf-yang feature candidate-datastore
    * Added the unconfigure command for netconf-yang feature candidate-datastore
    * Refactored the following API unit tests to use unittest.mock.Mock instead of mock_device_cli
        * test_api_unconfig_disable_ipv6_routing
        * test_api_configure_switch_provision
        * test_api_unconfigure_rip
        * test_api_execute_udld_tx_drop
        * test_api_execute_clear_dns_statistics
        * test_api_execute_test_ngdns_lookup
        * test_api_execute_clear_console
        * test_api_clear_cdp_table
        * test_api_platform_software_fed_fnf_sw_stats_clear
        * test_api_clear_mka_session
    * Removed the mock_data.yaml files for these tests because they are no longer needed.

* iosxr
    * Modified
        * get_snapshot applies custom filename prefixes and returns False when a local copy fails.

* nxos
    * Modified HA ISSU readiness verification
        * Require a System ready timestamp between the current ISSU start and device clock; fail on timeout before saving the post-ISSU configuration.
        * Allow per-trigger system_ready_timeout and system_ready_interval overrides, defaulting to 180 and 30 seconds.
        * Reject invalid readiness timings before ISSU and accept positive integer strings for timeout and interval settings.
    * Added verify_system_ready
        * Support NX-OS parsers that cannot resolve the filtered readiness command.
        * Verify a System ready log against a pre-trigger device clock, or the current boot for reload callers.
        * Reject invalid polling timings before querying the device and normalize positive integer strings to integers.

* utils
    * Modified
        * Explicit HTTP remains supported. HTTPS requires a valid device clock.
    * Add an optional return_filename result for local copies while preserving existing return values by default.
    * Log the selected FileUtils implementation for named-server copies.
    * Modified copy_to_device and copy_from_device
        * Release proxy relays after successful or failed transfers without overriding the transfer result.
    * Added get_socat_relay_args, get_socat_relay_owner_check and stop_proxy_relay in libs/utils/utils.py
        * Shared helpers for building, verifying and stopping proxy socat relays.
    * copy_from_device
        * Restore the established public positional order of return_result, verify_transfer, and remote_path_is_dir after port; append return_filename after these existing options. Structured results still take precedence over filenames.
    * Modified get_file_size_from_server and get_server_certificate_pem
        * Raise RuntimeError when a proxy relay cannot be started.

* sdk apis
    * Preserved legacy directory inference while adding an option to identify remote directory destinations explicitly.

* ios xe
    * Updated configure_management to accept physical_interface for switchport and media settings and use the management SVI for IP configuration and protocol sources. Legacy switched testbeds remain supported.
    * Updated configure_management_protocols to accept source_interface as the default Layer 3 source for supported protocols. Per-protocol interface overrides take precedence.
    * Updated configure_management_netconf to accept interface and use it for the SSH source.

* sdk
    * Added get_management_interface_settings_from_testbed to resolve the management interface from testbed values and explicit overrides. Platforms can return additional interface settings.
    * Modified free_up_disk_space
        * Use a fresh standby listing for HA space checks and file cleanup.
        * Fail HA space checks unless both active and standby have enough space.

* iosxe, iosxr, nxos, nxos aci, apic
    * Return the filename selected by copy_from_device for local show tech copies when return_filename=True, preserving the default True result.
    * Preserve False when collection or transfer fails.
    * Honor explicit destination filenames and transfer options.

* linux
    * Modified start_socat_relay, socat_relay and stop_socat_relay
        * Prevent relays from retaining proxy terminals.
        * Raise ValueError for an invalid protocol, address, port or PID before running any command.
    * Modified start_socat_relay
        * Return the proxy port and PID as int instead of str.
    * Modified stop_socat_relay
        * Added optional remote_ip, remote_port and protocol to stop the PID only while it still runs that relay.
    * Modified socat_relay
        * Return the proxy port as int instead of str.
        * Return None instead of raising TypeError when the relay cannot be set up.

* sdk/apis/utils
    * Modified copy_to_device and copy_from_device
        * Raise local copy errors instead of returning None and log failures without credentials.


--------------------------------------------------------------------------------
                                      New                                       
--------------------------------------------------------------------------------

* iosxe
    * Added generate_crypto_mldsa_key in iosxe/key/execute
        * Generate labeled ML-DSA keys for parameter sets 44, 65, and 87, with optional exportability and a configurable EXEC timeout.
    * Added configure_pki_mldsa_keypair
        * Bind an ML-DSA key and parameter set to a PKI trustpoint.
        * Validate arguments before device interaction and preserve device errors.
    * Added execute_redundancy_force_switchover_fp
        * redundancy force-switchover fp
    * Added unit test coverage for the new API.
    * Added configure APIs
        * configure_interface_tunnel_mode_gre_ip
        * configure_class_map_type_inspect_protocol
        * unconfigure_class_map_type_inspect_protocol
        * configure_parameter_map_type_regex
        * unconfigure_parameter_map_type_regex
        * configure_static_nat_interface_rule
        * unconfigure_static_nat_interface_rule
    * configure_spanningtree_mst_cost_on_interface
    * Added
        * configure_snmp_mib_flash_cache
            * API to Configure global cli ``snmp mib flash cache`` on device.
        * unconfigure_snmp_mib_flash_cache
            * API to Remove ``snmp mib flash cache`` global configuration, with an optional CLI timeout on device.
    * Added configure_access_list_permit_any_host
        * access-list {acl_id} permit {protocol} any host {host_ip} [{port_operation} {port}] [{flag}]
        * access-list {acl_id} permit {protocol} any any
    * Added unit test coverage for the new API.
    * configure_multicast_statistics_preferred
    * unconfigure_multicast_statistics_preferred
    * platform.execute
        * Add an API to clear generic QFP ALG statistics.
    * pagent.execute
        * Add an API to execute ordered TCPSE command sequences on Pagent devices.
    * running_config.configure
        * Return CLI output and raise SubCommandFailure when copying a file into running-config reports an IOS error.
    * Added reusable APIs for GDOI state and group registration
        * `clear_crypto_gdoi` clears GDOI state and handles the IOS confirmation prompt.
        * `configure_gdoi_registration_interface` configures a KS or GM registration interface.
    * Extended `configure_gdoi_group` so `sa_ipsec_tag=None` leaves the tag configuration unchanged.
    * Added reusable IPv6 neighbor APIs
        * `configure_ipv6_neighbor` and `unconfigure_ipv6_neighbor` add and remove a static neighbor.
    * Added reusable interface address APIs
        * `configure_interface_addresses` and `unconfigure_interface_addresses` manage IPv4 and IPv6 addresses.
    * Extended `configure_subinterface_dot1q_encapsulation` to configure an explicit subinterface number independently of the 802.1Q VLAN ID.
    * Added `configure_static_arp_vrf` and `unconfigure_static_arp_vrf` for static ARP entries in a VRF.
    * Added `configure_isakmp_keyring` and `unconfigure_isakmp_keyring` to manage ISAKMP keyrings with optional VRF context.
    * Added configure_policy_map_type_inspect_protocol and unconfigure_policy_map_type_inspect_protocol for protocol-specific inspection policies.
    * Added configure_policy_map_type_inspect_service_policy and unconfigure_policy_map_type_inspect_service_policy for attaching or detaching protocol-specific policies from inspect classes.
    * Added get_interface_packet_counters to return normalized input/output packet counters, with a Pagent CLI fallback when parsed counters are unavailable.
    * Added unit test coverage for the new APIs.
    * Exit policy-map configuration mode before deleting a protocol-specific inspect policy-map after removing its class-map.
    * cts.configure
        * Added reusable APIs for inline SGT, IKEv2 CTS SGT, VRF enforcement, interface SGT mapping, and legacy role-based ACL configuration with ordered ACEs and permission binding in one configure transaction.
    * nhrp.configure
        * Added APIs to configure IPv4 NHRP server-only and shortcut options.
    * platform.execute
        * Added APIs for terminal no-editing and QFP CTS datapath cache-data.
    * routing.configure
        * Support fully specified IPv4 static routes in a VRF with both an exit interface and next hop, including matching unconfiguration.
    * Added configure_password_encryption_aes
        * Enable AES password encryption without replacing the existing master key.
    * Added configure_radius_group_deadtime
        * Configure group-scoped RADIUS deadtime.
    * Added unconfigure_password_encryption_aes
        * Disable AES password encryption without deleting the existing master key.
    * Added unconfigure_radius_group_deadtime
        * Remove group-scoped RADIUS deadtime without changing the global timer.
    * Added ``configure_bgp_fast_external_fallover`` to enable fast external fallover under a specified BGP autonomous system.
    * Added verified runinfo collection options to health_core and health_crashinfo.
    * Preserve files from each filesystem's first successful scan and retain sources after failed transfers.
    * Report the copied artifact's resolved file path in collection results.
    * Added configure_pki_enforce_common_criteria
        * Enable PKI NDcPPv4.0 Common Criteria enforcement.
    * Added unconfigure_pki_enforce_common_criteria
        * Disable PKI NDcPPv4.0 Common Criteria enforcement.

* iosxr
    * get_snapshot
        * New api for getting snapshot from iosxr devices.

* ios
    * Added configure APIs
        * configure_interface_negotiation
        * configure_load_interval_on_interface
        * unconfigure_interface_ip
        * configure_ip_on_tunnel_interface
            * Configure IPv4 address, tunnel source, and tunnel destination on a tunnel interface.
        * configure_interface_tunnel_mode_gre_ip
        * configure_ip_mtu
        * unconfigure_ip_mtu
        * configure_ospf_networks
        * unconfigure_ospf_on_device
    * Updated static route APIs to support interface-based routes
        * configure_static_route
        * unconfigure_static_route
    * Added a reusable API to disable IP routing.

* linux
    * Added reusable APIs to configure an IPv4 interface, add or delete a route, start SIPp server and client scenarios, and terminate a named process.

* unconfigure_spanning_tree_mst_priority_configuration

* unconfig_switchport_voice_vlan

* ios xe
    * Added reusable APIs to
        * Clear IPv6 ACL counters and CEF tables.
        * Configure extended ACL entries with host-specific source and destination ports and standard access-list entries with optional logging.
        * Configure and remove NAT outside-source ACL-to-pool rules without ``add-route``, remove NAT pools by name, and remove inside-source interface rules with optional ``overload``.
        * Configure platform uRPF loose counters.
    * Added reusable APIs to
        * Configure and unconfigure static channel-group members and port-channel load-balancing.
        * Configure interface tunnel mode and tunnel-protection ranges.
        * Configure interface MAC accounting, QinQ service instances, and service-instance MAC ACLs.
        * Clear IPv4 interface statistics and remove configured IPv6 addresses from an interface.
    * Added reusable APIs to
        * Configure class-map match-any and policy-map class bandwidth and random-detect settings.
        * Configure PLIM QoS interface settings.
        * Configure T1 channel groups on T3 controllers.
    * Added reusable APIs to
        * Configure and remove OTV site settings, unicast or multicast overlays, bridge-domain aging, and delayed-deletion behavior.
        * Configure and remove ISAKMP keyrings, profiles, peers, crypto-map profiles, keepalive settings, and IPsec profiles on tunnel-interface ranges.
        * Clean up flow-MIB state.
    * Added
        * Generic management-service port configuration and restoration APIs
        * NETCONF-YANG SSH port configuration using the Genie status parser
        * Retry-safe endpoint restoration that preserves replacement tunnels
        * Endpoint restoration after a replacement tunnel is disconnected following proxy reconnection

* sdk apis
    * Added opt-in structured results and transfer verification to ``copy_from_device``, including resolved destination and transfer-size details.


