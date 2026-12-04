
import re
import uuid
import shlex
import logging
from time import sleep

from unicon.eal.dialogs import Dialog

from genie.libs.sdk.libs.utils.utils import (
    get_socat_relay_args, get_socat_relay_owner_check)


log = logging.getLogger(__name__)


def socat_relay(device, remote_ip, remote_port, protocol='TCP4'):
    """ Setup UDP/TCP relay using 'socat' command.

    Args:
        device (obj): Device object (optional)
        remote_ip (str): remote IP address or hostname
        remote_port (int or str): remote port 1-65535; strings must be plain decimal
        protocol (str): one of TCP4, TCP6, UDP4, UDP6 (default: TCP4)

    Returns:
        int or None: Proxy port, or None when relay setup fails.

    Raises:
        ValueError: if protocol, remote_ip or remote_port is invalid
    """
    relay = start_socat_relay(device, remote_ip, remote_port, protocol)
    return relay[0] if relay else None


def start_socat_relay(device, remote_ip, remote_port, protocol='TCP4'):
    """ Setup UDP/TCP relay using 'socat' command.

    Args:
        device (obj): Device object (optional)
        remote_ip (str): remote IP address or hostname
        remote_port (int or str): remote port 1-65535; strings must be plain decimal
        protocol (str): one of TCP4, TCP6, UDP4, UDP6 (default: TCP4)

    Returns:
        tuple: `(proxy_port, socat_pid)` as ints when setup succeeds.
        None: When relay setup fails.

    Raises:
        ValueError: if protocol, remote_ip or remote_port is invalid
    """
    socat_args = get_socat_relay_args(remote_ip, remote_port, protocol)
    socat_command = shlex.join(['socat', *socat_args.split(' ')])

    # The PID is read from a file unique to this launch, so stale shell output
    # or other identical relays on a shared proxy can't be mistaken for ours.
    token = uuid.uuid4().hex
    pid_file = shlex.quote(f'/tmp/genie-socat-{token}.pid')
    socat_pid = proxy_port = None
    try:
        # stdio is detached so a relay that is never stopped does not hold the session PTY.
        # That also hides the shell's error for a missing socat, so check for it
        # first. The message is split so the echoed command never matches.
        device.execute(
            'command -v socat >/dev/null 2>&1 || echo "socat: command" "not found"; '
            f'{socat_command} </dev/null >/dev/null 2>&1 & '
            f'printf "%s %s\\n" {token} "$!" > {pid_file}',
            error_pattern=['command not found'])

        for _ in range(5):
            sleep(1)
            if not socat_pid:
                # Interactive shells can return lines as '\r\n\r<text>', which defeats '^' anchors.
                output = (device.execute(f'cat {pid_file}') or '').replace('\r', '')
                m = re.search(rf'^{token} (\d+)\s*$', output, re.MULTILINE)
                if not m:
                    continue
                socat_pid = int(m.group(1))

            # Confirms the PID is our socat and finds its ephemeral listen port, e.g.
            # tcp   0   0 0.0.0.0:43758   0.0.0.0:*   LISTEN   11614/socat
            output = (device.execute(
                f"tr '\\0' ' ' </proc/{socat_pid}/cmdline; echo; "
                f'netstat -anp 2>/dev/null | grep -w {socat_pid}/socat') or '').replace('\r', '')
            if not re.search(rf'^socat {re.escape(socat_args)}\s*$', output, re.MULTILINE):
                continue
            m = re.search(
                rf'^(?:tcp|udp)6?\s+\d+\s+\d+\s+\S+:(\d+)\s+\S+\s+(?:LISTEN\s+)?{socat_pid}/socat',
                output, re.MULTILINE)
            if m:
                proxy_port = int(m.group(1))
                break
    except Exception:
        log.error('Could not setup port relay via proxy', exc_info=True)
    finally:
        cleanup = f'rm -f {pid_file}'
        if not proxy_port:
            # Kill only the PID recorded for this launch, and only while it is still
            # this exact relay (the PID may have been reused); needs no command output.
            cleanup = (
                f'p=$(sed -n "s/^{token} //p" {pid_file} 2>/dev/null); '
                f'[ -n "$p" ] && {get_socat_relay_owner_check("$p", socat_args)} && '
                f'kill "$p"; {cleanup}')
        try:
            device.execute(cleanup)
        except Exception:
            log.warning('Proxy relay cleanup command failed: %s', cleanup,
                        exc_info=True)

    if not proxy_port:
        log.error('Could not setup port relay via proxy')
        return

    return proxy_port, socat_pid


def stop_socat_relay(device, socat_pid, remote_ip=None, remote_port=None,
                     protocol='TCP4'):
    """  Stop the relay process by killing the PID

    When remote_ip and remote_port are given, the PID is killed only while it is
    still the socat relay started for that target, so a reused PID is not killed.

    Args:
        device (obj): Device object
        socat_pid (int or str): Process ID for socat process, as a positive int
            or a decimal string
        remote_ip (str, optional): Relay target passed to start_socat_relay
        remote_port (int or str, optional): Relay target port passed to
            start_socat_relay
        protocol (str, optional): Relay protocol passed to start_socat_relay
            (default: TCP4)

    Returns:
        None

    Raises:
        ValueError: if socat_pid is not a positive integer (bools and floats are
            rejected), only one of remote_ip and remote_port is given, or the
            relay target is invalid. Nothing is executed.
    """
    if (isinstance(socat_pid, bool)
            or not ((isinstance(socat_pid, int) and socat_pid > 0)
                    or (isinstance(socat_pid, str)
                        and re.fullmatch(r'[1-9][0-9]*', socat_pid)))):
        raise ValueError(f'Invalid socat PID: {socat_pid!r}')
    pid = int(socat_pid)
    if (remote_ip is None) != (remote_port is None):
        raise ValueError('remote_ip and remote_port must be given together')

    command = f'kill {pid}'
    if remote_ip is not None:
        socat_args = get_socat_relay_args(remote_ip, remote_port, protocol)
        command = f'{get_socat_relay_owner_check(pid, socat_args)} && {command}'

    dialog = Dialog([
        [r'.*?\[\d+].\s+Exit.*', 'sendline()', None, True, False]
    ])
    device.execute(command, reply=dialog)
