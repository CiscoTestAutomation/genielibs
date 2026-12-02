"""SIPp execution APIs for Linux hosts."""

import ipaddress
import re
import shlex

from unicon.core.errors import SubCommandFailure


_SCENARIO_PATTERN = re.compile(r'^[A-Za-z0-9_.-]+$')
_PROCESS_PATTERN = re.compile(r'^[A-Za-z0-9_.+-]+$')


def _validate_scenario(scenario):
    if not isinstance(scenario, str) or not _SCENARIO_PATTERN.fullmatch(scenario):
        raise ValueError(f'Invalid SIPp scenario name: {scenario!r}')


def start_sipp_server(
    device,
    working_directory,
    scenario,
    bind_address,
    bind_port=5060,
    remote_address=None,
    timeout=30,
    command_timeout=15,
):
    """Start a SIPp UAS in the background.

    Args:
        device: Connected Linux device.
        working_directory (str): Directory containing the scenario XML.
        scenario (str): Scenario filename stem, without ``.xml``.
        bind_address (str): Local IPv4 address to bind.
        bind_port (int): Local SIP port.
        remote_address (str): Optional IPv4 address and port for SIPp ``-rsa``.
        timeout (int): SIPp scenario timeout.
        command_timeout (int): pyATS command timeout.

    Returns:
        str: Command output.
    """
    _validate_scenario(scenario)
    bind_address = str(ipaddress.IPv4Address(bind_address))
    if not 1 <= int(bind_port) <= 65535 or int(timeout) <= 0:
        raise ValueError('bind_port must be 1-65535 and timeout must be positive')
    rsa_option = ''
    if remote_address:
        address, separator, port = remote_address.rpartition(':')
        if not separator or not 1 <= int(port) <= 65535:
            raise ValueError('remote_address must be an IPv4 address and port')
        rsa_option = f' -rsa {ipaddress.IPv4Address(address)}:{int(port)}'

    command = (
        f'cd {shlex.quote(working_directory)} && sipp -bg '
        f'-sf {shlex.quote(scenario)}.xml -i {bind_address} '
        f'-p {int(bind_port)}{rsa_option} -timeout {int(timeout)} -nostdin'
    )
    try:
        return device.execute(command, timeout=command_timeout)
    except SubCommandFailure as error:
        raise SubCommandFailure(
            f'Failed to start SIPp server scenario {scenario}: {error}'
        ) from error


def run_sipp_client(
    device,
    working_directory,
    scenario,
    bind_address,
    server_address,
    bind_port=5060,
    server_port=5060,
    service='2001',
    transport=None,
    call_count=1,
    timeout=35,
    command_timeout=None,
):
    """Run a SIPp UAC scenario in the foreground and return its output.

    Args:
        device: Connected Linux device.
        working_directory (str): Directory containing the scenario XML.
        scenario (str): Scenario filename stem, without ``.xml``.
        bind_address (str): Local IPv4 address to bind.
        server_address (str): Remote SIP server IPv4 address.
        bind_port (int): Local SIP port.
        server_port (int): Remote SIP port.
        service (str): SIP service name passed to SIPp ``-s``.
        transport (str): Optional SIPp transport mode, such as ``un``.
        call_count (int): Number of calls to initiate.
        timeout (int): SIPp scenario timeout.
        command_timeout (int): pyATS command timeout; defaults to SIPp timeout + 30.

    Returns:
        str: SIPp client output, including ``sipp_exit`` status.
    """
    _validate_scenario(scenario)
    bind_address = str(ipaddress.IPv4Address(bind_address))
    server_address = str(ipaddress.IPv4Address(server_address))
    if not 1 <= int(bind_port) <= 65535 or not 1 <= int(server_port) <= 65535:
        raise ValueError('bind_port and server_port must be 1-65535')
    if not isinstance(service, str) or not re.fullmatch(r'[A-Za-z0-9_.+-]+', service):
        raise ValueError(f'Invalid SIP service name: {service!r}')
    if transport is not None and not re.fullmatch(r'[A-Za-z0-9]+', transport):
        raise ValueError(f'Invalid SIPp transport mode: {transport!r}')
    if int(call_count) <= 0 or int(timeout) <= 0:
        raise ValueError('call_count and timeout must be positive')

    transport_option = f' -t {transport}' if transport else ''
    command = (
        f'cd {shlex.quote(working_directory)} && sipp '
        f'-sf {shlex.quote(scenario)}.xml -i {bind_address} '
        f'-p {int(bind_port)} -s {service} {server_address}:{int(server_port)}'
        f'{transport_option} -m {int(call_count)} -timeout {int(timeout)}; '
        'echo "sipp_exit:$?"'
    )
    command_timeout = int(command_timeout or int(timeout) + 30)
    try:
        return device.execute(command, timeout=command_timeout)
    except SubCommandFailure as error:
        raise SubCommandFailure(
            f'Failed to run SIPp client scenario {scenario}: {error}'
        ) from error


def terminate_process_by_name(device, process_name, signal_number=9, timeout=20):
    """Terminate a process by exact name and validate the termination status.

    Args:
        device: Connected Linux device.
        process_name (str): Exact process name.
        signal_number (int): Signal number to send.
        timeout (int): pyATS command timeout.

    Returns:
        str: Command output.

    Raises:
        SubCommandFailure: If the command fails, its status marker is missing,
            or ``killall`` returns a non-zero status. An absent process is
            treated as a failure.
    """
    if not isinstance(process_name, str) or not _PROCESS_PATTERN.fullmatch(process_name):
        raise ValueError(f'Invalid process name: {process_name!r}')
    if not 1 <= int(signal_number) <= 64:
        raise ValueError('signal_number must be between 1 and 64')
    command = (
        f'killall -{int(signal_number)} -- {shlex.quote(process_name)} '
        '2>&1; status=$?; echo "killall_status:$status"; echo done'
    )
    try:
        output = device.execute(command, timeout=timeout)
    except SubCommandFailure as error:
        raise SubCommandFailure(
            f'Failed to terminate process {process_name}: {error}'
        ) from error

    status_match = re.search(r'(?m)^killall_status:(\d+)\s*$', output or '')
    if not status_match:
        raise SubCommandFailure(
            f'Could not determine killall status for process {process_name}: '
            f'{output}'
        )
    status = int(status_match.group(1))
    if status != 0:
        raise SubCommandFailure(
            f'Failed to terminate process {process_name}; '
            f'killall exited with status {status}: {output}'
        )
    return output
