import re
import uuid
import atexit
import logging
import ipaddress
import tempfile
import time
import string
import random
from dataclasses import dataclass, field
from contextlib import contextmanager
from collections.abc import Mapping
from unicon.eal.dialogs import Statement, Dialog
from genie.utils.timeout import Timeout
from unicon.core.errors import SubCommandFailure
from pyats.utils.secret_strings import to_plaintext
from pyats.topology import loader

log = logging.getLogger(__name__)


class ManagementPortError(RuntimeError):
    """Raised when a management-service port operation cannot complete."""

    def __init__(self, message, operation_error=None, rollback_errors=None):
        super().__init__(message)
        self.operation_error = operation_error
        self.rollback_errors = list(rollback_errors or [])


@dataclass
class ManagementPortState:
    """Snapshot and result of an IOS XE management-port transaction.

    ``service_port`` is the verified listener port on the device.
    ``effective_port`` is the port a client should use to reach that listener.
    Endpoint snapshots and resource ownership records are opaque to callers.
    """

    service: str
    requested_port: int
    service_port: int
    effective_port: int
    abstraction: dict
    original_service_state: dict = field(default_factory=dict)
    endpoint_state: object = None
    owned_resources: list = field(default_factory=list)
    _restored: bool = field(default=False, repr=False, compare=False)

    @property
    def restored(self):
        """Whether this transaction has already been restored."""
        return self._restored


def _validate_management_port(port):
    """Return ``port`` as an integer after validating the TCP port range.

    Args:
        port (int or str): TCP port number, from 1 through 65535. Decimal
            strings are converted to integers.

    Returns:
        int: Validated TCP port number.

    Raises:
        ValueError: If ``port`` is not an integer in the valid TCP range.
    """
    if isinstance(port, bool):
        raise ValueError("port must be an integer from 1 through 65535")
    if isinstance(port, int):
        pass
    elif isinstance(port, str) and port.isdecimal():
        port = int(port)
    else:
        raise ValueError("port must be an integer from 1 through 65535")
    if not 1 <= port <= 65535:
        raise ValueError("port must be an integer from 1 through 65535")
    return port


def configure_management_credentials(device, credentials='default', username=None, password=None):
    ''' Configure management credentials.

    Configures aaa new model with login and exec default to local authentication.
    Adds username and password based on the credentials specified in the testbed.

    Args:
        device ('obj'): device object
        credentials ('str'): name of the credentials from the testbed. Default: 'default'
        username ('str'): username to configure, overrides username from credentials
        password ('str'): password to configure, overrides password from credentials
    '''
    try:
        creds = device.credentials
    except AttributeError:
        creds = {}

    username = username or creds.get(credentials, {}).get('username')
    password = password or to_plaintext(creds.get(credentials, {}).get('password', ''))

    config = []
    if username and password:
        config.extend([
            'aaa new-model',
            'aaa authentication login default local',
            'aaa authorization exec default local',
            f'no username {username} password',
            f'username {username} secret {password}',
            f'username {username} privilege 15'
        ])

    configure_dialog = Dialog([
        Statement(
            pattern=r".*[C|c]ontinue\?\s*\[confirm\]\s*$",
            action='sendline()',
            loop_continue=True,
            continue_timer=False,
        ),
    ])

    if config:
        device.configure(config, reply=configure_dialog)


def configure_management_vrf(device, vrf=None, protocols=None):
    ''' Configure management VRF on the device if it does not exist.

    Executes 'show vrf' to check if the VRF exits, if it does not exist,
    configures the VRF. Configures both ipv4 and ipv6 protocols by default.

    Args:
        device ('obj'): device object
        vrf ('str'): VRF name
        protocols ('list'): List of protocols, default: ['ipv4', 'ipv6']

    Returns:
        None

    '''

    management = getattr(device, 'management', {})

    vrf = vrf or management.get('vrf')

    if not vrf:
        return

    protocols = protocols or ['ipv4', 'ipv6']

    try:
        vrfs = device.parse('show vrf')
    except Exception:
        vrfs = {}

    vrf_config = []

    if vrf not in vrfs.get('vrf', {}):
        vrf_config.append(f'vrf definition {vrf}')

    for p in protocols:
        if p not in vrfs.get('vrf', {}).get(vrf, {}).get('protocols', []):
            if not vrf_config:
                vrf_config.append(f'vrf definition {vrf}')
            vrf_config.extend([
                f'address-family {p}',
                'exit-address-family'
            ])

    if vrf_config:
        device.configure(vrf_config)


def configure_management_ip(device,
                            address=None,
                            interface=None,
                            vrf=None,
                            no_switchport=False,
                            dhcp_timeout=30,
                            fallback_to_management_vrf=True):
    '''
    Configure management ip on the device.

    Args:
        device ('obj'):  device object
        address ('dict'):  Address(es) to configure on the device (syntax: address/mask) (optional)
             ipv4 ('str') or ('list'): ipv4 address
             ipv6 ('str') or ('list'): ipv6 address
        interface ('str'): management interface (optional)
        vrf ('str'): interface VRF (optional)
        no_switchport ('bool'): default as False
        dhcp_timeout ('int'): DHCP timeout in seconds (default: 30)
        fallback_to_management_vrf ('bool'): Use the VRF from the device
            management configuration when ``vrf`` is not provided. Defaults
            to True.

    Returns:
        None

    Examples:

        # Configure IP on interface
        device.api.configure_management_ip(interface='GigabitEthernet0', address={'ipv4': '1.1.1.1/24'})

        # Use config details from device in testbed
        #
        # R1:
        #   management:
        #     interface: GigabitEthernet0
        #     address:
        #        ipv4: '1.1.1.1/24'
        #        ipv6: '2001::123/64'

        # api picks up ip from testbed
        device.api.configure_management_ip()

        # IPv6 management address in a VRF
        device.api.configure_management_ip(interface='GigabitEthernet0', address={'ipv6': '2001::123/64'}, vrf='Mgmt-vrf')

        # Multiple addresses
        device.api.configure_management_ip(interface='GigabitEthernet0', address={'ipv4': ['1.1.1.1/24'], 'ipv6': ['2001::123/64']})

        # The api also supports the ipv4/ipv6 dhcp and ipv6/autoconfig.
        # Use config details from device in testbed
        # Example 1: (ipv4/ipv6 dhcp)
        # R1:
        #   management:
        #     interface: GigabitEthernet0
        #     address:
        #        ipv4: 'ipv4/dhcp'
        #        ipv6: 'ipv6/dhcp'
        #
        # Example 2: (ipv6 autoconfig)
        # R1:
        #   management:
        #     interface: GigabitEthernet0
        #     address:
        #        ipv6: 'ipv6/autoconfig'

        # api picks up ip from testbed
        device.api.configure_management_ip()
    '''

    management = getattr(device, 'management', {})

    address_dict = address or management.get('address')
    address = []

    # To process ipv4 and ipv6 address
    if address_dict:

        ipv4 = address_dict.get('ipv4')
        if ipv4 and not isinstance(ipv4, list):
            ipv4 = [ipv4]
            address += ipv4
        elif ipv4:
            address += ipv4

        ipv6 = address_dict.get('ipv6')
        if ipv6 and not isinstance(ipv6, list):
            ipv6 = [ipv6]
            address += ipv6
        elif ipv6:
            address += ipv6

    interface = interface or management.get('interface')
    if not vrf and fallback_to_management_vrf:
        vrf = management.get('vrf')

    if vrf:
        device.api.configure_management_vrf(vrf)

    if interface:
        interface_config = [f'interface {interface}']
        if no_switchport:
            interface_config.append('no switchport')
        if vrf:
            interface_config.append(f'vrf forwarding {vrf}')
    else:
        interface_config = []

    wait_ipv4_dhcp = False

    if interface and address:
        seq = 0
        for addr in address:

            if addr == 'ipv4/dhcp':
                interface_config.append('ip address dhcp')
                wait_ipv4_dhcp = True
                continue
            elif addr == 'ipv6/dhcp':
                interface_config.append('ipv6 address dhcp')
                continue
            elif addr == 'ipv6/autoconfig':
                interface_config.append('ipv6 address autoconfig')
                interface_config.append('ipv6 enable')
                continue

            ip_address = ipaddress.ip_interface(addr)

            if isinstance(ip_address, ipaddress.IPv6Interface):
                interface_config.append(f'ipv6 address {ip_address}')
                interface_config.append('ipv6 enable')
            else:
                seq += 1
                if seq > 1:
                    interface_config.append(f'ip address {ip_address.ip} {ip_address.netmask} secondary')
                else:
                    interface_config.append(f'ip address {ip_address.ip} {ip_address.netmask}')

    if interface_config:
        interface_config.append('no shutdown')
        device.configure(interface_config)

        if wait_ipv4_dhcp:
            timeout = Timeout(dhcp_timeout, 10)
            while timeout.iterate():
                interface_info = device.parse(f'show ip interface {interface}')
                if interface_info.q.contains('dhcp_negotiated'):
                    timeout.sleep()
                else:
                    assigned_ip = interface_info.q.get_values('ipv4')[0]
                    log.info(f'IP address assigned via DHCP: {assigned_ip}')
                    break
            else:
                log.error('No IP address was assigned via DHCP')


