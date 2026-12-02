"""Configuration APIs for Linux hosts."""

import ipaddress
import re

from unicon.core.errors import SubCommandFailure


# Accepts names such as ``ens224``, ``eth0.100``, and ``veth0@if5``; rejects
# whitespace and shell/path separators, for example ``ens 224`` or ``eth0/1``.
_INTERFACE_PATTERN = re.compile(r'^[A-Za-z0-9_.:@-]+$')


def _validate_interface(interface):
    if not isinstance(interface, str) or not _INTERFACE_PATTERN.fullmatch(interface):
        raise ValueError(f"Invalid Linux interface name: {interface!r}")


def configure_linux_interface_ipv4(device, interface, address, netmask, state='up'):
    """Configure an IPv4 address and administrative state on a Linux interface.

    Args:
        device: Connected Linux device.
        interface (str): Interface name.
        address (str): IPv4 address to assign.
        netmask (str): IPv4 netmask.
        state (str): Interface state, either ``up`` or ``down``.

    Returns:
        str: Command output.

    Raises:
        ValueError: If an input parameter is invalid.
        SubCommandFailure: If the interface configuration fails.
    """
    _validate_interface(interface)
    address = str(ipaddress.IPv4Address(address))
    netmask = str(ipaddress.IPv4Network(f'0.0.0.0/{netmask}').netmask)
    if state not in ('up', 'down'):
        raise ValueError("state must be 'up' or 'down'")

    command = f'ifconfig {interface} {address} netmask {netmask} {state}'
    try:
        output = device.execute(command)
    except SubCommandFailure as error:
        raise SubCommandFailure(
            f'Failed to configure IPv4 on Linux interface {interface}: {error}'
        ) from error
    # Examples: ``SIOCSIFADDR: No such device`` and
    # ``ifconfig: interface ens224 not found``.
    if re.search(r'(SIOCSIF|ifconfig:.*(error|failed|not found))', output or '', re.I):
        raise SubCommandFailure(
            f'Failed to configure IPv4 on Linux interface {interface}: {output}'
        )
    return output


def manage_linux_route(device, operation, network, netmask, gateway, interface):
    """Add or delete an IPv4 network route on a Linux host.

    Args:
        device: Connected Linux device.
        operation (str): Route operation, ``add`` or ``delete``.
        network (str): Destination IPv4 network.
        netmask (str): Destination network mask.
        gateway (str): IPv4 next-hop address.
        interface (str): Egress interface name.

    Returns:
        str: Command output.

    Raises:
        ValueError: If the operation or any route parameter is invalid.
        SubCommandFailure: If route installation or deletion fails.
    """
    if operation not in ('add', 'delete'):
        raise ValueError("operation must be 'add' or 'delete'")
    _validate_interface(interface)
    route = ipaddress.IPv4Network(f'{network}/{netmask}', strict=False)
    gateway = str(ipaddress.IPv4Address(gateway))
    action = 'add' if operation == 'add' else 'del'
    command = (
        f'route {action} -net {route.network_address} netmask {route.netmask} '
        f'gw {gateway} dev {interface}'
    )
    try:
        output = device.execute(command)
    except SubCommandFailure as error:
        raise SubCommandFailure(
            f'Failed to {operation} Linux route {route}: {error}'
        ) from error
    # Example duplicate-route output: ``SIOCADDRT: File exists``.
    if operation == 'add' and re.search(r'SIOCADDRT:\s*File exists', output or '', re.I):
        existing = device.execute(f'ip -4 route show {route.with_prefixlen}') or ''
        for entry in existing.splitlines():
            fields = entry.split()
            if not fields or fields[0] != route.with_prefixlen:
                continue
            if ('via' in fields and fields[fields.index('via') + 1] == gateway
                    and 'dev' in fields
                    and fields[fields.index('dev') + 1] == interface):
                return entry
        raise SubCommandFailure(
            f'Cannot add Linux route {route}: a route already exists, but '
            f'the route table does not confirm gateway {gateway} on {interface}. '
            f'Existing route output: {existing}'
        )
    # Examples of command failures: ``RTNETLINK answers: Network is
    # unreachable`` and ``SIOCADDRT: Network is unreachable``.
    if re.search(
        r'(SIOCADDRT|SIOCDELRT|RTNETLINK answers:|route:.*(error|failed))',
        output or '', re.I,
    ):
        raise SubCommandFailure(
            f'Failed to {operation} Linux route {route}: {output}'
        )
    return output
