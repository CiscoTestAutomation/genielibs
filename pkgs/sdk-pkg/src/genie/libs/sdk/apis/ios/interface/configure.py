import logging

# Unicon
from unicon.core.errors import SubCommandFailure

log = logging.getLogger(__name__)


def configure_interfaces_shutdown(device, interfaces):
    """ Shutdown the listed interfaces in the given list on the device

        Args:
            List['string']: Interfaces to shutdown
            device ('obj'): Device object
    """
    config_cmd = []
    for interface in interfaces:
        config_cmd = ["int {interface}".format(interface=interface), "shutdown"]
    try:
        device.configure(config_cmd)
    except SubCommandFailure as e:
        log.error('Failed to shutdown interfaces on device {}: {}'.format(device.name, e))

def configure_interfaces_unshutdown(device, interfaces):
    """ Enable the listed interfaces in the given list on the device

        Args:
            List['string']: Interfaces to enable
            device ('obj'): Device object
    """
    config_cmd = []
    for interface in interfaces:
        config_cmd = ["int {interface}".format(interface=interface), "no shutdown"]
    try:
        device.configure(config_cmd)
    except SubCommandFailure as e:
        log.error('Failed to enable interfaces on device {}: {}'.format(device.name, e))


def configure_interface(device, interface, ip_address=None, mask=None,
                        ipv6_address=None, ipv6_prefix_length=None,
                        mac_address=None, ipv6_enable=False, shutdown=False,
                        dhcp=None, ipv6_autoconfig=None):
    """ Configure interface with optional IPv4/IPv6 address and settings

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name (e.g. 'GigabitEthernet0/0')
            ip_address (`str`, optional): IPv4 address. Defaults to None
            mask (`str`, optional): IPv4 subnet mask. Defaults to None
            ipv6_address (`str`, optional): IPv6 address. Defaults to None
            ipv6_prefix_length (`str`, optional): IPv6 prefix length (e.g. '64'). Defaults to None
            mac_address (`str`, optional): MAC address to set. Defaults to None
            ipv6_enable (`bool`, optional): Enable IPv6 on interface. Defaults to False
            shutdown (`bool`, optional): If False, sends 'no shutdown'. Defaults to False
            dhcp (`str`, optional): If set, sends 'ip address dhcp'. Defaults to None
            ipv6_autoconfig (`str`, optional): If set, sends 'ipv6 address autoconfig'.
                Defaults to None
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [f"interface {interface}"]
    if mac_address:
        cmd.append(f" mac-address {mac_address}")
    if not shutdown:
        cmd.append(" no shutdown")
    if ipv6_enable:
        cmd.append(" ipv6 enable")
    if dhcp:
        cmd.append(f" ip address {dhcp}")
    elif ip_address and mask:
        cmd.append(f" ip address {ip_address} {mask}")
    if ipv6_autoconfig:
        cmd.append(f" ipv6 address {ipv6_autoconfig}")
    elif ipv6_address and ipv6_prefix_length:
        cmd.append(f" ipv6 address {ipv6_address}/{ipv6_prefix_length}")
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure interface {interface}. Error: {e}"
        )


def unconfigure_interface(device, interface, ip_address=None, mask=None,
                          ipv6_address=None, ipv6_prefix_length=None,
                          mac_address=None, ipv6_enable=False, shutdown=True,
                          dhcp=None, ipv6_autoconfig=None):
    """ Unconfigure interface settings

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name (e.g. 'GigabitEthernet0/0')
            ip_address (`str`, optional): IPv4 address to remove. Defaults to None
            mask (`str`, optional): IPv4 subnet mask. Defaults to None
            ipv6_address (`str`, optional): IPv6 address to remove. Defaults to None
            ipv6_prefix_length (`str`, optional): IPv6 prefix length. Defaults to None
            mac_address (`str`, optional): MAC address to remove. Defaults to None
            ipv6_enable (`bool`, optional): Disable IPv6 on interface. Defaults to False
            shutdown (`bool`, optional): If True, sends 'shutdown'. Defaults to True
            dhcp (`str`, optional): If set, sends 'no ip address dhcp'. Defaults to None
            ipv6_autoconfig (`str`, optional): If set, sends 'no ipv6 address autoconfig'.
                Defaults to None
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [f"interface {interface}"]
    if mac_address:
        cmd.append(f" no mac-address {mac_address}")
    if shutdown:
        cmd.append(" shutdown")
    if ipv6_enable:
        cmd.append(" no ipv6 enable")
    if dhcp:
        cmd.append(f" no ip address {dhcp}")
    elif ip_address and mask:
        cmd.append(f" no ip address {ip_address} {mask}")
    if ipv6_autoconfig:
        cmd.append(f" no ipv6 address {ipv6_autoconfig}")
    elif ipv6_address and ipv6_prefix_length:
        cmd.append(f" no ipv6 address {ipv6_address}/{ipv6_prefix_length}")
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure interface {interface}. Error: {e}"
        )