def configure_management_gateway(device,
                                 gateway=None,
                                 vrf=None):

    '''
    Configure management gateway on the device.

    Args:
        device ('obj'):  device object
        gateway: (dict, optional) Gateway address(es) for default route
             ipv4 ('str') or ('list'): ipv4 gateway address
             ipv6 ('str') or ('list'): ipv6 gateway address
        vrf ('str'): interface VRF (optional)

    Returns:
        None

    Examples:

        # Use config details from device in testbed
        #
        # R1:
        #   management:
        #     interface: GigabitEthernet0
        #     address:
        #        ipv4: '1.1.1.1/24'
        #        ipv6: '2001::123/64'
        #     gateway:
        #        ipv4: '1.1.1.1'
        #        ipv6: '2001::123/64'


        # Address and gateway
        device.api.configure_management_gateway(gateway={'ipv4': '1.1.1.254'})
    '''

    management = getattr(device, 'management', {})

    gateway_dict = gateway or management.get('gateway')
    gateway = []

    # To process ipv4 and ipv6 address
    if gateway_dict:

        ipv4 = gateway_dict.get('ipv4')
        if ipv4 and not isinstance(ipv4, list):
            ipv4 = [ipv4]
            gateway += ipv4
        elif ipv4:
            gateway += ipv4

        ipv6 = gateway_dict.get('ipv6')
        if ipv6 and not isinstance(ipv6, list):
            ipv6 = [ipv6]
            gateway += ipv6
        elif ipv6:
            gateway +=ipv6

    if gateway:
        # capture existing default routes for IPv4
        if vrf:
            default_route_show_cmd = f'show running-config | include ip route vrf {vrf} 0.0.0.0 0.0.0.0'
        else:
            default_route_show_cmd = 'show running-config | include ip route 0.0.0.0 0.0.0.0'
        existing_config = device.execute(default_route_show_cmd).splitlines()

        if not isinstance(gateway, list):
            gateway = [gateway]
        default_route_config = []
        for gw in gateway:
            gateway_address = ipaddress.ip_address(gw)
            if isinstance(gateway_address, ipaddress.IPv6Address):
                default_route_cmd = f'ipv6 route'
                if vrf:
                    default_route_cmd += f' vrf {vrf}'
                default_route_cmd += f' ::/0 {gw}'
            else:
                default_route_cmd = f'ip route'
                if vrf:
                    default_route_cmd += f' vrf {vrf}'
                default_route_cmd += f' 0.0.0.0 0.0.0.0 {gw}'

            if default_route_cmd in existing_config:
                existing_config.remove(default_route_cmd)
            else:
                default_route_config.append(default_route_cmd)

        if existing_config:
            remove_existing_config = [f'no {line}' for line in existing_config]
            device.configure(remove_existing_config)

        if default_route_config:
            device.configure(default_route_config)


def configure_management_routes(device,
                                routes=None,
                                vrf=None):
    '''
    Configure management routes on the device.

    Args:
        device ('obj'):  device object
        routes: ('dict', optional)
             ipv4 (list of 'dict'): ipv4 routes
                - subnet: (str) subnet including mask
                  next_hop: (str) next_hop for this subnet
             ipv6 (list of 'dict'): ipv6 routes
                - subnet: (str) subnet including mask
                  next_hop: (str) next_hop for this subnet
        vrf ('str'): interface VRF (optional)

    Returns:
        None

    Examples:
        # Routes
        device.api.configure_management(routes={
        'ipv4': [{
            'subnet': '192.168.1.0 255.255.255.0',
            'next_hop': '172.16.1.1'
        }],
         'ipv6': [{
            'subnet': '2001::123/64',
            'next_hop': '2002::123/64'
        }]
        })
    '''

    management = getattr(device, 'management', {})

    routes_dict = routes or management.get('routes')
    if routes_dict is None:
        return

    route_cmds = []
    for address_family, protocol in (('ipv4', 'ip'), ('ipv6', 'ipv6')):
        routes = routes_dict.get(address_family, [])
        if not isinstance(routes, list):
            routes = [routes]

        for route in routes:
            subnet = route.get('subnet')
            next_hop = route.get('next_hop')
            if subnet and next_hop:
                if vrf:
                    cmd = f'{protocol} route vrf {vrf} {subnet} {next_hop}'
                else:
                    cmd = f'{protocol} route {subnet} {next_hop}'
                route_cmds.append(cmd)

    if route_cmds:
        device.configure(route_cmds)


def configure_management_tftp(device,
                              source_interface=None):
    '''
    Configure device for management via tftp.

    Args:
        device ('obj'):  device object
        source_interface ('str'): management interface (optional)

    Returns:
        None
    '''

    management = getattr(device, 'management', {})

    source_interface = source_interface or management.get('interface')

    tftp_config = []

    if source_interface:
        tftp_config.append(f'ip tftp source-interface {source_interface}')

    if tftp_config:
        device.configure(tftp_config)


def configure_management_ntp(device, server_name=None, source_interface=None,
                             vrf=None):
    '''
    Configure device for time synchronization via ntp.

    Args:
        device ('obj'):  device object
        server_name ('str'): name of the server in the testbed, default: 'ntp'
        source_interface ('str'): management interface (optional)
        vrf ('str'): management VRF (optional)

    Returns:
        None
    '''
    server_name = server_name or 'ntp'
    ntp_server = device.testbed.servers.get(server_name, {})
    ntp_address = ntp_server.get('address')
    if not ntp_address:
        log.warning('No NTP server address found, skipping NTP configuration.')
        return

    ntp_config = [f'ntp server {ntp_address}']

    management = getattr(device, 'management', {})

    source_interface = source_interface or management.get('interface')
    vrf = vrf or management.get('vrf')

    if vrf:
        ntp_config[0] = f'ntp server vrf {vrf} {ntp_address}'

    if source_interface:
        ntp_config.append(f'ntp source {source_interface}')

    return device.configure(ntp_config)


def configure_management_http(device,
                              source_interface=None):

    '''
    Configure device for management via http.

    Args:
        device ('obj'):  device object
        source_interface ('str'): management interface (optional)

    Returns:
        None
    '''

    management = getattr(device, 'management', {})

    source_interface = source_interface or management.get('interface')

    http_config = []

    if source_interface:
        http_config.append(f'ip http client source-interface {source_interface}')

    if http_config:
        device.configure(http_config)


def configure_management_ssh(device,
                             credentials='default',
                             username=None,
                             password=None,
                             domain_name='cisco.com',
                             interface=None,
                             timeout=480):
    '''
    Configure device for management via ssh.

    Args:
        device ('obj'):  device object
        credentials ('str'): credentials to authenticate
        username ('str', optional): username to ssh
        password ('str', optional): password to ssh
        domain_name ('str'): domain name to ssh
        interface: (str) Management interface to use
        timeout ('int', optional): timeout for rsa key generation. Default: 480 seconds

    Returns:
        None
    '''
    management = getattr(device, 'management', {})

    ssh_config = []

    device.api.configure_management_credentials(credentials,
        username=username, password=password)

    if domain_name:
        ssh_config.append(f'ip domain name {domain_name}')

    interface = interface or management.get('interface')

    if interface:
        ssh_config.append(f'ip ssh source-interface {interface}')

    ssh_config.extend([
        'crypto key generate rsa',
    ])

    dialog = Dialog([
        [r'How many bits in the modulus \[\d+\]:\s*$', 'sendline(4096)', None, True, False],
        [r'Do you really want to replace them\? \[yes/no\]:\s*$', 'sendline(yes)', None, True, False]
        ])

    device.configure(ssh_config, reply=dialog, timeout=timeout)

    device.api.configure_management_vty_lines(
        authentication='default',
        transport='ssh')


def configure_management_telnet(device,
                                credentials='default',
                                username=None,
                                password=None):
    '''
    Configure device for management via telnet.

    Args:
        device ('obj'):  device object
        credentials ('str'): credentials to authenticate
        username ('str', optional): username to ssh
        password ('str', optional): password to ssh

    Returns:
        None
    '''
    device.api.configure_management_credentials(credentials,
        username=username, password=password)

    device.api.configure_management_vty_lines(
        authentication='default',
        transport='telnet')


def configure_management_vty_lines(device,
                                   authentication=None,
                                   transport=None, stackable=True):
    '''
    Configure device for management via vty lines.

    Args:
        device ('obj'):  device object
        authentication ('str'): authentication details
        transport ('str'): transport details
        stackable ('bool'): stackable set as True if device is stack else False

    Returns:
        None
    '''
    transports = []
    if transport:
        transports.append(transport)

    vty_config = []

    output = device.execute('show running-config | section line vty')

    # get all virtual terminal lines
    lines = re.findall(r'line vty (\d+) (\d+)', output)
    lines_start = lines[0][0]
    lines_end = lines[-1][1]
    vty_config.append(f'line vty {lines_start} {lines_end}')

    try:
        creds = device.credentials
    except AttributeError:
        creds = {}

    username = creds.get(authentication, {}).get('username')
    password = to_plaintext(creds.get(authentication, {}).get('password', ''))

    if stackable:
        if username and password and f'login authentication {authentication}' not in output:
            vty_config.append(f'login authentication {authentication}')
    else:
        if username and password and f'login local' not in output:
            vty_config.append(f'login local')

    # find all transports
    all_transports = re.findall(r'transport input (.*)', output)
    for t in all_transports:
        transports.extend(t.strip().split(' '))
    # remove duplicates and ignore "all" and "none"
    transports = sorted([t for t in set(transports) if t.lower() not in ['all', 'none']], reverse=True)

    transport_config = 'transport input {}'.format(' '.join(transports))
    vty_config.append(transport_config)

    device.configure(vty_config)


