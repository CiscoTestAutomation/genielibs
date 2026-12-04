
import logging
from collections.abc import Mapping
from contextlib import contextmanager
from ipaddress import ip_address
import re
import shlex
import time

from genie.utils.timeout import Timeout

from unicon.core.errors import UniconBackendDecodeError
from unicon.core.errors import ConnectionError


log = logging.getLogger(__name__)

SOCAT_PROTOCOLS = ('TCP4', 'TCP6', 'UDP4', 'UDP6')
# An optional trailing dot marks an absolute DNS name, e.g. 'fileserver.example.com.'
# Underscores are accepted because /etc/hosts and lab DNS names may contain them.
# Patterns are used with fullmatch(), so a trailing newline is never accepted.
_SOCAT_HOSTNAME_RE = re.compile(
    r'(?=.{1,253}\.?\Z)[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?'
    r'(?:\.[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?)*\.?')
# IPv6 zone IDs are interface names or numeric indexes.
_SOCAT_SCOPE_ID_RE = re.compile(r'[A-Za-z0-9_.-]{1,64}')


def _validate_system_ready_timing(max_time, check_interval):
    """Normalize positive integer readiness timings, or raise ValueError."""
    try:
        if any(isinstance(value, bool) or not isinstance(value, (int, str))
               for value in (max_time, check_interval)):
            raise ValueError
        max_time = int(max_time)
        check_interval = int(check_interval)
        if max_time <= 0 or check_interval <= 0:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("System ready timeout and interval must be positive integers") from None
    return max_time, check_interval


def _request_system_shell_recovery_timeout(timeout):
    """Return a bounded timeout for exception-path prompt recovery."""
    try:
        timeout = float(timeout)
    except (TypeError, ValueError):
        timeout = 10
    return min(max(timeout, 1), 10)


def get_tftp_server_address(device):
    """Select a TFTP server address from the device testbed.

    TFTP services with an ``order`` value take precedence, with the lowest
    numeric order selected first. The function then falls back to an unordered
    TFTP service, a server using the legacy top-level ``protocol: tftp`` form,
    and finally the address of the legacy server named ``tftp``.

    Args:
        device (obj): Device whose testbed server data should be searched.

    Returns:
        str: Selected TFTP server address, or an empty string when unavailable.
    """
    servers = getattr(getattr(device, 'testbed', None), 'servers', {}) or {}
    if not isinstance(servers, Mapping):
        return ''

    ordered_servers = []
    unordered_servers = []
    legacy_servers = []

    for server in servers.values():
        address = server.get('address')
        if not address:
            continue

        tftp_services = [
            service for service in (server.get('services', {}) or {}).values()
            if service.get('protocol') == 'tftp'
        ]
        for service in tftp_services:
            order = service.get('order')
            if order is None:
                unordered_servers.append(address)
            else:
                ordered_servers.append((order, address))

        if not tftp_services and server.get('protocol') == 'tftp':
            legacy_servers.append(address)

    if ordered_servers:
        def order_key(server):
            order = server[0]
            try:
                return (0, float(order))
            except (TypeError, ValueError):
                return (1, str(order))

        ordered_servers.sort(key=order_key)
        return ordered_servers[0][1]

    if unordered_servers:
        return unordered_servers[0]

    if legacy_servers:
        return legacy_servers[0]

    return servers.get('tftp', {}).get('address', '')


def get_recovery_tftp_server(device):
    """Get the clean recovery TFTP server, falling back to testbed services.

    Args:
        device (obj): Device containing clean and testbed server data.

    Returns:
        str: Recovery TFTP server name or address, or an empty string when no
            TFTP server is available.
    """
    clean = getattr(device, 'clean', None)
    if not isinstance(clean, Mapping):
        clean = {}

    recovery = clean.get('device_recovery', {}) or {}
    if not isinstance(recovery, Mapping):
        recovery = {}

    tftp_boot = recovery.get('tftp_boot', {}) or {}
    if not isinstance(tftp_boot, Mapping):
        tftp_boot = {}

    tftp_server = tftp_boot.get('tftp_server', '')
    if tftp_server:
        log.info(
            'Using recovery TFTP server %s from clean data for device %s',
            tftp_server, device.name)
        return tftp_server

    log.warning(
        'No recovery TFTP server found in clean data for device %s; '
        'falling back to testbed services', device.name)
    return get_tftp_server_address(device)


@contextmanager
def ensure_connection(device):
    connected = False
    try:
        if len(device.connections):
            # ensure connections are defined, otherwise cannot connect
            # instantiate device connection object
            try:
                device.connect()
                connected = True
                yield device
            except Exception:
                log.error(f'Unable to connect to {device}')
                yield
    finally:
        if connected:
            try:
                device.disconnect()
            except Exception as e:
                log.debug(e)