def configure_interface_ipv6_nd(device, interface, ns_interval=None,
                                dad_attempts=None, ipv6_enable=False,
                                keepalive=False, shutdown=False):
    """ Configure interface IPv6 Neighbor Discovery settings

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name (e.g. 'GigabitEthernet0/0')
            ns_interval (`int`, optional): NS interval in milliseconds. Defaults to None
            dad_attempts (`int`, optional): DAD attempts count. Defaults to None
            ipv6_enable (`bool`, optional): Enable IPv6 on interface. Defaults to False
            keepalive (`bool`, optional): If False, sends 'no keepalive'. Defaults to False
            shutdown (`bool`, optional): If False, sends 'no shutdown'. Defaults to False
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [f"interface {interface}"]
    if ipv6_enable:
        cmd.append(" ipv6 enable")
    if ns_interval is not None:
        cmd.append(f" ipv6 nd ns-interval {ns_interval}")
    if dad_attempts is not None:
        cmd.append(f" ipv6 nd dad attempts {dad_attempts}")
    if not shutdown:
        cmd.append(" no shutdown")
    if not keepalive:
        cmd.append(" no keepalive")
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure interface {interface} ipv6 nd. Error: {e}"
        )


def unconfigure_interface_ipv6_nd(device, interface, ns_interval=None,
                                  dad_attempts=None, ipv6_enable=False,
                                  keepalive=True, shutdown=True):
    """ Unconfigure interface IPv6 Neighbor Discovery settings

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name (e.g. 'GigabitEthernet0/0')
            ns_interval (`int`, optional): NS interval to remove. Defaults to None
            dad_attempts (`int`, optional): DAD attempts to remove. Defaults to None
            ipv6_enable (`bool`, optional): Disable IPv6 on interface. Defaults to False
            keepalive (`bool`, optional): If True, restores keepalive. Defaults to True
            shutdown (`bool`, optional): If True, sends 'shutdown'. Defaults to True
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [f"interface {interface}"]
    if ipv6_enable:
        cmd.append(" no ipv6 enable")
    if ns_interval is not None:
        cmd.append(f" no ipv6 nd ns-interval {ns_interval}")
    if dad_attempts is not None:
        cmd.append(f" no ipv6 nd dad attempts {dad_attempts}")
    if shutdown:
        cmd.append(" shutdown")
    if keepalive:
        cmd.append(" keepalive")
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure interface {interface} ipv6 nd. Error: {e}"
        )


def configure_ipv6_dhcp_client_pd_on_interface(device, interface, prefix_name):
    """ Configure IPv6 DHCP client prefix delegation on interface

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name
            prefix_name (`str`): Prefix delegation name
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [
        f"interface {interface}",
        f" ipv6 dhcp client pd {prefix_name}",
    ]
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure ipv6 dhcp client pd on interface {interface}. Error: {e}"
        )


def unconfigure_ipv6_dhcp_client_pd_on_interface(device, interface, prefix_name):
    """ Unconfigure IPv6 DHCP client prefix delegation on interface

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name
            prefix_name (`str`): Prefix delegation name
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [
        f"interface {interface}",
        f" no ipv6 dhcp client pd {prefix_name}",
    ]
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure ipv6 dhcp client pd on interface {interface}. Error: {e}"
        )


def configure_ip_routing(device):
    """ Enable IP Routing

        Args:
            device (`obj`): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    log.debug("Configuring ip routing")
    try:
        device.configure("ip routing")
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure ip routing. Error: {e}"
        )


def configure_pppoe_enable_interface(device, interface, name,
                                     dial_pool_num=None,
                                     ppp_max_payload=None):
    """Configure pppoe enable group on interface.

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name
            name (`str`): pppoe/bba group name
            dial_pool_num (`str`, optional): dial-pool number.
                Defaults to None
            ppp_max_payload (`str`, optional): ppp-max-payload value.
                Defaults to None
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cli = [
        f"interface {interface}",
        f"pppoe enable group {name}",
    ]
    if dial_pool_num:
        cli.append(f"pppoe-client dial-pool-number {dial_pool_num}")
    if ppp_max_payload:
        cli.append(f"pppoe-client ppp-max-payload {ppp_max_payload}")

    try:
        device.configure(cli)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure pppoe group on device. Error:\n{e}"
        )