def configure_management_netconf(device,
                                 credentials='default',
                                 username=None,
                                 password=None,
                                 domain_name='cisco.com',
                                 interface=None):
    '''
    Configure device for management via netconf.

    Args:
        device ('obj'):  device object
        credentials ('str'): credentials to authenticate
        username ('str'): username to ssh
        password ('str'): password to ssh
        domain_name ('str'): domain name to do netconf
        interface ('str', optional): Management source interface

    Returns:
        None
    '''
    device.api.configure_management_ssh(
        credentials=credentials,
        username=username,
        password=password,
        domain_name=domain_name,
        interface=interface)

    netconf_config = ['netconf-yang']
    device.configure(netconf_config)


def _get_netconf_management_port_state(device):
    """Return validated NETCONF-YANG status from the Genie parser."""
    try:
        parsed = device.parse('show netconf-yang status')
    except Exception as exc:
        raise ManagementPortError(
            "Could not parse 'show netconf-yang status' on {}: {}".format(
                getattr(device, 'name', device), exc
            )
        ) from exc

    if not isinstance(parsed, Mapping):
        raise ManagementPortError(
            "Parser returned no NETCONF-YANG status for {}".format(
                getattr(device, 'name', device)
            )
        )
    status = str(parsed.get('status', '')).strip().lower()
    if status != 'enabled':
        raise ManagementPortError(
            "NETCONF-YANG is not enabled on {} (parsed status={!r})".format(
                getattr(device, 'name', device), parsed.get('status')
            )
        )
    try:
        ssh_port = int(parsed['ssh_port'])
    except (KeyError, TypeError, ValueError):
        raise ManagementPortError(
            "Parser did not return a valid NETCONF-YANG ssh_port on {}: "
            "{!r}".format(
                getattr(device, 'name', device), parsed.get('ssh_port')
            )
        )
    if not 1 <= ssh_port <= 65535:
        raise ManagementPortError(
            "Parser returned an invalid NETCONF-YANG ssh_port on {}: {}".format(
                getattr(device, 'name', device), ssh_port
            )
        )
    return {'status': status, 'ssh_port': ssh_port}


def _connection_value(connection, key, default=None):
    """Read a connection value from mapping or attribute-style data."""
    if isinstance(connection, Mapping):
        return connection.get(key, default)
    return getattr(connection, key, default)


def _set_connection_value(connection, key, value):
    """Set a connection value on mapping or attribute-style data."""
    if isinstance(connection, Mapping):
        connection[key] = value
    else:
        setattr(connection, key, value)


def _delete_connection_value(connection, key):
    """Delete a connection value when present."""
    if isinstance(connection, Mapping):
        connection.pop(key, None)
    elif hasattr(connection, key):
        delattr(connection, key)


def _snapshot_netconf_endpoint(connection):
    """Capture the mutable NETCONF endpoint and per-connection tunnel data."""
    tunnel = _connection_value(connection, 'sshtunnel')
    return {
        'connection': connection,
        'port_present': (
            'port' in connection if isinstance(connection, Mapping)
            else hasattr(connection, 'port')
        ),
        'port': _connection_value(connection, 'port'),
        'tunnel_present': (
            'sshtunnel' in connection if isinstance(connection, Mapping)
            else hasattr(connection, 'sshtunnel')
        ),
        'tunnel': dict(tunnel) if isinstance(tunnel, Mapping) else tunnel,
        'lease': None,
        'released_leases': set(),
        'restored': False,
    }


def _has_ssh_tunnel(device, connection):
    """Return whether this NETCONF connection is configured for tunneling."""
    tunnel = _connection_value(connection, 'sshtunnel')
    if _connection_value(tunnel, 'host'):
        return True
    connections = getattr(device, 'connections', None)
    defaults = _connection_value(connections, 'defaults', {})
    default_tunnel = _connection_value(defaults, 'sshtunnel')
    return bool(_connection_value(default_tunnel, 'host'))


def _prepare_netconf_endpoint(device, connection, endpoint_state, port):
    """Update the client endpoint and acquire its configured SSH tunnel."""
    _set_connection_value(connection, 'port', port)
    if not _has_ssh_tunnel(device, connection):
        return []

    target_address = (
        _connection_value(connection, 'ip')
        or _connection_value(connection, 'host')
    )
    if not target_address:
        raise ManagementPortError(
            'NETCONF SSH tunnel requires an ip or host endpoint'
        )

    try:
        from unicon.sshutils import sshtunnel

        lease = sshtunnel.auto_tunnel_add(
            device,
            'netconf',
            target_address=str(target_address),
            target_port=port,
            return_lease=True,
        )
    except Exception as exc:
        raise ManagementPortError(
            'Could not prepare NETCONF SSH tunnel to {}:{}: {}'.format(
                target_address, port, exc
            ),
            operation_error=exc,
        ) from exc

    if lease is None:
        raise ManagementPortError(
            'Unicon did not return a NETCONF SSH tunnel lease for {}:{}'
            .format(target_address, port)
        )

    endpoint_state['lease'] = lease
    endpoint_state['client_endpoint'] = {
        'host': lease.bind_address,
        'port': lease.port,
    }
    return [lease] if lease.created else []


def _restore_netconf_endpoint(device, endpoint_state, owned_resources):
    """Restore the NETCONF endpoint and release tunnels owned by this API."""
    if (not isinstance(endpoint_state, Mapping)
            or endpoint_state.get('restored')):
        return

    errors = []
    # Keep release progress on the transaction snapshot. Restoration can
    # fail after a release succeeds, and a later retry must not release the
    # same forwarding twice.
    released_leases = endpoint_state.setdefault('released_leases', set())
    for lease in reversed(owned_resources or []):
        lease_id = id(lease)
        if lease_id in released_leases:
            continue
        try:
            from unicon.sshutils import sshtunnel

            released = sshtunnel.auto_tunnel_release(
                device, lease, missing_ok=True
            )
            if released:
                released_leases.add(lease_id)
            else:
                errors.append(RuntimeError(
                    'Unicon could not confirm release of NETCONF SSH tunnel '
                    '{}:{} via {}'.format(
                        lease.bind_address, lease.port, lease.proxy_host
                    )
                ))
        except Exception as exc:
            errors.append(exc)

    if errors:
        raise ManagementPortError(
            'Could not release NETCONF SSH tunnel: {}'.format(
                '; '.join(str(error) for error in errors)
            ),
            rollback_errors=errors,
        )

    connection = endpoint_state['connection']
    lease = endpoint_state.get('lease')
    if lease is not None and lease.created:
        tunnel = _connection_value(connection, 'sshtunnel', {})
        forwarding_id = _connection_value(tunnel, 'forwarding_id')
        owned_id = getattr(lease, 'forwarding_id', None)
        # Unicon can confirm that the old lease is gone after a proxy
        # reconnect even when a subsequent consumer replaced the metadata.
        # Restore over that replacement only after its owner disconnected it.
        if (_connection_value(tunnel, 'connected', False)
                and (owned_id is None or forwarding_id != owned_id)):
            raise ManagementPortError(
                'NETCONF SSH tunnel ownership changed during restore; '
                'refusing to overwrite another forwarding'
            )

    if endpoint_state['port_present']:
        _set_connection_value(connection, 'port', endpoint_state['port'])
    else:
        _delete_connection_value(connection, 'port')

    # Unicon stores runtime tunnel details on this connection. Restore the
    # previous block only when this API created the tunnel; reused tunnels
    # belong to another consumer and must remain untouched.
    if (lease is not None and lease.created
            and id(lease) in released_leases):
        if endpoint_state['tunnel_present']:
            _set_connection_value(
                connection, 'sshtunnel', endpoint_state['tunnel']
            )
        else:
            _delete_connection_value(connection, 'sshtunnel')

    # A later listener/QMP failure may cause this transaction to be retried.
    # Do not reapply this snapshot over a subsequently acquired tunnel.
    endpoint_state['restored'] = True


def _configure_iosxe_netconf_management_port(
        device, service, port, connection, prepare_endpoint=True):
    """Configure the IOS XE listener and optionally prepare its endpoint.

    Args:
        device (object): pyATS device running IOS XE.
        service (str): Management service being configured.
        port (int): Requested listener port.
        connection (object): pyATS connection block for the service.
        prepare_endpoint (bool): Whether to update the client endpoint and
            acquire its SSH tunnel after the listener is verified. Defaults
            to True. Backends that resolve a forwarded endpoint separately
            can defer endpoint preparation until that port is known.

    Returns:
        dict: Verified listener state, endpoint snapshot, and any owned
            endpoint resources.

    Raises:
        ManagementPortError: If configuring or verifying the listener or
            preparing the requested endpoint fails.
    """
    original = _get_netconf_management_port_state(device)
    endpoint_state = _snapshot_netconf_endpoint(connection)
    change_attempted = False
    owned_resources = []
    try:
        if original['ssh_port'] != port:
            change_attempted = True
            device.configure('netconf-yang ssh port {}'.format(port))
        observed = _get_netconf_management_port_state(device)
        if observed['ssh_port'] != port:
            raise ManagementPortError(
                "IOS XE reported NETCONF-YANG ssh_port {} after requesting "
                "{} on {}".format(
                    observed['ssh_port'], port, getattr(device, 'name', device)
                )
            )

        if prepare_endpoint:
            owned_resources = _prepare_netconf_endpoint(
                device, connection, endpoint_state, port
            )
    except Exception as operation_error:
        rollback_errors = []
        try:
            _restore_netconf_endpoint(
                device, endpoint_state,
                [endpoint_state['lease']]
                if endpoint_state.get('lease') is not None
                and endpoint_state['lease'].created else [],
            )
        except Exception as exc:
            rollback_errors.append(exc)
        if change_attempted:
            try:
                device.configure(
                    'netconf-yang ssh port {}'.format(original['ssh_port'])
                )
            except Exception as exc:
                rollback_errors.append(exc)

            try:
                restored = _get_netconf_management_port_state(device)
                if restored['ssh_port'] != original['ssh_port']:
                    raise ManagementPortError(
                        "Rollback reported ssh_port {}, expected {}".format(
                            restored['ssh_port'], original['ssh_port']
                        )
                    )
            except Exception as exc:
                rollback_errors.append(exc)
        message = "Failed to configure NETCONF-YANG port {} on {}: {}".format(
            port, getattr(device, 'name', device), operation_error
        )
        if rollback_errors:
            message += "; rollback to port {} also failed: {}".format(
                original['ssh_port'], '; '.join(
                    str(error) for error in rollback_errors
                )
            )
        raise ManagementPortError(
            message,
            operation_error=operation_error,
            rollback_errors=rollback_errors,
        ) from operation_error

    return {
        'service_port': port,
        'effective_port': port,
        'original_service_state': original,
        'endpoint_state': endpoint_state,
        'owned_resources': owned_resources,
    }