def connect_to_device(device, timeout=30):
    """Connect to device
    Args:
        device('obj'): device object
        timeout('int'): connection timeout in seconds
    """
    try:
        log.info(f'Connecting to device {device.name}')
        device.connect(connection_timeout=timeout, settings=dict(GRACEFUL_DISCONNECT_WAIT_SEC=0, POST_DISCONNECT_WAIT_SEC=0))
        return True
    except Exception:
        return False

def verify_device_connection(device, timeout=60, interval=10, send_line_count=3):
    """Connect to device and if it fails, check the buffer for ASCII characters
    Args:
        device('obj'): device object
        timeout('int'): connection timeout in seconds
        interval('int'): interval in seconds to check the buffer
        send_line_count('int'): number of lines to send to device spawn
    """
    try:
        log.info(f'Connecting to device {device.name}')
        device.connect(connection_timeout=10, settings=dict(GRACEFUL_DISCONNECT_WAIT_SEC=0, POST_DISCONNECT_WAIT_SEC=0))
        return True
    except UniconBackendDecodeError as e:
        log.error(f'Could not connect to device {device.name} due to console speed mismatch.')
        device.destroy()
        raise e
    except Exception as e:
        # make sure to disconnect before try to setup connection 
        log.error(f'Could not connect to device {device.name} due to {e}.')
        log.info('Checking the buffer for ASCII characters')
        # if connection failed we need to destroy connection otherwise if we try to device.disconnect()
        # and setup_connection() we will get device is already connected.
        device.destroy()
        device.instantiate()
        device.setup_connection()
        timeout = Timeout(max_time=timeout, interval=interval, disable_log=True)
        while timeout.iterate():
            for _ in range(send_line_count):
                device.spawn.sendline()
            device.spawn.read_update_buffer()
            output = device.spawn.buffer
            # Strip telnet connection banner
            output = re.sub(r"Trying [\d\.]+.*?\s*", '', output)
            output = re.sub(r"Connected to [\d\.]+\.\r\r\nEscape character is '\^]'\.\r\r\n", '', output)
        
            # Reject if output looks like escape sequences (e.g., \x86\xfe)
            # Accept if it has readable text (letters, numbers, punctuation excluding backslash patterns)
            if output:
                # Filter ASCII chars and check for consecutive alphanumeric sequences (words)
                ascii_chars = ''.join(char for char in output if ord(char) < 128)
                # Look for at least 5 consecutive letters (a real word, not hex like "xfe")
                if ascii_chars and re.search(r'[a-zA-Z]{5,}', ascii_chars):
                    log.info(f'ASCII characters {ascii_chars} found in the buffer: {output}')
                    device.destroy()
                    return True
                else:
                    log.warning(f'Buffer contains non-ASCII or escape sequences: {output}')
                    timeout.sleep()
        device.destroy()
        raise ConnectionError(f'Could not connect to device {device.name} .')



def get_terminal_server(device):
    """Get terminal server info from testbed
    Args:
        device('obj'): device object
    return:
        terminal_server_info('dict'): dictionary of terminal servers info
    """
    if hasattr(device, 'peripherals') and 'terminal_server' in device.peripherals:
        return device.peripherals['terminal_server']
    else:
        return {}


def get_lines(terminal_server_lines):
    """Get lines from terminal server info
    Args:
       terminal_server_info('dict'): dictionary of terminal servers info
    return:
        lines('list'): list of line numbers
    """
    lines = []
    for line in terminal_server_lines:
        if isinstance(line, dict) and line.get('line'):
            lines.append(line['line'])
        else:
            lines.append(line)
    return lines


def get_speed(terminal_servers):
    """Get speed from terminal server info
    Args:
       terminal_server_info('dict'): dictionary of terminal servers info
    return:
        speed(int): speed defined in the testbed for the terminal serve line
    """
    for terminal_server, terminal_server_lines in terminal_servers.items():
        for line in terminal_server_lines:
            if isinstance(line, dict) and line.get('speed'):
                return line['speed']
 
 
def device_connection_provider_connect(device):
    """ Connect to device
    Args:
        device('obj'): device object
    """
    device.sendline()
    device.connection_provider.connect()


_SYSLOG_MONTHS = {'jan', 'feb', 'mar', 'apr', 'may', 'jun',
                  'jul', 'aug', 'sep', 'oct', 'nov', 'dec'}