def unconfigure_pppoe_enable_interface(device, interface, name,
                                       dial_pool_num=None,
                                       ppp_max_payload=None):
    """Unconfigure pppoe enable group on interface.

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name
            name (`str`): pppoe/bba group name
            dial_pool_num (`str`, optional): dial-pool number.
                Defaults to None
            ppp_max_payload (`str`, optional): ppp-max-payload value.
                Defaults to None
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cli = [
        f"interface {interface}",
        f"no pppoe enable group {name}",
    ]
    if dial_pool_num:
        cli.append(f"no pppoe-client dial-pool-number {dial_pool_num}")
    if ppp_max_payload:
        cli.append(f"no pppoe-client ppp-max-payload {ppp_max_payload}")

    try:
        device.configure(cli)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not unconfigure pppoe group on device. Error:\n{e}"
        )


def remove_virtual_interface(device, interfaces):
    """ Remove virtual interface created (e.g. Loopback)

        Args:
            device ('obj'): device to use
            interfaces ('str' or 'list'): Interface or list of interfaces to be removed

        Returns:
            None

        Raises:
            SubCommandFailure
    """
    if isinstance(interfaces, str):
        interfaces = [interfaces]

    for interface in interfaces:
        cmd = f"no interface {interface}"
        try:
            device.configure(cmd)
        except SubCommandFailure as e:
            raise SubCommandFailure(
                f"Could not remove interface {interface}. Error:\n{e}"
            )


def shut_interface(device, interface):
    """ Shut interface

        Args:
            device ('obj'): Device object
            interface ('str'): Interface name

        Returns:
            None

        Raises:
            SubCommandFailure
    """
    try:
        device.configure(
            [f"interface {interface}", "shutdown"]
        )
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not shut interface {interface} on device "
            f"{device.name}. Error:\n{e}"
        )


def unshut_interface(device, interface):
    """ Unshut interface

        Args:
            device ('obj'): Device object
            interface ('str'): Interface name

        Returns:
            None

        Raises:
            SubCommandFailure
    """
    try:
        device.configure(
            [f"interface {interface}", "no shutdown"]
        )
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not unshut interface {interface} on device "
            f"{device.name}. Error:\n{e}"
        )


def configure_interface_negotiation(device, interface):
    """Enable automatic speed and duplex negotiation on an interface.

    Args:
        device (obj): Device to configure.
        interface (str): Interface on which to enable negotiation.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure(["interface {}".format(interface), " negotiation auto"])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure negotiation auto on {}. Error:\n{}".format(interface, e))


def configure_load_interval_on_interface(device, interface, interval):
    """Set the load-statistics interval on an interface.

    Args:
        device (obj): Device to configure.
        interface (str): Interface on which to set the interval.
        interval (int): Load-statistics interval in seconds.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure(["interface {}".format(interface),
                          " load-interval {}".format(interval)])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure load interval on {}. Error:\n{}".format(interface, e))


def unconfigure_interface_ip(device, interface):
    """Remove the IPv4 address from an interface without shutting it down.

    Args:
        device (obj): Device to configure.
        interface (str): Interface from which to remove the IPv4 address.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure(["interface {}".format(interface), " no ip address"])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not unconfigure IPv4 address on {}. Error:\n{}".format(interface, e))


def configure_interface_tunnel_mode_gre_ip(device, tunnel_name):
    """Set a tunnel interface to GRE over IP mode.

    Args:
        device (obj): Device to configure.
        tunnel_name (str): Tunnel interface name.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure(["interface {}".format(tunnel_name), " tunnel mode gre ip"])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not set GRE over IP mode on {}. Error:\n{}".format(tunnel_name, e))


def configure_ip_mtu(device, intf, mtu):
    """Configure the IPv4 MTU on an interface.

    Args:
        device (obj): Device to configure.
        intf (str): Interface on which to configure the MTU.
        mtu (int): IPv4 MTU in bytes.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure(["interface {}".format(intf), " ip mtu {}".format(mtu)])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure IP MTU on {}. Error:\n{}".format(intf, e))


def unconfigure_ip_mtu(device, intf, mtu):
    """Remove an explicitly configured IPv4 MTU from an interface.

    Args:
        device (obj): Device to configure.
        intf (str): Interface from which to remove the MTU.
        mtu (int): IPv4 MTU value to remove, in bytes.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure(["interface {}".format(intf), " no ip mtu {}".format(mtu)])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not remove IP MTU from {}. Error:\n{}".format(intf, e))


def configure_ip_on_tunnel_interface(device, interface, ip_address=None, mask=None,
                                     tunnel_source=None, tunnel_destination=None):
    """Configure IPv4 address and endpoints on a point-to-point tunnel interface.

    Args:
        device (obj): Device to configure.
        interface (str): Tunnel interface name.
        ip_address (str, optional): IPv4 address for the tunnel. Defaults to None.
        mask (str, optional): IPv4 subnet mask. Defaults to None.
        tunnel_source (str, optional): Tunnel source interface or address. Defaults to None.
        tunnel_destination (str, optional): Tunnel destination IPv4 address. Defaults to None.

    Returns:
        None

    Raises:
        ValueError: If only one of ip_address or mask is provided.
        SubCommandFailure: If the configuration fails.
    """
    if bool(ip_address) != bool(mask):
        raise ValueError("ip_address and mask must be provided together")

    configs = ["interface {}".format(interface)]
    if ip_address and mask:
        configs.append(" ip address {} {}".format(ip_address, mask))
    if tunnel_source:
        configs.append(" tunnel source {}".format(tunnel_source))
    if tunnel_destination:
        configs.append(" tunnel destination {}".format(tunnel_destination))

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure tunnel interface {}. Error: {}".format(
                interface, e))