def _restore_iosxe_netconf_management_port(
        device, state, restore_endpoint=True):
    """Restore and verify the original IOS XE NETCONF-YANG SSH port.

    Args:
        device (object): pyATS device running IOS XE.
        state (object): Snapshot containing the original listener and
            endpoint state.
        restore_endpoint (bool): Whether to restore the client endpoint and
            release owned tunnel resources. Defaults to True. A backend that
            coordinates endpoint, forwarding, and listener rollback in a
            different order can restore the endpoint separately.

    Raises:
        ManagementPortError: If the original listener or endpoint cannot be
            restored and verified.
    """
    original = state.original_service_state
    if not isinstance(original, Mapping) or 'ssh_port' not in original:
        raise ManagementPortError(
            "State has no original NETCONF-YANG port snapshot"
        )
    original_port = int(original['ssh_port'])
    restore_errors = []
    try:
        current = _get_netconf_management_port_state(device)
    except Exception:
        # The snapshot contains the known-good original port, so attempt the
        # restore command even when status parsing is temporarily unavailable.
        current = None
    if current is None or current['ssh_port'] != original_port:
        try:
            device.configure(
                'netconf-yang ssh port {}'.format(original_port)
            )
        except Exception as exc:
            restore_errors.append(exc)

    try:
        restored = _get_netconf_management_port_state(device)
        if restored['ssh_port'] != original_port:
            raise ManagementPortError(
                "Failed to restore NETCONF-YANG ssh_port on {}: got {}, "
                "expected {}".format(
                    getattr(device, 'name', device),
                    restored['ssh_port'],
                    original_port,
                )
            )
    except Exception as exc:
        restore_errors.append(exc)

    if restore_endpoint:
        try:
            _restore_netconf_endpoint(
                device, state.endpoint_state, state.owned_resources
            )
        except Exception as exc:
            restore_errors.append(exc)

    if restore_errors:
        raise ManagementPortError(
            'Failed to restore NETCONF management state on {}: {}'.format(
                getattr(device, 'name', device),
                '; '.join(str(error) for error in restore_errors),
            ),
            operation_error=restore_errors[0],
            rollback_errors=restore_errors[1:],
        ) from restore_errors[0]


def configure_management_port(device, service, port):
    """Configure an IOS XE management-service port and verify its listener.

    ``device.api`` selects this implementation from the device's abstraction
    Use ``state.service_port`` for the verified device listener port and
    ``state.effective_port`` as the remote target port supplied to the NETCONF
    connector. With an SSH tunnel, the connector uses the tunnel lease's local
    address and port for the session; ``effective_port`` is not that local
    tunnel port. For example::

        with management_port(device, 'netconf', port) as state:
            device.connect(alias='netconf_dynamic', via='netconf',
                           port=state.effective_port)

    Args:
        device (object): pyATS device running IOS XE.
        service (str): Management service to configure. IOS XE currently
            supports ``'netconf'`` for this API.
        port (int or str): Requested listener port, from 1 through 65535.
            Decimal strings are converted to integers.

    Returns:
        ManagementPortState: Verified listener and endpoint ports, with the
            original service state required for restoration.

    Raises:
        ValueError: If ``port`` is invalid.
        ManagementPortError: If the service is unsupported, the listener or
            client endpoint cannot be configured and verified, or an owned
            SSH tunnel cannot be released during restoration.
    """
    service = str(service).lower() if service is not None else ''
    if service != 'netconf':
        raise ManagementPortError(
            "IOS XE management port service {!r} is unsupported".format(
                service
            )
        )
    port = _validate_management_port(port)
    connections = getattr(device, 'connections', None) or {}
    connection = (
        connections.get(service, {})
        if hasattr(connections, 'get') else {}
    )
    result = _configure_iosxe_netconf_management_port(
        device, service, port, connection
    )
    return ManagementPortState(
        service=service,
        requested_port=port,
        service_port=result['service_port'],
        effective_port=result['effective_port'],
        abstraction={
            'os': getattr(device, 'os', None),
            'type': getattr(device, 'type', None),
        },
        original_service_state=result['original_service_state'],
        endpoint_state=result.get('endpoint_state'),
        owned_resources=result.get('owned_resources', []),
    )


def restore_management_port(device, state):
    """Restore IOS XE service state captured by configuration.

    Args:
        device (object): pyATS device whose management service was changed.
        state (ManagementPortState): State returned by
            :func:`configure_management_port`.

    Returns:
        bool: ``True`` when restoration ran, or ``False`` if already restored.

    Raises:
        TypeError: If ``state`` is not a :class:`ManagementPortState`.
        ManagementPortError: If the service state cannot be restored or
            verified.
    """
    if not isinstance(state, ManagementPortState):
        raise TypeError('state must be a ManagementPortState')
    if state.restored:
        return False
    if state.service != 'netconf':
        raise ManagementPortError(
            "IOS XE management port service {!r} is unsupported".format(
                state.service
            )
        )
    _restore_iosxe_netconf_management_port(device, state)
    state._restored = True
    return True


@contextmanager
def management_port(device, service, port):
    """Context manager that temporarily configures a management port and
    restores it on exit.

    Use it with ``with``; it yields the configured ``ManagementPortState``.
    Configuration and restoration dispatch through ``device.api`` so the
    device abstraction selects the matching backend. For example::

        with management_port(device, 'netconf', 8830) as state:
            device.connect(alias='netconf_dynamic', via='netconf',
                           port=state.effective_port)

    Args:
        device (object): pyATS device to configure.
        service (str): Management service name, such as ``'netconf'``.
        port (int or str): Requested listener port, from 1 through 65535.

    Yields:
        ManagementPortState: Configured service and effective endpoint ports.

    Raises:
        Exception: Configuration errors and errors from the context body
            propagate. A restoration error during body exception handling is
            logged and suppressed to preserve the body exception.
    """
    state = device.api.configure_management_port(service, port)
    try:
        yield state
    except BaseException:
        try:
            device.api.restore_management_port(state)
        except Exception:
            log.exception(
                'Failed to restore management port while handling an error'
            )
        raise
    else:
        device.api.restore_management_port(state)


def configure_management_restconf(device,
                                   source_interface=None,
                                   secure=True):
    '''
    Configure device for management via RESTCONF.

    Args:
        device ('obj'):  device object
        source_interface ('str'): management interface (optional)
        secure ('bool'): use HTTPS instead of HTTP (default: True)

    Returns:
        None
    '''
    management = getattr(device, 'management', {})

    source_interface = source_interface or management.get('interface')

    restconf_config = []

    # Enable HTTP/HTTPS server
    if secure:
        restconf_config.append('ip http secure-server')
    else:
        restconf_config.append('ip http server')

    # Enable RESTCONF
    restconf_config.append('restconf')

    # Configure source interface if specified
    if source_interface:
        restconf_config.append(f'ip http client source-interface {source_interface}')

    if restconf_config:
        device.configure(restconf_config)


def configure_management_protocols(device,
                                   protocols=None,
                                   source_interface=None):
    '''
    Configure the device management protocols.

    Args:
        device ('obj'):  device object
        protocols ('list', optional): [list of protocols]
        source_interface (str, optional): Layer 3 interface whose IP address
            the supported management protocols use as their source. For
            switched management this is the SVI that owns the IP. An explicit
            interface supplied for a protocol takes precedence.

    Returns:
        None

    device:
        R1:
            management:
                protocols:
                - http
                - tftp
                - telnet
                - ssh
                - netconf

    '''

    management = getattr(device, 'management', {})

    protocols = protocols or management.get('protocols', [])

    source_arguments = {
        'ssh': 'interface',
        'netconf': 'interface',
        'http': 'source_interface',
        'tftp': 'source_interface',
        'ntp': 'source_interface',
        'restconf': 'source_interface',
    }
    for proto in protocols:
        entries = {proto: {}} if isinstance(proto, str) else proto
        if not isinstance(entries, dict):
            continue

        for protocol, arguments in entries.items():
            configure = getattr(device.api, f'configure_management_{protocol}', None)
            if configure is None:
                log.warning(f'Protocol {protocol} does not have a configure API, ignoring')
                continue

            source_argument = source_arguments.get(protocol)
            kwargs = dict(arguments)
            if source_interface and source_argument and not kwargs.get(source_argument):
                kwargs[source_argument] = source_interface
            configure(**kwargs)