def _is_syslog_line(line):
    """Return True if line looks like a syslog message that should be stripped."""
    stripped = line.strip().lstrip('.*')
    parts = stripped.split()
    if len(parts) >= 1 and parts[0].lower() in _SYSLOG_MONTHS:
        return True
    if '%' in line and '-' in line:
        if re.search(r'%[A-Z_]+-\d+-[A-Z_]+:', line):
            return True
    return False


def get_socat_relay_args(remote_ip, remote_port, protocol='TCP4'):
    """Validate a socat relay target and build its socat address arguments.

    The result is interpolated into proxy shell commands, so every part is
    validated here before any command runs.

    Args:
        remote_ip (str): Relay target IPv4/IPv6 address or hostname. IPv6 zone
            IDs are accepted, e.g. 'fe80::1%eth0'.
        remote_port (int or str): Relay target port, 1-65535. Strings must be
            plain decimal; bools and floats are rejected.
        protocol (str): One of TCP4, TCP6, UDP4, UDP6, any case
            (default: TCP4).

    Returns:
        str: socat address arguments, e.g.
            'TCP4-LISTEN:0,reuseaddr,fork TCP4:10.1.1.1:80'. IPv6 targets are
            bracketed.

    Raises:
        ValueError: if protocol, remote_ip or remote_port is invalid.
    """
    protocol = str(protocol).upper()
    if protocol not in SOCAT_PROTOCOLS:
        raise ValueError(f'Unsupported socat protocol: {protocol!r}')

    try:
        address = ip_address(str(remote_ip))
    except ValueError:
        host = str(remote_ip)
        if not _SOCAT_HOSTNAME_RE.fullmatch(host):
            raise ValueError(f'Invalid remote address: {remote_ip!r}') from None
    else:
        scope_id = getattr(address, 'scope_id', None)
        if scope_id is not None and not _SOCAT_SCOPE_ID_RE.fullmatch(scope_id):
            raise ValueError(f'Invalid remote address: {remote_ip!r}')
        host = f'[{address}]' if address.version == 6 else str(address)

    # ints are checked by value: str() of an int subclass (e.g. IntEnum) may
    # not be its digits.
    if (isinstance(remote_port, bool)
            or not ((isinstance(remote_port, int) and remote_port > 0)
                    or (isinstance(remote_port, str)
                        and re.fullmatch(r'[1-9][0-9]*', remote_port)))
            or int(remote_port) > 65535):
        raise ValueError(f'Invalid remote port: {remote_port!r}')

    return (f'{protocol}-LISTEN:0,reuseaddr,fork '
            f'{protocol}:{host}:{int(remote_port)}')


def get_socat_relay_owner_check(pid, socat_args):
    """Build a shell test that is true only while a PID runs exactly this relay.

    Used before killing a relay so that a PID reused by another process after
    the relay exited is never killed. The process command line is compared
    with the expected 'socat <socat_args>' read from /proc/<pid>/cmdline.
    stderr is redirected before the input, so a PID that has exited makes the
    test false quietly.

    Args:
        pid (int or str): Positive int or decimal string PID, or the shell
            variable reference '$p' when the PID is only known inside the
            shell command.
        socat_args (str): Arguments returned by get_socat_relay_args.

    Returns:
        str: Shell test expression, e.g. '[ "$(tr ...)" = 'socat ...' ]'.

    Raises:
        ValueError: if pid is not a positive integer or '$p'.
    """
    if pid != '$p':
        if (isinstance(pid, bool)
                or not ((isinstance(pid, int) and pid > 0)
                        or (isinstance(pid, str)
                            and re.fullmatch(r'[1-9][0-9]*', pid)))):
            raise ValueError(f'Invalid PID: {pid!r}')
        pid = int(pid)
    expected = shlex.quote(f'socat {socat_args} ')
    return (f"[ \"$(tr '\\0' ' ' 2>/dev/null <\"/proc/{pid}/cmdline\")\" = "
            f"{expected} ]")


def stop_proxy_relay(proxy_device, relay):
    """Stop a socat relay on a proxy, logging instead of raising on failure.

    Teardown must not hide the result of the transfer the relay served, so
    errors are logged as warnings.

    Args:
        proxy_device (obj): Proxy device the relay runs on.
        relay (dict or None): 'socat_pid' plus the 'remote_ip', 'remote_port'
            and 'protocol' the relay was started with. The target lets
            stop_socat_relay skip a PID reused by another process. Nothing is
            done when None.

    Returns:
        None
    """
    if not relay:
        return
    try:
        proxy_device.api.stop_socat_relay(**relay)
    except Exception:
        log.warning('Failed to stop proxy relay %s', relay.get('socat_pid'),
                    exc_info=True)