def configure_management_master_key(device, key_length=8):
    ''' Check if the master key for Type 6 password encryption is configured
    and configure if if needed.

    Args:
        device ('obj'): device object
        key_length ('int'): length of the generated master key (default: 8)

    Returns:
        bool: True if the master key was newly configured, False if it was
              already present.
    '''
    log.info('Checking if master key is configured')
    chars = string.ascii_letters + string.digits
    key = ''.join(random.SystemRandom().choice(chars) for _ in range(key_length))

    # Check if the key is already present by executing 'key config-key password-encrypt {key}'
    # if there is an old key we will skip, otherwise we need to configure the new key.
    # Some platforms (e.g. IE3xxx/IE9xxx) still prompt interactively for
    # 'New key:'/'Confirm key:' even though the key was passed inline on the
    # command line, so those prompts must also be handled here. Without this,
    # the command hangs until the configure timeout expires, causing the
    # ConfigureManagement clean stage to error out (CSCwv17868).
    old_key_dialog = Dialog([
        Statement(
            pattern=r'Old key:',
            action='send(\x03)',
            loop_continue=False,
            continue_timer=False,
        ),
        Statement(
            pattern=r'New key:',
            action=f'sendline({key})',
            loop_continue=True,
            continue_timer=False,
        ),
        Statement(
            pattern=r'Confirm key:',
            action=f'sendline({key})',
            loop_continue=True,
            continue_timer=False,
        ),
    ])

    # Generating the Type 6 master key can take longer than 120s on some
    # platforms (e.g. IE9xxx), so a longer timeout avoids a false timeout
    # failure on an otherwise-slow-but-successful key generation (CSCwv17868).
    output = device.configure(
        f'key config-key password-encrypt {key}',
        reply=old_key_dialog,
        timeout=300,
    )

    if 'Old key:' in str(output):
        log.info('Master key already configured, no action needed.')
        return False

    # Key was newly configured — also enable AES encryption
    device.configure('password encryption aes')
    log.info('Master key configured for Type 6 password encryption.')
    return True


def get_management_interface_settings_from_testbed(
    device, interface=None, physical_interface=None, switchport=None, vlan=None, **kwargs,
):
    """Resolve management interface settings from the testbed and overrides.

    For legacy switched management, the interface field can name the
    physical port. Use the VLAN ID to derive the Layer 3 interface.

    Args:
        device: Device with optional testbed management settings.
        interface (str, optional): Layer 3 interface or legacy switchport.
        physical_interface (str, optional): Physical management port.
        switchport (str, optional): Port mode, either access, trunk, or no.
        vlan (int or str, optional): Access or trunk VLAN ID.
        **kwargs: Additional management settings.

    Returns:
        dict: The logical interface, physical interface, switchport mode,
            and VLAN ID. The VLAN ID is an integer for access or trunk mode.

    Raises:
        ValueError: The switchport mode is invalid, switched management has
            a missing or invalid VLAN or physical port, the SVI disagrees
            with the VLAN, or the interface fields disagree about the
            physical port. Also raised if a routed switchport names an SVI.
    """
    management = getattr(device, 'management', {})
    interface = interface or management.get('interface')
    physical_interface = physical_interface or management.get('physical_interface')
    switchport = switchport or management.get('switchport')
    vlan = management.get('vlan') if vlan is None else vlan

    svi = re.fullmatch(r'Vlan\s*(\d+)', interface or '', re.IGNORECASE)
    if not svi:
        physical_interface = physical_interface or interface

    if switchport not in (None, 'no', 'access', 'trunk'):
        raise ValueError("Invalid switchport mode. Expected 'access', 'trunk', or 'no'.")

    if switchport in ('access', 'trunk'):
        if vlan is None:
            raise ValueError("VLAN ID must be specified when switchport is configured as access or trunk")
        if not str(vlan).isdecimal() or not 1 <= int(vlan) <= 4094:
            raise ValueError("Management VLAN ID must be between 1 and 4094")
        if svi and int(svi.group(1)) != int(vlan):
            raise ValueError(f"Management interface {interface} does not match VLAN {vlan}")
        if not physical_interface or re.fullmatch(r'Vlan\s*\d+', physical_interface, re.IGNORECASE):
            raise ValueError("A physical management port is required for switched management")
        if not svi and interface and interface != physical_interface:
            raise ValueError("Management interface and physical interface must name the same switchport")
        vlan = int(vlan)
        interface = f'Vlan{vlan}'
    elif switchport == 'no':
        if svi or (interface and physical_interface and interface != physical_interface):
            raise ValueError("Routed switchport management requires the same Layer 3 and physical interface")
        interface = interface or physical_interface

    return {
        'interface': interface,
        'physical_interface': physical_interface,
        'switchport': switchport,
        'vlan': vlan,
    }


def configure_management(device,
                         address=None,
                         gateway=None,
                         vrf=None,
                         interface=None,
                         routes=None,
                         dhcp_timeout=30,
                         protocols=None,
                         set_hostname=False,
                         alias_as_hostname=False,
                         switchport=None,
                         vlan=None,
                         media_type=None,
                         physical_interface=None
                         ):
    ''' Configure management connectivity on the device.

    Arguments can be provided with the management connectivity information. By default,
    information is taken from the testbed device.management section.

    Testbed schema:

        device:
            management:
                interface: (str) Layer 3 management interface
                physical_interface: (str) Port connected to the management network
                vrf: (str) VRF to use for management interface
                protocols: [list of protocols]
                address ('dict'):  Address(es) to configure on the device (syntax: address/mask) (optional)
                   ipv4 ('str') or ('list'): ipv4 address
                   ipv6 ('str') or ('list'): ipv6 address
                gateway: (dict) Gateway address(es) for default route
                   ipv4 ('str') or ('list'): ipv4 gateway address
                   ipv6 ('str') or ('list'): ipv6 gateway address
                routes: ('dict')
                   ipv4 (list of 'dict'): ipv4 routes
                      - subnet: (str) subnet including mask
                        next_hop: (str) next_hop for this subnet
                   ipv6 (list of 'dict'): ipv6 routes
                      - subnet: (str) subnet including mask
                        next_hop: (str) next_hop for this subnet
                switchport: (str) switchport mode (access, trunk, no) or None
                   - None: No such thing as switchport for this device (Router)
                   - 'no': Its a switch, so for routed ports we need "no switchport" configuration
                   - 'access'/'trunk': Its a switch & its a switched port, mode specifies the switch port type
                vlan: (int) VLAN ID to use if switchport is access or trunk
                media_type: (str) media-type for dual media ports (e.g. 'rj45', 'sfp', 'auto-select')

    Args:
        device ('obj'):  device object
        address ('dict', optional):  Address(es) to configure on the device (syntax: address/mask) (optional)
            ipv4 ('str') or ('list'): ipv4 address
            ipv6 ('str') or ('list'): ipv6 address
        gateway: (dict, optional) Gateway address(es) for default route
            ipv4 ('str') or ('list'): ipv4 gateway address
            ipv6 ('str') or ('list'): ipv6 gateway address
        vrf: (str, optional) VRF to use for management interface
        interface: (str, optional) Layer 3 management interface
        physical_interface: (str, optional) Port connected to the management network
        routes: ('dict', optional)
           ipv4 (list of 'dict'): ipv4 routes
              - subnet: (str) subnet including mask
                next_hop: (str) next_hop for this subnet
           ipv6 (list of 'dict'): ipv6 routes
              - subnet: (str) subnet including mask
                next_hop: (str) next_hop for this subnet
        dhcp_timeout ('int', optional): DHCP timeout in seconds (default: 30)
        protocols ('list', optional): [list of protocols]
        set_hostname (bool): Configure hostname on the device (default: False)
        alias_as_hostname (bool): Whether to use the alias to configure the hostname (default: False)
        switchport (str): switchport mode (access, trunk, no) or None
           - None: No such thing as switchport for this device (Router)
           - 'no': Its a switch, so for routed ports we need "no switchport" configuration
           - 'access'/'trunk': Its a switch & its a switched port, mode specifies the switch port type
        vlan (int): VLAN ID to use if switchport is access or trunk
        media_type (str): media-type for dual media ports (e.g. 'rj45', 'sfp', 'auto-select')
    '''
    management = getattr(device, 'management', {})

    address = address or management.get('address')
    gateway = gateway or management.get('gateway')
    routes = routes or management.get('routes')
    vrf = vrf or management.get('vrf')
    interface_settings = get_management_interface_settings_from_testbed(
        device, interface=interface, physical_interface=physical_interface,
        switchport=switchport, vlan=vlan,
    )
    interface = interface_settings['interface']
    physical_interface = interface_settings['physical_interface']
    switchport = interface_settings['switchport']
    vlan = interface_settings['vlan']
    media_type = media_type or management.get('media_type')

    # Master key must be configured before any other configuration
    device.api.configure_management_master_key()

    if set_hostname:
        if alias_as_hostname:
            device.configure(f'hostname {device.alias}')
        else:
            device.configure(f'hostname {device.name}')

    device.api.configure_management_vrf(vrf)

    if not switchport or (switchport == 'no'):
        # Configure the IP on the management interface
        if switchport == 'no':
            device.api.configure_management_ip(
                interface=interface,
                address=address,
                vrf=vrf,
                dhcp_timeout=dhcp_timeout,
                no_switchport=True)
        else:
            device.api.configure_management_ip(
                interface=interface,
                address=address,
                vrf=vrf,
                dhcp_timeout=dhcp_timeout)
    else:
        # Configure IP on vlan interface & add vlan to interface
        device.api.configure_management_ip(
            interface=interface,
            address=address,
            vrf=vrf,
            dhcp_timeout=dhcp_timeout
        )
        if switchport == "trunk":
            device.api.configure_interface_switchport_trunk(
                interfaces=[physical_interface],
                vlan_id=vlan,
                oper="add"
            )
        else:
            device.api.configure_interface_switchport_access_vlan(
                interface=physical_interface,
                vlan=vlan,
                mode="access"
            )
        # Enabling the SVI does not enable the physical switchport.
        device.api.unshut_interface(interface=physical_interface)

    # Configure media-type on dual-media management ports
    if media_type and physical_interface:
        device.api.configure_dual_port_interface_media_type(
            interface=physical_interface,
            media_type=media_type,
        )

    device.api.configure_management_gateway(
        gateway=gateway,
        vrf=vrf)

    device.api.configure_management_routes(
        routes=routes,
        vrf=vrf)

    device.api.configure_management_protocols(
        protocols=protocols, source_interface=interface
    )


def unconfigure_netconf_yang_polling(device):
    """ configure unconfigure netconf_yang cisco-odm parameters polling enable
    Args:
        device ('obj'): device to use
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to configure unconfigure netconf_yang cisco-odm parameters polling enable
    """
    config = [f"no netconf-yang cisco-odm polling-enable"]
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure unconfigure netconf_yang cisco-odm parameters polling enable. Error:\n{e}")


def configure_mtc(device, version, interface=None, protocol=None, address=None):
    """ Configure parameters for mtc
    Args:
        device ('obj'): device object
        version ('str'): protocol version ipv4 or ipv6
        interface ('str') or ('list'): interfaces of mtc
        protocol ('str') or ('list'): protocols of mtc
        address ('str'): mtc ipv4 or ipv6 address

    Returns:
        None
    Raises:
        SubCommandFailure
    """
    cmd = [f'mgmt-traffic control {version}']

    if interface:
        if isinstance(interface,str):
            cmd.append(f'interface {interface}')
        else:
            for intf in interface:
                cmd.append(f'interface {intf}')

    if protocol:
        if isinstance(protocol,str):
            cmd.append(f'protocol {protocol}')
        else:
            for proto in protocol:
                cmd.append(f'protocol {proto}')

    if address:
        cmd.append(f'address {address}')

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not configure the parameter under mtc. Error:\n{e}')


def unconfigure_mtc_parameters(device, version, interface=None, protocol=None):
    """ Unconfigure parameters for mtc
    Args:
        device ('obj'): device object
        version ('str'): protocol version ipv4 or ipv6
        interface ('str') or ('list'): interface under mtc
        protocol ('str') or ('list'): protocols of mtc

    Returns:
        None
    Raises:
        SubCommandFailure
    """
    cmd = [f'mgmt-traffic control {version}']

    if interface:
        if isinstance(interface,str):
            cmd.append(f'no interface {interface}')
        else:
            for intf in interface:
                cmd.append(f'no interface {intf}')

    if protocol:
        if isinstance(protocol,str):
            cmd.append(f'no protocol {protocol}')
        else:
            for proto in protocol:
                cmd.append(f'no protocol {proto}')

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not unconfigure the parameter under mtc. Error:\n{e}')


def unconfigure_mtc(device, version):
    """ Unconfigure mtc
    Args:
        device ('obj'): device object
        version ('str'): protocol version ipv4 or ipv6

    Returns:
        None
    Raises:
        SubCommandFailure
    """
    cmd = f'no mgmt-traffic control {version}'

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not unconfigure mtc. Error:\n{e}')


def configure_netconf_yang_intelligent_sync(device):
    """ Configure netconf-yang cisco-ia intelligent-sync
    Args:
        device ('obj'): device to use
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to configure netconf-yang cisco-ia intelligent-sync
    """
    cmd = "netconf-yang cisco-ia intelligent-sync"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure netconf-yang cisco-ia intelligent-sync. Error:\n{e}")


def unconfigure_netconf_yang_intelligent_sync(device):
    """ Unconfigure netconf-yang cisco-ia intelligent-sync
    Args:
        device ('obj'): device to use
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to unconfigure netconf-yang cisco-ia intelligent-sync
    """
    cmd = "no netconf-yang cisco-ia intelligent-sync"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to unconfigure netconf-yang cisco-ia intelligent-sync. Error:\n{e}")


def configure_ip_ssh_version(device, version='2'):

    """ Configure ip ssh version
        Args:
            device ('obj'): Device object
            version('str' or 'int'): ssh version (1 or 2)
        Returns:
            None
        Raises:
            SubCommandFailure
    
    Secure version (hardcode SSHv2 per Cisco hardening guide):
    -> 'ip ssh version 2'
    """
    version = str(version)
    if not version.isnumeric() or int(version) not in (1, 2):
        raise ValueError(f"Invalid SSH version '{version}'. Must be 1 or 2.")
    cmd = f'ip ssh version {version}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh version on device {device}. Error:\n{e}")

def configure_line_vty_ipv4_access_class(device, firstline_id, lastline_id, access_list_name=None, access_mode=None, acl_no=None, expanded_acl_no=None):
    """ configure_line_vty_ipv4_access_class
        Args:
            device ('obj'): device to execute on
            firstline_id ('int') : firstline identifier
            lastline_id ('int') :  lastline identifier
            access_list_name ('str') : access list name
            access_mode ('str') : access mode (in or out)
            acl_no ('str') : acl number
            expanded_acl_no ('str') : expanded acl number

        Return:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [f"line vty {firstline_id} {lastline_id}"]
    if access_list_name:
        cmd.append(f"access-class {access_list_name} {access_mode}")
    elif acl_no:
        cmd.append(f"access-class {acl_no} {access_mode}")
    elif expanded_acl_no:
        cmd.append(f"access-class {expanded_acl_no} {access_mode}")

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure_line_vty_ipv4_access_class Error {e}")

def configure_line_vty_ipv6_access_class(device, firstline_id, lastline_id, access_list_name, access_mode):
    """ configure_line_vty_ipv6_access_class
        Args:
            device ('obj'): device to execute on
            firstline_id ('int') : firstline identifier
            lastline_id ('int') :  lastline identifier
            access_list_name ('str') : access list name 
            access_mode ('str') : access mode (in or out)

        Return:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [
        f"line vty {firstline_id} {lastline_id}",
        f"ipv6 access-class {access_list_name} {access_mode}"
    ]
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure_line_vty_ipv6_access_class Error {e}")

def unconfigure_line_vty_ipv4_access_class(device, firstline_id, lastline_id, access_list_name=None, access_mode=None, acl_no=None, expanded_acl_no=None):
    """ unconfigure_line_vty_ipv4_access_class
        Args:
            device ('obj'): device to execute on
            firstline_id ('int'): firstline identifier
            lastline_id ('int'): lastline identifier
            access_list_name ('str'): access list name
            access_mode ('str'): access mode (in or out)
            acl_no ('str'): access list number
            expanded_acl_no ('str'): expanded access list number

        Return:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [f"line vty {firstline_id} {lastline_id}"]
    if access_list_name:
        cmd.append(f"no access-class {access_list_name} {access_mode}")
    elif acl_no:
        cmd.append(f"no access-class {acl_no} {access_mode}")
    elif expanded_acl_no:
        cmd.append(f"no access-class {expanded_acl_no} {access_mode}")

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure_line_vty_ipv4_access_class Error {e}")

def unconfigure_line_vty_ipv6_access_class(device, firstline_id, lastline_id, access_list_name, access_mode):
    """ unconfigure_line_vty_ipv6_access_class
        Args:
            device ('obj'): device to execute on
            firstline_id ('int') : firstline identifier
            lastline_id ('int') : lastline identifier
            access_list_name ('str') : access list name 
            access_mode ('str') : access mode (in or out)

        Return:
            None
        Raises:
            SubCommandFailure
    """
    cmd = [
        f"line vty {firstline_id} {lastline_id}",
        f"no ipv6 access-class {access_list_name} {access_mode}"
    ]
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure_line_vty_ipv6_access_class Error {e}")

def unconfigure_ip_ssh_version(device, version):

    """ Unconfigure ip ssh version
        Args:
            device ('obj'): Device object
            version('str'): ssh version
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    cmd = f'no ip ssh version {version}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to unconfigure ip ssh version on device {device}. Error:\n{e}")


def configure_line_vty_needs_enhancement(device,firstline_id,lastline_id,min,sec,transport_input='ssh'):
    """ configure_line_vty_needs_enhancement
        Args:
            device ('obj'): device to execute on
            firstline_id ('int') : firstline identifier
            lastline_id ('int') :  lastline identifier
            min ('int') : timeout in minutes
            sec ('int') : timeout in seconds
            transport_input ('str', optional): Transport input method (default: 'ssh', 'all' allows insecure telnet)

        Return:
            None
        Raises:
            ValueError: If input parameters contain invalid values
            SubCommandFailure
    """
    # Validate integer inputs
    for param_name, param_value in [('firstline_id', firstline_id), ('lastline_id', lastline_id),
                                     ('min', min), ('sec', sec)]:
        if not str(param_value).isdigit():
            raise ValueError(f"{param_name} must be a non-negative integer")

    # Validate transport_input
    if not re.match(r'^[\w\-]+$', transport_input):
        raise ValueError("Invalid characters in transport_input")

    # Warn about insecure transport
    if transport_input == 'all':
        log.warning("'transport input all' allows telnet which is insecure. Use 'ssh' per Cisco hardening guidelines.")

    cmd = ["line vty {firstline_id} {lastline_id}".format(firstline_id=firstline_id,lastline_id=lastline_id),
           "transport preferred ssh",
           "exec-timeout {min} {sec}".format(min=min,sec=sec),
           f"transport input {transport_input}",
           "transport output all"]
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Failed to configure_line_vty_needs_enhancement Error {e}".format(e=e))


def unconfigure_management_netconf(device):
    '''
    Unonfigure device for management via netconf.

    Args:
        device ('obj'):  device object

    Returns:
        None
    '''

    netconf_config = ['no netconf-yang']
    try:
        device.configure(netconf_config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to unconfigure netconf-yang on device {device}. Error:\n{e}")


def unconfigure_management_restconf(device):
    '''
    Unconfigure device for management via RESTCONF.

    Args:
        device ('obj'):  device object

    Returns:
        None
    '''
    restconf_config = ['no restconf']
    try:
        device.configure(restconf_config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to unconfigure restconf on device {device}. Error:\n{e}")


def configure_management_gnmi(device,
                              enable=True,
                              server=True,
                              port=None,
                              secure_server=True,
                              secure_client_auth=False,
                              secure_trustpoint='trustpoint1',
                              password='',
                              aes=True,
                              rsa_key_size=2048,
                              local_path='flash:/',
                              **kwargs):
    '''
    Configure device for management via gnmi.

    When secure_server is True, this API will generate keys and certificates using openssl
    for use on the device and by the gNMI connection class. It will install
    the key and certificates on the device and update the gnmi connection with
    the paths to the files generated.

    Args:
        device ('obj'):  device object
        enable ('bool', optional): Enable and start GNxI. Default is True.
        server ('bool', optional): Enable the GNxI (insecure) server. Default is True.
        port ('int', optional):  gnxi (insecure) server port. Default is None.
        secure_server ('bool', optional): Enable the GNxI secure server. Default to False.
        secure_client_auth ('bool', optional): Enable client authentication. Default to False.
        secure_trustpoint ('str', optional): Set GNxI server certificate trustpoint. Default to 'trustpoint1'.
        password ('str', optional): rsa_ssl key generation password Default is ''.
        aes ('bool', optional): Use AES encryption if True, else use 3DES. Default to True.
        rsa_key_size ('int', optional): rsa_key_size value to be used for rsakeypair generation. Default to 2048.
        local_path ('str', optional): Device path where pkcs12 file will be copied. Default to flash:/.
    Returns:
        None
    '''

    if secure_server:

        # connect to the linux server
        tb = loader.load({
            'devices': {
                'linux': {
                    'os': 'linux',
                    'credentials': {'default': {'username': ''}},
                    'connections': {
                        'cli': {
                            'command': 'bash',
                            'settings': {
                                'LINUX_INIT_EXEC_COMMANDS': []
                            }
                        }
                    }
                }
            }
        })
        dev = tb.devices.linux
        dev.connect(log_buffer=True)

        # To handle password, If not given generate a random password
        if not password:
            # make a random UUID
            password = uuid.uuid4()

        # To create temp dir
        tmpdir_obj = tempfile.TemporaryDirectory()

        # atexit to cleanup the temp dir when exiting python env
        atexit.register(tmpdir_obj.cleanup)

        # Move to the temp dir
        tmpdirname = tmpdir_obj.name
        dev.execute([f'cd {tmpdirname}'])

        # default subject with the device name for ssl certificates
        subject = f"/C=/ST=/L=/O=/CN={device.name}"

        # Generate rsa ssl key (rootCA.key)
        dev.api.generate_rsa_ssl_key(private_key_name='rootCA.key', aes=aes)

        # Generate CA certificate (rootCA.pem)
        dev.api.generate_ca_certificate(private_key_file='rootCA.key', certificate_name='rootCA.crt')

        # Generate device key (device.key)
        dev.api.generate_rsa_ssl_key(private_key_name='device.key', password=password, aes=aes)

        # Generate ssl certificate (device.crt and device.csr)
        dev.api.generate_ssl_certificate(device_key_file='device.key', ca_certificate_file='rootCA.crt', private_key_file='rootCA.key',\
                                         subject=subject, device_key_password=password, csr_name= 'device.csr', crt_name='device.crt')

        # Generate pkcs12 file (device.p12) with device.key, device.crt and rootCA.crt
        dev.api.generate_pkcs12(device_key_file='device.key', device_cert_file='device.crt', root_cert_file='rootCA.crt', output_pkcs12_file='device.p12',\
                                passin_password=password, passout_password=password)

        # Copy pkcs file to the device
        device.api.copy_to_device(f'{tmpdirname}/device.p12', local_path=local_path)

        # Install certificates on the device through the cli
        device.api.configure_pki_import(tp_name=secure_trustpoint, file_password=password, pkcs_file='device.p12', import_type='pkcs12')

        # Revocation check
        device.api.configure_trustpoint(tp_name=secure_trustpoint, revoke_check='none', rsa_key_size=rsa_key_size)

        # gnmi secure connection information
        gnmi_connection_info_dict = {
            'root_certificate': f'{tmpdirname}/rootCA.crt',
            'ssl_name_override': device.name
        }

        # if secure client authentication is enabled. Then user needs to provide private key and certificate chain
        if secure_client_auth:
            # Generate client key (client.key)
            dev.api.generate_rsa_ssl_key(private_key_name='client.key', aes=aes)

            # Generate client certificate (client.crt and client.csr)
            dev.api.generate_ssl_certificate(device_key_file='client.key', ca_certificate_file='rootCA.crt', private_key_file='rootCA.key',\
                                            subject=subject, csr_name='client.csr', crt_name='client.crt')

            gnmi_connection_info_dict.update({
                'private_key': f'{tmpdirname}/client.key',
                'certificate_chain': f'{tmpdirname}/client.crt',
            })

        # update the testbed object gnmi connection with root_certificate, private_key, certificate_chain and ssl_name_override
        device.connections.gnmi.update(gnmi_connection_info_dict)

    try:
        device.api.configure_gnxi(
            device=device,
            enable=enable,
            server=server,
            port=port,
            secure_server=secure_server,
            secure_client_auth=secure_client_auth,
            secure_trustpoint=secure_trustpoint if secure_server else None
            )
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure gnmi on device {device}. Error:\n{e}")

def unconfigure_management_credentials(device, credentials='default', username=None, password=None):
    ''' UnConfigure management credentials.

    Configures aaa new model with login and exec default to local authentication.
    Adds username and password based on the credentials specified in the testbed.

    Args:
        device ('obj'): device object
        credentials ('str'): name of the credentials from the testbed. Default: 'default'
        username ('str', Optional): username to configure, overrides username from credentials
        password ('str', Optional): password to configure, overrides password from credentials
    '''
    try:
        creds = device.credentials
    except AttributeError:
        creds = {}

    username = username or creds.get(credentials, {}).get('username')
    password = password or to_plaintext(creds.get(credentials, {}).get('password', ''))

    config = []
    if username and password:
        config.extend([
            'no aaa authentication login default local',
            'no aaa authorization exec default local',
            f'no username {username}',
            'no aaa new-model'
        ])

    configure_dialog = Dialog([
        Statement(
            pattern=r".*[C|c]ontinue\?\s*\[confirm\]\s*$",
            action='sendline()',
            loop_continue=True,
            continue_timer=False,
        ),
    ])

    try:
        device.configure(config, reply=configure_dialog)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure_management_credentials Error {e}")

def configure_ssh_certificate_profile(device,
                             trustpoint='CISCO_IDEVID_SUDI',
                             user=True,
                             server=True):
    '''
    Configure device for ssh certificate server and client profile.

    Args:
        device ('obj'):  device object
        trustpoint ('str'): Set PKI trustpoint for sign
        user ('str'): Set PKI trustpoint for verify
        server ('str'): Set PKI trustpoint for verify

    Returns:
        None
    '''
    ssh_profile = ['ip ssh server certificate profile']

    if server:
        ssh_profile.extend(['server', f'trustpoint sign {trustpoint}'])
    if user:
        ssh_profile.extend(['user', f'trustpoint verify {trustpoint}'])

    try:
        device.configure(ssh_profile)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Failed to configure_ssh_certificate_profile Error {e}".format(e=e))

def unconfigure_ssh_certificate_profile(device):
    '''
    Unconfigure device for ssh server certificate server and client profile.

    Args:
        device ('obj'):  device object

    Returns:
        None
    '''
    ssh_profile = 'no ip ssh server certificate profile'

    try:
        device.configure(ssh_profile)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Failed to configure_ssh_certificate_profile Error {e}".format(e=e))

def configure_ssh_server_algorithm(device,mac,kex):
    '''
    Configure device for ssh server mac and kex algorithm .

    Args:
        device ('obj'): device object
        mac ('str'): MAC Algorithms
        kex ('str'): KEX Algorithms

    Returns:
        None
    '''
    cmd = [
            f'ip ssh server algorithm mac {mac}',
            f'ip ssh server algorithm kex {kex}'
    ]

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Failed to configure_ssh_server_algorithm Error {e}".format(e=e))

def unconfigure_ssh_server_algorithm(device):
    '''
    Configure device for ssh server mac and kex algorithm .

    Args:
        device ('obj'): device object
        mac ('str'): MAC Algorithms
        kex ('str'): KEX Algorithms

    Returns:
        None
    '''
    cmd = [
        'default ip ssh server algorithm mac',
        'default ip ssh server algorithm kex'
    ]

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Failed to unconfigure_ssh_server_algorithm Error {e}".format(e=e))

def configure_ip_ssh_client_algorithm_mac(device, mac):

    """ Configure ip ssh client algorith mac
        Args:
            device ('obj'): Device object
            mac('str'): MAC algorithm
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f'ip ssh client algorithm mac {mac}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh client algorithm mac on device {device}. Error:\n{e}")

def configure_ip_ssh_client_algorithm_kex(device, kex):

    """ Configure ip ssh client algorith kex
        Args:
            device ('obj'): Device object
            kex('str'): Key Exchange algorith
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f'ip ssh client algorithm kex {kex}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh client algorithm kex on device {device}. Error:\n{e}")

def unconfigure_ip_ssh_client_algorithm_kex(device, kex=None):

    """ Unconfigure ip ssh client algorith kex
        Args:
            device ('obj'): Device object
            kex('str', optional): Key Exchange algorithm
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    if kex:
        cmd = f'no ip ssh client algorithm kex {kex}'
    else:
        cmd = f'no ip ssh client algorithm kex'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to unconfigure ip ssh client algorithm kex on device {device}. Error:\n{e}")

def configure_ip_ssh_client_algorithm_encryption(device, encryption):

    """ Configure ip ssh client algorith encryption
        Args:
            device ('obj'): Device object
            encryption('str'): Encryption algorithm
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f'ip ssh client algorithm encryption {encryption}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh client algorithm encryption on device {device}. Error:\n{e}")

def configure_ip_ssh_server_algorithm_mac(device, mac):

    """ Configure ip ssh server algorith mac
        Args:
            device ('obj'): Device object
            mac('str'): MAC algorithm
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f'ip ssh server algorithm mac {mac}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh server algorithm mac on device {device}. Error:\n{e}")

def configure_ip_ssh_server_algorithm_kex(device, kex):

    """ Configure ip ssh server algorith kex
        Args:
            device ('obj'): Device object
            kex('str'): Key Exchange algorith
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f'ip ssh server algorithm kex {kex}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh server algorithm kex on device {device}. Error:\n{e}")

def unconfigure_ip_ssh_server_algorithm_kex(device, kex=None):

    """ Unconfigure ip ssh server algorith kex
        Args:
            device ('obj'): Device object
            kex('str', optional): Key Exchange algorithm
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    if kex:
        cmd = f'no ip ssh server algorithm kex {kex}'
    else:
        cmd = f'no ip ssh server algorithm kex'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to unconfigure ip ssh server algorithm kex on device {device}. Error:\n{e}")

def configure_ip_ssh_server_algorithm_encryption(device, encryption):

    """ Configure ip ssh server algorith encryption
        Args:
            device ('obj'): Device object
            encryption('str'): Encryption algorithm
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f'ip ssh server algorithm encryption {encryption}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh server algorithm encryption on device {device}. Error:\n{e}")

def configure_ip_ssh_server_algorithm_hostkey(device, hostkey):

    """ Configure ip ssh server algorith encryption
        Args:
            device ('obj'): Device object
            hostkey('str'): hostkey algorithm
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f'ip ssh server algorithm hostkey {hostkey}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure ip ssh server algorithm hostkey on device {device}. Error:\n{e}")

def configure_ip_ssh_pubkey_chain(device, username=None, server=None, key_string=None, key_hash=None, chunk_size=None):
    """ Configure SSH public key chain for a user or server
        Args:
            device ('obj'): Device object
            username ('str', optional): Username for SSH public key authentication
            server ('str', optional): Server IP address for SSH public key authentication
            key_string ('str', optional): SSH public key string (can be single line or multi-line)
            key_hash ('str', optional): SSH public key hash (can include key type prefix or just the hash)
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    # Validate that either username or server is provided, but not both
    if not username and not server:
        raise SubCommandFailure("Either username or server must be provided")
    if username and server:
        raise SubCommandFailure("Cannot provide both username and server, choose one")

    # Validate that either key_string or key_hash is provided, but not both
    if not key_string and not key_hash:
        raise SubCommandFailure("Either key_string or key_hash must be provided")
    if key_string and key_hash:
        raise SubCommandFailure("Cannot provide both key_string and key_hash, choose one")

    # Determine the target (username or server)
    target_type = "username" if username else "server"
    target_value = username if username else server

    log.debug("Configuring SSH public key chain for {} {}".format(target_type, target_value))

    if key_string:
        normalized_key = ' '.join(key_string.strip().split())
        
        folded_lines = []
        for i in range(0, len(normalized_key), chunk_size):
            folded_lines.append(normalized_key[i:i+chunk_size])
        
        def send_key_string(spawn, context, session):
            """Send the SSH key string in folded format"""
            try:
                # Send each folded line with small delays to prevent buffer overflow
                for i, line in enumerate(folded_lines):
                    log.debug("Sending line {}/{}: {}...".format(i+1, len(folded_lines), line[:30]))
                    spawn.sendline(line)
                
                # Send exit to exit from key-string mode
                spawn.sendline('exit')
                
            except Exception as e:
                log.error("Error in send_key_string dialog: {}".format(str(e)))
                raise SubCommandFailure("Failed to send key string: {}".format(str(e)))

        # Create dialog to handle key-string input
        dialog = Dialog([
            Statement(
                pattern=r'.*\(conf-ssh-pubkey-data\)#\s*$',
                action=send_key_string,
                loop_continue=False,
                continue_timer=False
            )
        ])

        # Configuration commands to enter key-string mode
        config = [
            'ip ssh pubkey-chain',
            '{} {}'.format(target_type, target_value),
            'key-string'
        ]

        try:
            output = device.configure(config, reply=dialog, timeout=120)
            
        except SubCommandFailure as e:
            log.error("Configuration failed: {}".format(str(e)))
            raise SubCommandFailure("Failed to configure SSH public key chain (key-string) for {} {} on device {}. Error:\n{}".format(target_type, target_value, device, e))

    elif key_hash:
        
        if key_hash.startswith('ssh-rsa ') or key_hash.startswith('ecdsa-sha2-') or key_hash.startswith('ssh-ed25519 '):
            # Key type already specified - use as-is
            formatted_key_hash = key_hash
            
        else:
            # Just a hash provided - need to detect/assume key type
            detected_key_type = "ssh-rsa"
            formatted_key_hash = "{} {}".format(detected_key_type, key_hash)
    
        config = [
            'ip ssh pubkey-chain',
            '{} {}'.format(target_type, target_value),
            'key-hash {}'.format(formatted_key_hash)
        ]

        try:
            device.configure(config, timeout=30)
            
        except SubCommandFailure as e:
            log.error("Key-hash configuration failed: {}".format(str(e)))
            raise SubCommandFailure("Failed to configure SSH public key chain (key-hash) for {} {} on device {}. Error:\n{}".format(target_type, target_value, device, e))


def unconfigure_ip_ssh_pubkey_chain(device, username=None, server=None):
    """ Unconfigure SSH public key chain for a user or server
        Args:
            device ('obj'): Device object
            username ('str', optional): Username to remove from SSH public key authentication
            server ('str', optional): Server IP address to remove from SSH public key authentication
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    # Validate that either username or server is provided, but not both
    if not username and not server:
        raise SubCommandFailure("Either username or server must be provided")
    if username and server:
        raise SubCommandFailure("Cannot provide both username and server, choose one")

    # Determine the target (username or server)
    target_type = "username" if username else "server"
    target_value = username if username else server

    log.debug("Unconfiguring SSH public key chain for {} {}".format(target_type, target_value))

    config = [
        'ip ssh pubkey-chain',
        'no {} {}'.format(target_type, target_value)
    ]

    try:
        device.configure(config)
        
    except SubCommandFailure as e:
        raise SubCommandFailure("Failed to unconfigure SSH public key chain for {} {} on device {}. Error:\n{}".format(target_type, target_value, device, e))


def configure_ip_ssh_stricthostkeycheck(device, accept_new=False):
    """ Configure ip ssh stricthostkeycheck with optional accept-new
        Args:
            device ('obj'): Device object
            accept_new ('bool', optional): Enable accept-new option. Default is False.
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = ""
    if accept_new:
        cmd = 'ip ssh stricthostkeycheck accept-new'
        log.debug("Configuring SSH strict host key checking accept-new on device {}".format(device))
    else:
        cmd = 'ip ssh stricthostkeycheck'
        log.debug("Configuring SSH strict host key checking on device {}".format(device))
    
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        log.error("Failed to configure SSH strict host key checking on device {}. Error: {}".format(device, e))
        raise SubCommandFailure("Failed to configure ip ssh stricthostkeycheck on device {}. Error:\n{}".format(device, e))


def unconfigure_ip_ssh_stricthostkeycheck(device, accept_new=False):
    """ Unconfigure ip ssh stricthostkeycheck with optional accept-new
        Args:
            device ('obj'): Device object
            accept_new ('bool', optional): Unconfigure accept-new option. Default is False.
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = ""
    if accept_new:
        cmd = 'no ip ssh stricthostkeycheck accept-new'
        log.debug("Unconfiguring SSH strict host key checking accept-new on device {}".format(device))
    else:
        cmd = 'no ip ssh stricthostkeycheck'
        log.debug("Unconfiguring SSH strict host key checking on device {}".format(device))
    
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        log.error("Failed to unconfigure SSH strict host key checking on device {}. Error: {}".format(device, e))
        raise SubCommandFailure("Failed to unconfigure ip ssh stricthostkeycheck on device {}. Error:\n{}".format(device, e))
