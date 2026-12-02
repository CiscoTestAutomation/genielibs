"""Utility type functions that do not fit into another category"""

# Python
import os
import ssl
import ast
import socket
import logging
import re
import json
import jinja2
import shlex
import subprocess
import time
import random
import copy
import operator
import psutil
import pathlib
import glob
import math
import threading
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor

from time import strptime
from datetime import datetime
from netaddr import IPAddress, INET_ATON
from ipaddress import IPv4Interface, ip_address, ip_interface
from urllib.parse import urlparse, urlsplit, urlunsplit
from functools import wraps


# pyATS
from pyats.easypy import runtime
from pyats.utils.email import EmailMsg
from pyats.utils.fileutils import FileUtils
from pyats.utils.secret_strings import to_plaintext
from pyats.datastructures.logic import Not
from pyats.datastructures import ListDict
from pyats.aetest.utils.interaction import WebInteraction
from pyats.async_ import pcall
from pyats.log.utils import banner

# Genie
from genie.abstract import Lookup
from genie.utils.config import Config
from genie.utils.diff import Diff
from genie.utils.timeout import Timeout
from genie.conf.base import Device
from genie.utils import Dq
from genie.libs.sdk.libs.utils.normalize import merge_dict
from genie.libs.sdk.libs.utils.utils import connect_to_device, get_terminal_server, get_lines, ensure_connection, get_speed, \
                                            device_connection_provider_connect, verify_device_connection, \
                                            stop_proxy_relay
from genie.libs.sdk.powercycler import powercyclers
from genie.libs.sdk.powercycler.base import PowerCycler
from genie.libs.sdk.apis.server_route_lookup import (
    find_server_route_for_device_ip,
)
from genie.metaparser.util.exceptions import SchemaEmptyParserError
from genie.libs.filetransferutils import FileServer
from genie.libs.filetransferutils.bases.fileutils import redact_url_credentials
from genie.libs.filetransferutils.exceptions import TimeLimitExceededOnFileTransfer

# unicon
from unicon.eal.dialogs import Dialog, Statement
from unicon.core.errors import ConnectionError
from unicon.plugins.generic.statements import default_statement_list
from unicon import Connection
from unicon.core.errors import SubCommandFailure, UniconBackendDecodeError

log = logging.getLogger(__name__)


def _runtime_proxy_get(value, key, default=None):
    """Read a key from mapping-like or attribute-based proxy metadata."""
    if value is None:
        return default
    if hasattr(value, 'get'):
        return value.get(key, default)
    return getattr(value, key, default)


def _runtime_proxy_names(value):
    """Normalize configured proxy names while preserving their order."""
    if isinstance(value, str):
        value = value.split(',')
    if not isinstance(value, (list, tuple)):
        return []
    return list(dict.fromkeys(
        str(name).strip() for name in value if str(name).strip()))


def _runtime_proxy_ordered_services(server):
    """Return a server's SSH proxy services in configured order."""
    services = _runtime_proxy_get(server, 'services', {}) or {}
    if not isinstance(services, Mapping):
        return []
    matches = []
    for index, (name, service) in enumerate(services.items()):
        application = _runtime_proxy_get(service, 'application')
        protocol = _runtime_proxy_get(service, 'protocol')
        if application != 'proxy' or protocol != 'ssh':
            continue
        order = _runtime_proxy_get(service, 'order')
        matches.append((order if isinstance(order, int) else float('inf'),
                        index, name, service))
    matches.sort(key=lambda item: item[:2])
    return [(name, service) for _, _, name, service in matches]


def _runtime_proxy_metadata_candidates(servers):
    """Return proxy server names ordered by service metadata and insertion."""
    candidates = []
    for index, (name, server) in enumerate(servers.items()):
        services = _runtime_proxy_ordered_services(server)
        if not services:
            continue
        order = _runtime_proxy_get(services[0][1], 'order')
        candidates.append((order if isinstance(order, int) else float('inf'),
                           index, name))
    candidates.sort()
    return [name for _, _, name in candidates]


def _runtime_proxy_candidate_plan(device, fallback_proxy, servers):
    """Build route scope and exact non-route fallback tiers for a device."""
    testbed = _runtime_proxy_get(device, 'testbed')
    testbed_custom = _runtime_proxy_get(testbed, 'custom', {}) or {}
    devices = _runtime_proxy_get(testbed, 'devices', {}) or {}
    device_custom = _runtime_proxy_get(device, 'custom', {}) or {}
    testbed_config = _runtime_proxy_get(
        testbed_custom, 'proxy_selection', {}) or {}
    device_config = _runtime_proxy_get(
        device_custom, 'proxy_selection', {}) or {}
    global_candidates = _runtime_proxy_names(
        _runtime_proxy_get(testbed_config, 'candidates', []))
    device_candidates = _runtime_proxy_names(
        _runtime_proxy_get(device_config, 'candidates', []))
    configured = list(dict.fromkeys(device_candidates + global_candidates))
    metadata = _runtime_proxy_metadata_candidates(servers)
    rack = _runtime_proxy_get(device_custom, 'rack')
    row = _runtime_proxy_get(device_custom, 'row')

    rack_matches = [
        name for name in metadata
        if rack and _runtime_proxy_get(
            _runtime_proxy_get(servers[name], 'custom', {}) or {}, 'rack'
        ) == rack
    ]
    row_matches = [
        name for name in metadata
        if row and _runtime_proxy_get(
            _runtime_proxy_get(servers[name], 'custom', {}) or {}, 'row'
        ) == row
    ]
    default = ['proxy'] if 'proxy' in servers else []
    current_name = str(fallback_proxy) if fallback_proxy is not None else None
    current = [current_name] if (
        current_name in servers or current_name in devices) else []
    route_candidates = list(dict.fromkeys(
        configured + metadata + rack_matches + row_matches + default +
        current))
    # Metadata-only discoveries remain route scope. Without route evidence,
    # preserve the current static choice first, then honor only explicitly
    # configured candidates before related rack/row/default fallbacks.
    fallbacks = list(dict.fromkeys(
        current + configured + rack_matches + row_matches + default))
    return route_candidates, fallbacks


def _runtime_proxy_device(device, name, server_converter=None):
    """Resolve a proxy name to a generated server device or testbed device."""
    try:
        converter = server_converter
        if converter is None:
            converter = device.api.convert_server_to_linux_device
        proxy = converter(name)
    except Exception:
        proxy = None
    if proxy is None:
        proxy = (_runtime_proxy_get(
            _runtime_proxy_get(device, 'testbed'), 'devices', {}) or {}
        ).get(name)
    return proxy


def _runtime_proxy_is_connected(proxy):
    """Return whether a proxy reports an active connection."""
    check = getattr(proxy, 'is_connected', None)
    if callable(check):
        try:
            return check() is True
        except Exception:
            return False
    return getattr(proxy, 'connected', False) is True


def _runtime_proxy_disconnect(proxy):
    """Best-effort disconnect a rejected runtime proxy candidate."""
    try:
        proxy.disconnect()
    except Exception:
        pass


def _runtime_proxy_target_port(device):
    """Return the active SSH target port for a device, defaulting to 22."""
    connections = _runtime_proxy_get(device, 'connections', {}) or {}
    via = _runtime_proxy_get(device, 'via')
    if via and via in connections:
        connection = connections[via]
        protocol = str(
            _runtime_proxy_get(connection, 'protocol', '')).lower()
        value = _runtime_proxy_get(connection, 'port')
        if value and (protocol == 'ssh' or str(via).lower() == 'ssh'):
            return int(value)
    for name, connection in connections.items():
        if (name != 'defaults' and
                str(_runtime_proxy_get(
                    connection, 'protocol', '')).lower() == 'ssh' and
                _runtime_proxy_get(connection, 'port')):
            return int(_runtime_proxy_get(connection, 'port'))
    return 22


def _runtime_proxy_freeze(value):
    """Convert nested proxy metadata into a stable, hashable cache value."""
    if isinstance(value, Mapping):
        return tuple(
            (key, _runtime_proxy_freeze(item))
            for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return tuple(_runtime_proxy_freeze(item) for item in value)
    try:
        hash(value)
    except TypeError:
        return repr(value)
    return value


def _runtime_proxy_cache_state(device, cache=None, create=True):
    """Return initialized caller- or device-owned runtime proxy cache state."""
    if cache is not None:
        state = cache
    elif create:
        state = device.__dict__.setdefault('_runtime_proxy_cache', {})
    else:
        state = device.__dict__.get('_runtime_proxy_cache')
    if state is not None:
        state.setdefault('selected', {})
        state.setdefault('negative', {})
    return state


def _runtime_proxy_selection_key(
        device, management_ips, route_candidates, servers, target_port,
        target_probe, timeout, probe_fallback):
    """Build the cache key for all inputs that affect proxy selection."""
    metadata = {
        name: {
            key: _runtime_proxy_get(servers[name], key)
            for key in ('address', 'services', 'management', 'interfaces',
                        'custom', 'credentials')
        }
        for name in route_candidates if name in servers
    }
    return (
        id(_runtime_proxy_get(device, 'testbed')),
        _runtime_proxy_get(device, 'name'),
        tuple(management_ips), tuple(route_candidates), target_port,
        target_probe, timeout, probe_fallback,
        _runtime_proxy_freeze(metadata),
    )


def _runtime_proxy_route_order(
        device, management_ips, route_candidates, servers):
    """Order route-matched candidates by address, prefix, and candidate."""
    matches = []
    route_matches = {}
    for address_index, management_ip in enumerate(management_ips):
        for candidate_index, name in enumerate(route_candidates):
            if name not in servers:
                continue
            match = find_server_route_for_device_ip(
                device, management_ip, {name: servers[name]})
            if match:
                matches.append((address_index, -match['prefix_length'],
                                candidate_index, name, management_ip, match))
    matches.sort()
    ordered = []
    for _, _, _, name, management_ip, match in matches:
        if name not in route_matches:
            ordered.append(name)
            route_matches[name] = (management_ip, match)
    return ordered, route_matches


def _log_runtime_proxy_selection_decision(device, result, logger):
    """Log one concise diagnostic record for a completed proxy decision."""
    logger.info(
        "Runtime proxy decision device=%s cache=%s selected_server=%s "
        "management_ip=%s subnet=%s interface=%s connection=%s probe=%s "
        "reason=%s",
        _runtime_proxy_get(device, 'name', '<device>'),
        'hit' if result.get('cache_hit') else 'miss',
        result.get('server_name'), result.get('device_ip'),
        result.get('subnet'), result.get('interface'),
        'connected' if result.get('connected') else 'failed',
        result.get('probe_status'), result.get('reason'))


def _runtime_proxy_selection_result(
        name, proxy, route_ip, target_port, route, target_proven,
        probe_status, probes, failures, reason=None):
    """Build the stable result dictionary returned by proxy selection."""
    return {
        'server_name': name,
        'proxy_device': proxy,
        'device_ip': route_ip,
        'target_port': target_port,
        'subnet': route['subnet'] if route else None,
        'interface': route['interface'] if route else None,
        'route_match': bool(route),
        'route': route,
        'connected': True,
        'target_proven': target_proven,
        'probe_status': probe_status,
        'target_probes': probes,
        'cache_hit': False,
        'reason': reason or ('target_proven' if target_proven else (
            'route_match' if route else 'fallback')),
        'failures': list(failures),
    }


def _connectivity_result(host, port, status, method=None, output=None,
                         error=None):
    """Build the stable result shape used by the connectivity APIs."""
    return {
        'host': host,
        'port': port,
        'status': status,
        'reachable': status == 'reachable',
        'method': method,
        'output': output,
        'error': str(error) if error is not None else None,
    }


def _validate_tcp_port(port):
    """Return a validated TCP port as an integer."""
    try:
        port = int(port)
    except (TypeError, ValueError):
        raise ValueError('port must be an integer between 1 and 65535')
    if port < 1 or port > 65535:
        raise ValueError('port must be an integer between 1 and 65535')
    return port


def _validate_tcp_target(host, port):
    """Return a command-safe IP or hostname and validated TCP port."""
    if not isinstance(host, str) or not host or host != host.strip():
        raise ValueError('host must be a valid IP address or hostname')
    if host.startswith('-'):
        raise ValueError('host must not begin with "-"')

    try:
        ip_address(host)
    except ValueError:
        hostname = host[:-1] if host.endswith('.') else host
        labels = hostname.split('.')
        valid_label = re.compile(
            r'^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$')
        if (not hostname or len(hostname) > 253 or
                any(not valid_label.fullmatch(label) for label in labels)):
            raise ValueError('host must be a valid IP address or hostname')

    return host, _validate_tcp_port(port)


def _validate_probe_timeout(timeout):
    """Return a finite, positive probe timeout in seconds."""
    try:
        timeout = float(timeout)
    except (TypeError, ValueError):
        raise ValueError('timeout must be a positive number')
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('timeout must be a positive number')
    return timeout


def _format_probe_timeout(timeout):
    """Format a timeout without a redundant decimal for whole seconds."""
    timeout = float(timeout)
    return str(int(timeout)) if timeout.is_integer() else str(timeout)


def _probe_tcp_host(host, port, timeout=3):
    """Probe a TCP endpoint directly without an injected SDK device."""
    try:
        host, port = _validate_tcp_target(host, port)
    except ValueError as exc:
        return _connectivity_result(
            host, port, 'invalid_target', error=exc)

    try:
        with socket.create_connection((host, port), timeout=timeout):
            return _connectivity_result(host, port, 'reachable', 'python')
    except socket.timeout as exc:
        return _connectivity_result(
            host, port, 'timeout', 'python', error=exc)
    except (socket.gaierror, ConnectionRefusedError, OSError) as exc:
        return _connectivity_result(
            host, port, 'unreachable', 'python', error=exc)


def probe_tcp_host(device, host, port, timeout=3):
    """Probe a TCP endpoint from the local host using Python sockets.

    Args:
        device: pyATS device object. It is unused, but retained as the first
            argument so the helper can be called through ``device.api``.
        host (str): Hostname or IPv4/IPv6 address.
        port (int): TCP port number.
        timeout (float): Connection timeout in seconds.

    Returns:
        dict: A dictionary with stable ``host``, ``port``, ``status``,
            ``reachable``, ``method``, ``output``, and ``error`` keys.
            ``status`` is one of ``reachable``, ``unreachable``, ``timeout``,
            or ``invalid_target``. ``method`` is ``python`` when a connection
            is attempted; ``output`` and ``error`` are ``None`` when absent.
    """
    return _probe_tcp_host(host, port, timeout)


def probe_tcp_hosts(device, hosts, port, timeout=3, workers=None):
    """Probe one or more TCP endpoints concurrently from the local host.

    Args:
        device: pyATS device object. It is unused, but retained as the first
            argument so the helper can be called through ``device.api``.
        hosts (str or iterable): Target hostname(s) or IP address(es).
        port (int): TCP port number used for every target.
        timeout (float): Per-target connection timeout in seconds.
        workers (int, optional): Maximum concurrent socket probes. Defaults to
            the smaller of 32 and the number of targets.

    Returns:
        list: One stable result dictionary per input host, in input order.
            Each dictionary contains ``host``, ``port``, ``status``,
            ``reachable``, ``method``, ``output``, and ``error``. See
            :func:`probe_tcp_host` for status semantics.
    """
    if isinstance(hosts, str):
        hosts = [hosts]
    hosts = list(hosts or [])
    if not hosts:
        return []
    with ThreadPoolExecutor(max_workers=workers or min(32, len(hosts))) as pool:
        return list(pool.map(
            lambda host: _probe_tcp_host(host, port, timeout), hosts))


_NMAP_RESULT_MARKER = '__GENIE_NMAP_RC__'
_NC_RESULT_MARKER = '__GENIE_NC_RC__'


def _remote_connectivity_result(
        host, port, status, tool=None, command=None, stdout='', stderr='',
        error=None, elapsed=0.0):
    """Build the stable remote-probe result and its #4603 output alias."""
    stdout = str(stdout or '').strip()
    stderr = str(stderr or '').strip()
    return {
        'host': host,
        'port': port,
        'reachable': status == 'reachable',
        'status': status,
        'method': 'remote',
        'tool': tool,
        'command': command,
        'stdout': stdout,
        'stderr': stderr,
        'error': str(error) if error is not None else None,
        'elapsed': elapsed,
        'output': stdout or stderr or None,
    }


def _split_command_result(output, marker):
    """Return command diagnostics and an explicit shell result marker."""
    output = str(output or '').replace('\r\n', '\n').replace('\r', '\n')
    match = re.search(
        r'(?:^|\n){}=(\d+)(?:\n|$)'.format(re.escape(marker)), output)
    if match is None:
        return output.strip(), None
    diagnostics = (output[:match.start()] + output[match.end():]).strip()
    return diagnostics, int(match.group(1))


def _nmap_port_state(diagnostics, host, port):
    """Return a requested-port state from the target's grepable Host line."""
    target = str(host).rstrip('.').lower()
    for line in diagnostics.splitlines():
        host_record = re.match(
            r'^Host:\s+(\S+)\s+\(([^)]*)\)\s+Ports:\s+(.+)$', line)
        if host_record is None:
            continue
        reported_host, reported_name, port_fields = host_record.groups()
        reported_values = {
            reported_host.rstrip('.').lower(),
            reported_name.rstrip('.').lower(),
        }
        if target not in reported_values:
            continue
        for field in port_fields.split(','):
            parts = field.strip().split('/')
            if (len(parts) >= 3 and parts[0] == str(port) and
                    parts[2].lower() == 'tcp'):
                return parts[1].lower()
    return None


def _remote_probe_result(output, host, port, tool, command, elapsed):
    """Parse an explicit command outcome for the requested TCP port."""
    marker = _NMAP_RESULT_MARKER if tool == 'nmap' else _NC_RESULT_MARKER
    diagnostics, return_code = _split_command_result(output, marker)
    if return_code is None:
        return _remote_connectivity_result(
            host, port, 'execution_error', tool, command,
            stdout=diagnostics if tool == 'nmap' else '',
            stderr=diagnostics if tool == 'nc' else '',
            error='probe command did not return a result marker',
            elapsed=elapsed), False
    if return_code in (126, 127):
        return _remote_connectivity_result(
            host, port, 'unavailable', tool, command,
            stdout=diagnostics if tool == 'nmap' else '',
            stderr=diagnostics if tool == 'nc' else '',
            error='{} cannot execute'.format(tool), elapsed=elapsed), True
    if return_code != 0 and tool == 'nmap':
        return _remote_connectivity_result(
            host, port, 'execution_error', tool, command,
            stdout=diagnostics,
            error='nmap exited with status {}'.format(return_code),
            elapsed=elapsed), False

    if tool == 'nmap':
        state = _nmap_port_state(diagnostics, host, port)
        if state is not None:
            status = 'reachable' if state == 'open' else 'unreachable'
        elif re.search(r'host timeout|timed out', diagnostics, re.I):
            status = 'timeout'
        else:
            status = 'unreachable'
        return _remote_connectivity_result(
            host, port, status, tool, command, stdout=diagnostics,
            elapsed=elapsed), False

    status = 'reachable' if return_code == 0 else (
        'timeout' if re.search(r'timeout|timed out', diagnostics, re.I)
        else 'unreachable')
    return _remote_connectivity_result(
        host, port, status, tool, command, stderr=diagnostics,
        elapsed=elapsed), False


def _remote_probe_command(host, port, timeout, method):
    safe_host = shlex.quote(str(host))
    safe_port = shlex.quote(str(port))
    safe_timeout = shlex.quote(_format_probe_timeout(timeout))
    if method == 'nmap':
        ipv6 = '-6 ' if ':' in str(host) else ''
        return ('nmap {0}-Pn -n -p {1} --host-timeout {2}s -oG - {3} '
                "2>&1; status=$?; printf '\\n{4}=%s\\n' "
                '"$status"').format(
                    ipv6, safe_port, safe_timeout, safe_host,
                    _NMAP_RESULT_MARKER)
    if method == 'nc':
        ipv6 = ' -6' if ':' in str(host) else ''
        # OpenBSD and traditional netcat commonly require whole seconds.
        nc_timeout = shlex.quote(str(max(1, math.ceil(timeout))))
        return ('output=$(nc{0} -vz -w {1} {2} {3} 2>&1); status=$?; '
                "printf '{4}=%s\\n%s' \"$status\" \"$output\"").format(
                    ipv6, nc_timeout, safe_host, safe_port,
                    _NC_RESULT_MARKER)
    raise ValueError("method must be 'nmap' or 'nc'")


def _remote_tool_available(remote, tool):
    """Return whether a remote probe tool can be resolved."""
    output = remote.execute('command -v {}'.format(tool))
    output = str(output or '').strip()
    return bool(output) and not _remote_tool_unavailable(output, tool)


def _remote_tool_unavailable(value, tool):
    """Return whether output or an exception says a tool cannot execute."""
    text = str(value or '').strip().lower()
    return ('{}: command not found'.format(tool) in text or
            '{}: not found'.format(tool) in text or
            '{}: permission denied'.format(tool) in text or
            '{} cannot execute'.format(tool) in text or
            '{} is not executable'.format(tool) in text)


def _remote_probe_exception_result(
        exc, host, port, tool, command, elapsed=0.0):
    """Keep timeout, command, and transport failures distinguishable."""
    text = str(exc).lower()
    if (isinstance(exc, (socket.timeout, TimeoutError)) or
            'timeout' in text or 'timed out' in text):
        status = 'timeout'
    elif isinstance(exc, SubCommandFailure):
        status = 'execution_error'
    else:
        status = 'transport_error'
    return _remote_connectivity_result(
        host, port, status, tool, command, error=exc, elapsed=elapsed)


def _execute_remote_probe(remote, host, port, timeout, tool):
    """Execute one remote probe and report explicit tool unavailability."""
    command = _remote_probe_command(host, port, timeout, tool)
    started = time.monotonic()
    try:
        output = remote.execute(command, timeout=timeout + 5)
    except Exception as exc:
        elapsed = time.monotonic() - started
        if _remote_tool_unavailable(exc, tool):
            return _remote_connectivity_result(
                host, port, 'unavailable', tool, command, error=exc,
                elapsed=elapsed), True
        return _remote_probe_exception_result(
            exc, host, port, tool, command, elapsed), False
    elapsed = time.monotonic() - started
    return _remote_probe_result(
        output, host, port, tool, command, elapsed)


def probe_tcp_from_server(device, server, hosts, port, timeout=3):
    """Probe TCP endpoints from a remote Linux server.

    The server is connected through the pyATS testbed represented by
    ``device``. The API prefers ``nmap`` and falls back to ``nc`` only when
    nmap is unavailable or cannot execute. If neither utility is available,
    probing is reported as unavailable. Results use ``method='remote'`` and
    identify the selected executable in ``tool``.

    Args:
        device: Connected or connectable pyATS device whose testbed contains
            the server definition.
        server (str or object): Testbed server name or Linux device object.
        hosts (str or iterable): Target hostname(s) or IP address(es).
        port (int): TCP port to probe.
        timeout (float): Per-target timeout in seconds.

    Returns:
        list: One result per input host, in input order. Each dictionary has
            stable ``host``, ``port``, ``reachable``, ``status``, ``method``,
            ``tool``, ``command``, ``stdout``, ``stderr``, ``error``,
            ``elapsed``, and compatibility ``output`` keys. ``status`` may be
            ``reachable``, ``unreachable``, ``timeout``, ``invalid_target``,
            ``unavailable``, ``execution_error``, or ``transport_error``.
    """
    if isinstance(hosts, str):
        hosts = [hosts]
    hosts = list(hosts or [])
    try:
        port = _validate_tcp_port(port)
    except ValueError as exc:
        return [_remote_connectivity_result(
            host, port, 'invalid_target', error=exc) for host in hosts]
    try:
        timeout = _validate_probe_timeout(timeout)
    except ValueError as exc:
        return [_remote_connectivity_result(
            host, port, 'invalid_target', error=exc) for host in hosts]

    results = [None] * len(hosts)
    valid_targets = []
    for index, host in enumerate(hosts):
        try:
            target, _ = _validate_tcp_target(host, port)
        except ValueError as exc:
            results[index] = _remote_connectivity_result(
                host, port, 'invalid_target', error=exc)
        else:
            valid_targets.append((index, target))

    if not valid_targets:
        return results

    remote = convert_server_to_linux_device(device, server) \
        if isinstance(server, str) else server
    if remote is None:
        for index, host in valid_targets:
            results[index] = _remote_connectivity_result(
                host, port, 'unavailable', error='server is unavailable')
        return results
    if hasattr(remote, 'connect'):
        remote.connect()

    capability_command = 'command -v nmap'
    try:
        nmap_available = _remote_tool_available(remote, 'nmap')
    except Exception as exc:
        for index, host in valid_targets:
            results[index] = _remote_probe_exception_result(
                exc, host, port, 'nmap', capability_command)
        return results

    method = 'nmap' if nmap_available else None
    nc_available = None
    if method is None:
        capability_command = 'command -v nc'
        try:
            nc_available = _remote_tool_available(remote, 'nc')
        except Exception as exc:
            for index, host in valid_targets:
                results[index] = _remote_probe_exception_result(
                    exc, host, port, 'nc', capability_command)
            return results
        method = 'nc' if nc_available else None

    if not method:
        for index, host in valid_targets:
            results[index] = _remote_connectivity_result(
                host, port, 'unavailable',
                error='nmap and nc are not available')
        return results

    for target_position, (index, host) in enumerate(valid_targets):
        result, tool_unavailable = _execute_remote_probe(
            remote, host, port, timeout, method)
        if method == 'nmap' and tool_unavailable:
            if nc_available is None:
                capability_command = 'command -v nc'
                try:
                    nc_available = _remote_tool_available(remote, 'nc')
                except Exception as exc:
                    for remaining_index, remaining_host in valid_targets[
                            target_position:]:
                        results[remaining_index] = (
                            _remote_probe_exception_result(
                                exc, remaining_host, port, 'nc',
                                capability_command))
                    return results
            if not nc_available:
                results[index] = result
                for remaining_index, remaining_host in valid_targets[
                        target_position + 1:]:
                    results[remaining_index] = _remote_connectivity_result(
                        remaining_host, port, 'unavailable',
                        error='nmap cannot execute and nc is not available')
                return results
            method = 'nc'
            result, tool_unavailable = _execute_remote_probe(
                remote, host, port, timeout, method)
        results[index] = result
        if method == 'nc' and tool_unavailable:
            for remaining_index, remaining_host in valid_targets[
                    target_position + 1:]:
                results[remaining_index] = _remote_connectivity_result(
                    remaining_host, port, 'unavailable',
                    error='nc cannot execute')
            return results
    return results


def _cli(device, cmd, timeout, prompt):
    """ Send command to device and get the output

        Args:
            device (`obj`): Device object
            cmd (`str`): Command
            timeout (`int`): Timeout in second
            prompt (`obj`): Unicon statement
        Returns:
            output (`obj`): Output
    """
    # Create a dialog
    state = device.state_machine.current_state
    pattern = device.state_machine.get_state(state).pattern

    device.send(cmd)
    statements = [prompt, Statement(pattern=pattern)]
    statements.extend(device.state_machine.default_dialog)
    statements.extend(default_statement_list)
    dialog = Dialog(statements)
    return dialog.process(device.spawn, timeout=timeout)

def _management_session_uses_gateway(device, mgmt_src_ip_addresses, mgmt_ip=None):
    """Determine if a management session source IP is using (or appears to use) a management gateway.

    This helper checks whether any observed management session source address maps to a
    known or inferred gateway address, which indicates the session may be NATed through
    the management gateway. It evaluates gateway information in two stages:

    1. **Configured gateway match**: Reads ``device.management['gateway']`` (IPv4/IPv6),
        normalizes values, and checks for intersection with ``mgmt_src_ip_addresses``.
    2. **Inferred gateway match**: If no explicit match is found, attempts to infer
        likely gateway addresses from ``mgmt_ip`` and the observed source addresses via
        ``_infer_management_gateway_addresses(...)``.

    When a match is found, an informational log is emitted and ``True`` is returned.

    Args:
         device: Device object that may contain a ``management`` attribute/dict with a
              ``gateway`` mapping.
         mgmt_src_ip_addresses (Iterable[str] | None): Observed source IP addresses for
              the management session. Falsy entries are ignored.
         mgmt_ip (str | None, optional): Management interface IP used for gateway
              inference when explicit gateway data does not match.

    Returns:
         bool: ``True`` if the session source IP matches configured or inferred gateway
         addresses (suggesting gateway/NAT use); otherwise ``False``.
    """
    mgmt_src_ip_addresses = [str(address) for address in
                             (mgmt_src_ip_addresses or []) if address]
    management = getattr(device, 'management', None)
    if isinstance(management, dict):
        gateway = management.get('gateway', {})
        if isinstance(gateway, dict):
            gateway_addresses = set()
            for family in ('ipv4', 'ipv6'):
                addresses = gateway.get(family, [])
                if not isinstance(addresses, (list, tuple, set)):
                    addresses = [addresses]
                gateway_addresses.update(str(address) for address in addresses
                                         if address)

            # When a gateway is explicitly configured, it is authoritative:
            # rely solely on the configured value and do not fall back to
            # inference. A configured gateway that does not match the observed
            # source must return False rather than let heuristics override the
            # authoritative topology data.
            if gateway_addresses:
                matching_gateway_addresses = gateway_addresses.intersection(
                    mgmt_src_ip_addresses)
                if matching_gateway_addresses:
                    log.info(
                        'Management session source IP %s matches configured '
                        'management gateway; using local IP for dynamic file '
                        'server',
                        ', '.join(sorted(matching_gateway_addresses)))
                    return True
                return False

    # Prefer the configured management address (which carries a reliable prefix,
    # e.g. an ipaddress.IPv4Interface) over the bare ``mgmt_ip`` obtained from the
    # platform TCP-session APIs. A bare address has no prefix and must not be used
    # to manufacture a subnet for gateway inference.
    mgmt_ip_with_prefix = None
    if isinstance(management, dict):
        configured_address = management.get('address', {})
        if isinstance(configured_address, dict):
            ipv4_address = configured_address.get('ipv4')
            # The topology schema allows ``address.ipv4`` to be a single
            # interface or a list of interfaces. Normalize to a list so the
            # multi-address case is handled uniformly.
            if isinstance(ipv4_address, (list, tuple)):
                ipv4_addresses = list(ipv4_address)
            else:
                ipv4_addresses = [ipv4_address]

            # Only IPv4Interface-like values expose a prefix; plain strings such
            # as 'dhcp' or bare addresses do not and are intentionally skipped.
            prefixed_addresses = [
                candidate for candidate in ipv4_addresses
                if hasattr(candidate, 'with_prefixlen')]

            # When multiple management addresses are configured, select the one
            # whose address matches ``mgmt_ip`` so inference uses the correct
            # subnet. If none matches (or ``mgmt_ip`` is unknown), skip inference
            # rather than borrowing an unrelated prefix, which could classify an
            # unrelated peer as the gateway and advertise an unreachable local
            # address.
            selected_address = None
            if mgmt_ip:
                for candidate in prefixed_addresses:
                    if str(candidate.ip) == str(mgmt_ip):
                        selected_address = candidate
                        break

            if selected_address is not None:
                mgmt_ip_with_prefix = str(selected_address.with_prefixlen)

    inferred_gateway_addresses = _infer_management_gateway_addresses(
        mgmt_ip_with_prefix, mgmt_src_ip_addresses)
    if inferred_gateway_addresses:
        log.info(
            'Management session source IP %s appears to be a gateway for '
            'management IP %s; using local IP for dynamic file server',
            ', '.join(sorted(inferred_gateway_addresses)), mgmt_ip)
        return True

    return False


def _infer_management_gateway_addresses(mgmt_ip, mgmt_src_ip_addresses):
    """Infer potential management gateway IP addresses from observed source addresses.

    Given a management IP and a collection of source IP addresses, this helper
    returns the subset of source addresses that match likely gateway candidates
    for the management subnet.

    Behavior:
    - Returns an empty set if `mgmt_ip` is missing, invalid, or not IPv4.
    - If `mgmt_ip` includes a prefix (for example, `10.0.0.5/24`), that network is
        used directly.
    - If `mgmt_ip` has no prefix, inference is skipped and an empty set is
        returned. A prefix is never assumed, since manufacturing a `/24` (or any
        other length) can infer the wrong gateway on `/16`, `/25`, and other
        networks and advertise an unreachable local address.
    - Gateway candidates are inferred as:
        - first usable address: `network + 1`
        - last usable address: `broadcast - 1`
        (only when the subnet has more than two addresses)
    - Each entry in `mgmt_src_ip_addresses` is parsed as either an IP address or
        interface; invalid entries are ignored.
    - The management IP itself is excluded from results.

    Args:
            mgmt_ip (str | ipaddress.IPv4Address | ipaddress.IPv4Interface):
                    Management IP including a prefix length (for example
                    `10.0.0.5/24`). A bare address without a prefix results in no
                    inference.
            mgmt_src_ip_addresses (Iterable[str | ipaddress._BaseAddress | ipaddress._BaseInterface]):
                    Candidate source addresses to evaluate.

    Returns:
            set[str]: Source addresses (string form) inferred to be gateway addresses.
    """
    if not mgmt_ip:
        return set()

    # Without an explicit prefix there is no reliable subnet to reason about,
    # so skip inference entirely rather than assuming a prefix length.
    if '/' not in str(mgmt_ip):
        return set()

    try:
        mgmt_interface = ip_interface(str(mgmt_ip))
    except ValueError:
        return set()

    mgmt_address = mgmt_interface.ip
    if mgmt_address.version != 4:
        return set()

    mgmt_network = mgmt_interface.network

    gateway_addresses = set()
    if mgmt_network.num_addresses > 2:
        gateway_addresses.add(mgmt_network.network_address + 1)
        gateway_addresses.add(mgmt_network.broadcast_address - 1)

    inferred_gateway_addresses = set()
    for address in mgmt_src_ip_addresses:
        try:
            source_address = ip_address(str(address))
        except ValueError:
            try:
                source_address = ip_interface(str(address)).ip
            except ValueError:
                continue

        if (source_address != mgmt_address and
                source_address in gateway_addresses):
            inferred_gateway_addresses.add(str(source_address))

    return inferred_gateway_addresses


def tabber(device, cmd, expected, timeout=20):
    """ Verify if tab works as expected on device

        Args:
            device (`obj`): Device object
            cmd (`str`): Command
            expected (`str`): Expected output
            timeout (`int`): Timeout in second
        Returns:
            None
    """
    # Create a new state for prompt# cmd
    state = device.state_machine.current_state
    pattern = device.state_machine.get_state(state).pattern
    pattern_mark = "{b}{c}.*{e}".format(b=pattern[:-1], c=cmd, e=pattern[-1])

    prompt = Statement(
        pattern=pattern_mark,
        action="send(\x03)",
        args=None,
        loop_continue=True,
        continue_timer=False,
    )

    output = _cli(device, cmd + "\t", timeout, prompt)

    # Remove sent command
    output = output.match_output.replace(cmd, "", 1).replace("^C", "")
    output = escape_ansi(output)
    # Find location where command begins, and remove white space at the end
    trim_output = output.splitlines()[1]
    trim_output = trim_output[trim_output.find(cmd):].strip()

    if expected != trim_output:
        raise Exception("'{e}' is not in output".format(e=expected))


def question_mark(device, cmd, expected, timeout=20, state="enable"):
    """ Verify if ? works as expected on device

        Args:
            device (`obj`): Device object
            cmd (`str`): Command
            expected (`str`): Expected output
            timeout (`int`): Timeout in second
            state (`str`): Cli state
        Returns:
            None
    """
    output = question_mark_retrieve(device, cmd, timeout, state)

    # Find if expected exists in the output
    if expected not in output:
        raise Exception("'{e}' is not in output".format(e=expected))


def question_mark_retrieve(device, cmd, timeout=20, state="enable"):
    """ Retrieve output after pressing ? on device

        Args:
            device (`obj`): Device object
            cmd (`str`): Command
            timeout (`int`): Timeout in second
            state (`str`): Cli state
        Returns:
            output (`str`): Output
    """
    # Create a new state for prompt# cmd
    pattern = device.state_machine.get_state(state).pattern
    if state == "config":
        # then remove all except last line
        tmp_cmd = cmd.splitlines()[-1]
        pattern_mark = pattern[:-1] + tmp_cmd + pattern[-1]
    else:
        pattern_mark = pattern[:-1] + cmd + pattern[-1]

    prompt = Statement(
        pattern=pattern_mark,
        action="sendline(\x01\x0b)",
        args=None,
        loop_continue=True,
        continue_timer=False,
    )
    output = _cli(device, cmd + "?", timeout, prompt)

    # Remove sent command
    output = output.match_output.replace(cmd, "", 1).replace("^C", "")
    output = escape_ansi(output)
    return output


def escape_ansi(line):
    ansi_escape = re.compile(r"(?:\x1B[@-_]|[\x80-\x9F])[0-?]*[ -/]*[@-~]")
    return ansi_escape.sub("", line)


def time_to_int(timestr):
    """ Cast time string to int in seconds

        Support patterns like ['00:00', '00:00:00', '2d10h', '1w2d']

        Args:
            timestr (`str`): time string
        Returns:
            `int`: time in seconds
    """
    out = 0

    # support patterns like ['00:00', '00:00:00', '2d10h', '1w2d']
    p = re.compile(r"""
    ^(
        # 00:00
        ((?P<hours1>\d+):(?P<minutes1>\d+))|
        # 00:00:00
        ((?P<hours2>\d+):(?P<minutes2>\d+):(?P<seconds2>\d+))|
        # 2d10h
        ((?P<days3>\d+)d(?P<hours3>\d+)h)|
        # 1w2d
        ((?P<weeks4>\d+)w(?P<days4>\d+)d)|
        # 1y3w
        ((?P<years5>\d+)y(?P<weeks5>\d+)w)
    )$
    """, flags=re.VERBOSE)

    # support patterns like '00:00', '00:00:00', '2d10h', '1w2d', '1y3w'
    m = p.match(timestr)
    if m:
        group = m.groupdict()
    
        h1 = group.get('hours1')
        m1 = group.get('minutes1')
        if None not in (h1, m1):
            return int(h1) * 3600 + int(m1) * 60

        h2 = group.get('hours2')
        m2 = group.get('minutes2')
        s2 = group.get('seconds2')
        if None not in (h2, m2, s2):
            return int(h2) * 3600 + int(m2) * 60 + int(s2)

        d3 = group.get('days3')
        h3 = group.get('hours3')
        if None not in (d3, h3):
            return int(d3) * 3600 * 24 + int(h3) * 3600

        w4 = group.get('weeks4')
        d4 = group.get('days4')
        if None not in (w4, d4):
            return int(w4) * 3600 * 24 * 7 + int(d4) * 3600 * 24

        y5 = group.get('years5')
        w5 = group.get('weeks5')
        if None not in (y5, w5):
            return int(y5) * 3600 * 24 * 365 + int(w5) * 3600 * 24 * 7

    # If we reach here, we did not convert the time to seconds
    log.warning(f'Unable to convert time string {timestr}')
    return


def get_unconfig_line(config_dict, line):
    """ unconfigure specific line

        Args:
            config_dict (`str`): Config dict
            line (`str`): line to unconfig
        Returns:
            unconfig (`list`): list of unconfig strings
    """
    unconfig = []

    try:
        line_dict = config_dict[line]
    except Exception:
        raise Exception(
            "line '{}' is not in running config output".format(line))

    unconfig.append(line)
    for key in line_dict.keys():
        unconfig.append("no " + key)

    return unconfig


def get_config_dict(config, lstrip=False):
    """ Cast config to Configuration dict

        Args:
            config ('str'): config string
            lstrip ('bool'): Boolean to use left strip
        Returns:
            Configuration dict
    """
    cfg = Config(config, lstrip=lstrip)
    cfg.tree()
    return cfg.config


def compare_config_dicts(a, b, exclude=None):
    """ Compare two configuration dicts and return the differences

        Args:
            a (`dict`): Configuration dict
            b (`dict`): Configuration dict
            exclude (`list`): List of item to ignore. Supports Regex.
                              Regex must begins with ( )
        Returns:
            out (`str`): differences
    """
    excludes = [r"(^Load|Time|Build|Current|Using|exit|end)"]
    if exclude:
        excludes.extend(exclude)

    diff = Diff(a, b, exclude=excludes)
    diff.findDiff()

    return str(diff)


def copy_pcap_file(testbed, filename, command=None):
    """Copy pcap filename to runtime directory for analysis

        Args:
            testbed (`obj`): Testbed object
            filename (`str`): Pcap filename
            command ('str'): cli command to copy file from remote
                             server to local server
        Returns:
            None

        Raises:
            pyATS Results
    """
    if not command:
        if "port" in testbed.servers["scp"]["custom"]:
            command = ("sshpass -p {password} scp -P {port} {user}@{add}:"
                       "/{serv_loc}/{file} {loc}/{file}".format(
                           password=testbed.servers["scp"]["password"],
                           port=testbed.servers["scp"]["custom"]["port"],
                           user=testbed.servers["scp"]["username"],
                           add=testbed.servers["scp"]["address"],
                           serv_loc=testbed.servers["scp"]["custom"]["loc"],
                           file=filename,
                           loc=runtime.directory,
                       ))
        else:
            # In case of VIRL testbed where is no specific port
            # to connect to the server from
            command = ("sshpass -p {password} scp {user}@{add}:"
                       "/{serv_loc}/{file} {loc}/{file}".format(
                           password=testbed.servers["scp"]["password"],
                           user=testbed.servers["scp"]["username"],
                           add=testbed.servers["scp"]["address"],
                           serv_loc=testbed.servers["scp"]["custom"]["loc"],
                           file=filename,
                           loc=runtime.directory,
                       ))

    log.info("Copy pcap file '{file}' to '{loc}' for packet analysis".format(
        file=filename, loc=runtime.directory))

    args = shlex.split(command)
    try:
        subprocess.check_output(args)
    except Exception as e:
        log.error(e)
        raise Exception("Issue while copying pcap file to runtime directory"
                        " '{loc}'".format(loc=runtime.directory))

    return "{loc}/{file}".format(file=filename, loc=runtime.directory)


def get_neighbor_address(ip):
    """Get the neighbor address in a subnet /30

        Args:
            ip (`str`): Ip address to get the neighbor for

        Returns:
            None
    """

    # Get the neighbor IP address
    ip_list = ip.split(".")
    last = int(ip_list[-1])

    ip_list[-1] = str(last - 1) if last % 2 == 0 else str(last + 1)
    return ".".join(ip_list)


def has_configuration(configuration_dict, configuration):
    """ Verifies if configuration is present
        Args:
            configuration_dict ('dict'): Dictionary containing configuration
            configuration ('str'): Configuration to be verified
        Returns:
            True if configuration is found
    """

    for k, v in configuration_dict.items():
        if configuration in k:
            return True
        if isinstance(v, dict) and has_configuration(v, configuration):
            return True
    return False


def int_to_mask(mask_int):
    """ Convert int to mask
        Args:
            mask_int ('int'): prefix length is convert to mask
        Returns:
            mask value
    """
    bin_arr = ["0" for i in range(32)]
    for i in range(int(mask_int)):
        bin_arr[i] = "1"
    tmpmask = ["".join(bin_arr[i * 8:i * 8 + 8]) for i in range(4)]
    tmpmask = [str(int(tmpstr, 2)) for tmpstr in tmpmask]
    return ".".join(tmpmask)


def mask_to_int(mask):
    """ Convert mask to int
        Args:
            mask ('str'):  mask to int
        Returns:
            int value
    """
    return sum(bin(int(x)).count("1") for x in mask.split("."))


def copy_to_server(testbed,
                   protocol,
                   server,
                   local_path,
                   remote_path,
                   timeout=300,
                   fu_session=None,
                   quiet=False,
                   **kwargs):
    """ Copy file from directory to server

        Args:
            testbed ('obj'): Testbed object
            protocol ('str'): Transfer protocol
            server ('str'): Server name in testbed yaml or server ip address
            local_path ('str'): File to copy, including path
            remote_path ('str'): Where to save the file, including file name
            timeout('int'): timeout value in seconds, default 300
            fu_session ('obj'): existing FileUtils object to reuse
            quiet ('bool'): quiet mode -- does not print copy progress
        Returns:
            None

        Raises:
            Exception
    """

    if fu_session:
        _copy_to_server(protocol,
                        server,
                        local_path,
                        remote_path,
                        timeout=timeout,
                        fu_session=fu_session,
                        quiet=quiet,
                        **kwargs)

    else:
        with FileUtils(testbed=testbed) as fu:
            _copy_to_server(protocol,
                            server,
                            local_path,
                            remote_path,
                            timeout=timeout,
                            fu_session=fu,
                            quiet=quiet,
                            **kwargs)


def _copy_to_server(protocol,
                    server,
                    local_path,
                    remote_path,
                    timeout=300,
                    fu_session=None,
                    quiet=False,
                    **kwargs):
    remote = "{p}://{s}/{f}".format(p=protocol, s=server, f=remote_path)
    remote = fu_session.validate_and_update_url(remote)

    log.info("Copying {local_path} to {remote_path}".format(
        local_path=local_path, remote_path=remote))

    fu_session.copyfile(source=local_path,
                        destination=remote,
                        timeout_seconds=timeout,
                        quiet=quiet,
                        **kwargs)


def copy_file_from_tftp_ftp(testbed, filename, pro):
    """Copy file to runtime directory for analysis

        Args:
            testbed (`obj`): Testbed object
            filename (`str`): File name
            pro (`str`): Transfer protocol
        Returns:
            None
        Raises:
            pyATS Results
    """
    if "port" in testbed.servers[pro]["custom"]:
        command = ("sshpass -p {svr[password]} scp -P {svr[custom][port]} "
                   "{svr[username]}@{svr[address]}:"
                   "/{svr[custom][loc]}/{file} {loc}/{file}".format(
                       svr=testbed.servers[pro],
                       file=filename,
                       loc=runtime.directory))
    else:
        # In case of VIRL testbed where is no specific port
        # to connect to the server from
        command = (
            "sshpass -p {svr[password]} scp {svr[username]}@{svr[address]}:"
            "/{svr[custom][loc]}/{file} {loc}/{file}".format(
                svr=testbed.servers[pro], file=filename,
                loc=runtime.directory))

    log.info("Copy {pro} file '{file}' to '{loc}' for later analysis".format(
        pro=pro, file=filename, loc=runtime.directory))

    args = shlex.split(command)
    try:
        subprocess.check_output(args)
    except Exception as e:
        log.error(e)
        raise Exception("Issue while copying file to runtime directory"
                        " '{loc}'".format(loc=runtime.directory))

    return "{loc}/{file}".format(file=filename, loc=runtime.directory)


def load_jinja(
    path,
    file,
    vrf_name,
    bandwidth,
    packet_size,
    ref_packet_size,
    time_interval,
    ipp4_bps,
    ipp2_bw_percent,
    ipp0_bw_percent,
    interface,
):
    """Use Jinja templates to build the device configuration

        Args:
            device (`obj`): Device object
            vrf_name (`str`): Vrf name to be used in configuration
            bandwidth (`int`): In bps, bandwidth for traffic flow
            packet_size (`int`): Config packet size
            ref_packet_size (`int`): Refrenced packet size
            time_interval (`float`): In seconds, used for calculating bc
            ipp4_bps (`int`): In bps, bandwidth for IPP4 traffic
            ipp2_bw_percent (`int`): In percents, bandwidth for IPP2 traffic
            ipp0_bw_percent (`int`): In percents, bandwidth for IPP0 traffic
            interface (`str`): Where to apply the configured policies

        Returns:
            out
    """

    env = jinja2.Environment(loader=jinja2.FileSystemLoader(searchpath=path))

    template = env.get_template(file)
    return template.render(
        vrf_name=vrf_name,
        bandwidth=bandwidth,
        packet_size=packet_size,
        ref_packet_size=ref_packet_size,
        time_interval=time_interval,
        ipp4_bps=ipp4_bps,
        ipp2_bw_percent=ipp2_bw_percent,
        ipp0_bw_percent=ipp0_bw_percent,
        interface=interface,
    )


def get_time_source_from_output(output):
    """ Parse out 'Time Source' value from output
        Time source output example : 'Time source is NTP, 23:59:38.461 EST Thu Jun 27 2019'
                                     'Time source is NTP, *12:33:45.355 EST Fri Feb 7 2020'

        Args:
            output ('str'): Text output from command
        Returns:
            Datetime object
            Format : datetime(year, month, day, hour, minute, second, microseconds)
    """

    r1 = re.compile(
        r"Time\ssource\sis\sNTP\,\s\.*\*?(?P<hour>\d+)\:(?P<minute>\d+)\:"
        r"(?P<seconds>\d+)\.(?P<milliseconds>\d+)\s(?P<time_zone>"
        r"\S+)\s(?P<day_of_week>\S+)\s(?P<month>\S+)\s(?P<day>\d+)"
        r"\s(?P<year>\d+)")

    for line in output.splitlines():
        line = line.strip()

        result = r1.match(line)
        if result:
            group = result.groupdict()
            hour = int(group["hour"])
            minute = int(group["minute"])
            second = int(group["seconds"])
            milliseconds = int(group["milliseconds"])
            month = strptime(group["month"], "%b").tm_mon
            day = int(group["day"])
            year = int(group["year"])

            return datetime(year, month, day, hour, minute, second,
                            milliseconds * 1000)

    log.warning('Time source could not be found in output')


def get_delta_time_from_outputs(output_before, output_after):
    """ Get delta time from Time source of two outputs
        Time source example: 'Time source is NTP, 23:59:38.461 EST Thu Jun 27 2019'

        Args:
            output_before ('str'): Text output from show command
            output_after ('str'): Text output from show command
        Returns:
            Time delta in seconds
    """

    time_source_before = get_time_source_from_output(output_before)
    time_source_after = get_time_source_from_output(output_after)

    return (time_source_after - time_source_before).total_seconds()


def analyze_rate(rate):
    """ Get the traffic rate and the corresponding unit

        Args:
            rate (`str`): Passed rate as a string

        Returns:
            rate (`int`): Traffic rate
            rate_unit (`str`): Traffic rate unit
            original_rate (`str`): Original Traffic rate
    """

    no_unit = False

    if isinstance(rate, int):
        rate = str(rate)
        no_unit = True

    parse = re.compile(
        r"^(?P<original_rate>[0-9\.]+)(?P<rate_unit>[A-Za-z\%]+)?$")
    m = parse.match(rate)
    if not m:
        raise Exception("The provided rate is not in the correct "
                        "format in the trigger data file")

    parsed_rate = m.groupdict()["original_rate"]
    try:
        original_rate = int(parsed_rate)
    except BaseException:
        original_rate = float(parsed_rate)

    if m.groupdict()["rate_unit"]:
        rate_unit = m.groupdict()["rate_unit"]
        if "M" in rate_unit:
            rate_unit = "Mbps"
            rate = original_rate * 1000000
        elif "K" in rate_unit:
            rate_unit = "Kbps"
            rate = original_rate * 1000
        elif "G" in rate_unit:
            rate_unit = "Gbps"
            rate = original_rate * 1000000000
        elif "%" in rate_unit:
            rate = original_rate
    elif no_unit:
        # Case when recreating policy map on other interfaces
        # Bandwidth was already converetd before
        rate_unit = None
        rate = int(rate)
    else:
        rate_unit = None

    return rate, rate_unit, original_rate


def unit_convert(value, unit=None):
    """ Get value with given corresponding unit.
        If not unit is given, value will be converted to value without unit

        Args:
            value (`str`): value with unit like `10M`
            unit (`str`): unit type like `K`, `M`, `G`

        Returns:
            new_value (`float`): value after converting to given unit

        Examples:
            >>> dev.api.unit_convert('123K', 'M')
            0.123

            >>> dev.api.unit_convert('100M', 'K')
            100000.0

            >>> dev.api.unit_convert('100M')
            100000000.0
    """

    if unit not in ['K', 'M', 'G'] and unit is not None:
        raise Exception(
            'Provided unit `{u}` is incorrect. Please provide either `K`, `M` or `G`.'
            .format(u=unit))

    parse = re.compile(
        r"^(?P<original_value>[0-9\.]+)(?P<original_unit>[A-Za-z]+)?$")
    m = parse.match(value)
    if not m:
        raise Exception(
            "The provided value `{v}` is incorrect "
            "format. Please make sure the value is like `10M`.".format(
                v=value))

    parsed_rate = m.groupdict()["original_value"]
    try:
        original_value = int(parsed_rate)
    except BaseException:
        original_value = float(parsed_rate)

    new_value = None
    if m.groupdict()["original_unit"]:
        value_unit = m.groupdict()["original_unit"]
        if value_unit not in ['K', 'M', 'G']:
            raise Exception(
                'Unit with value `{v}` is incorrect. Please provide either `K`, `M` or `G`.'
                .format(v=value_unit))
        if value_unit == "G":
            new_value = original_value * 1000000000

        elif value_unit == "K":
            new_value = original_value * 1000
        elif value_unit == "M":
            new_value = original_value * 1000000
    if new_value:
        if unit == "G":
            new_value = new_value / 1000000000

        elif unit == "K":
            new_value = new_value / 1000
        elif unit == "M":
            new_value = new_value / 1000000
    return float(new_value)


def reconnect_device_with_new_credentials(
    device,
    testbed,
    username,
    password_tacacs,
    password_enable=None,
    password_line=None,
    connection_alias=None,
):
    """ Reconnect device
    Args:
        device ('obj'): Device object
        max_time ('int'): Max time in seconds trying to connect to device
        interval ('int'): Interval in seconds of checking connection
        sleep_disconnect ('int'): Waiting time after device disconnection
    Raise:
        ConnectionError
    Returns:
        N/A
    """
    device_name = device.name
    device.destroy()
    device = testbed.devices[device_name]
    device.tacacs.username = username
    device.passwords.tacacs = password_tacacs

    if password_enable:
        device.passwords.enable = password_enable

    if password_line:
        device.passwords.line = password_line

    if connection_alias:
        device.connect(via=connection_alias)
    else:
        device.connect()

    return device


def destroy_connection(device):
    """ Destroy connection device
        Args:
            device ('obj'): Device object

    """
    log.info("Destroying current connection")
    device.destroy_all()
    log.info("Connection destroyed")


def configure_device(device, config, config_timeout=150):
    """shut interface

        Args:
            device (`obj`): Device object
            config (`str`): Configuration to apply
            config_timeout ('int'): Timeout value in sec, Default Value is 150 sec
    """
    try:
        device.configure(config, timeout=config_timeout)
    except Exception as e:
        raise Exception("{}".format(e))
    return


def reconnect_device(device,
                     max_time=300,
                     interval=30,
                     sleep_disconnect=30,
                     via=None):
    """ Reconnect device
        Args:
            device ('obj'): Device object
            max_time ('int'): Max time in seconds trying to connect to device
            interval ('int'): Interval in seconds of checking connection
            sleep_disconnect ('int'): Waiting time after device disconnection
        Raise:
            ConnectionError
        Returns:
            N/A
    """
    destroy_connection(device=device)

    time.sleep(sleep_disconnect)
    timeout = Timeout(max_time=max_time, interval=interval)

    while timeout.iterate():
        try:
            if via:
                device.connect(via=via)
            else:
                device.connect()
        except Exception as e:
            log.info("Device {dev} is not connected".format(dev=device.name))
            destroy_connection(device=device)
            timeout.sleep()
            continue

        if device.is_connected():
            break

        timeout.sleep()

    if not device.is_connected():
        raise ConnectionError(
            "Could not reconnect to device {dev}".format(dev=device.name))

    log.info("Reconnected to device {dev}".format(dev=device.name))


def netmask_to_bits(net_mask):
    """ Convert netmask to bits
        Args:
            net_mask ('str'): Net mask IP address
            ex.) net_mask = '255.255.255.255'
        Raise:
            None
        Returns:
            Net mask bits
    """
    return IPAddress(net_mask, flags=INET_ATON).netmask_bits()


def bits_to_netmask(bits):
    """ Convert bits to netmask
        Args:
            bits ('int'): bits to converts
            ex.) bits = 32
        Raise:
            None
        Returns:
            Net mask
    """
    mask = (0xffffffff >> (32 - bits)) << (32 - bits)
    return (str((0xff000000 & mask) >> 24) + '.' +
            str((0x00ff0000 & mask) >> 16) + '.' +
            str((0x0000ff00 & mask) >> 8) + '.' + str((0x000000ff & mask)))


def _copy_proxy(device, allow_static_fallback=True):
    """Return the legacy proxy, optionally replaced by runtime selection."""
    from genie.libs.sdk.apis import proxy_selection as proxy_api

    proxy = device.api.get_proxy()
    runtime_config = proxy_api.proxy_selection_config(device)
    if runtime_config:
        try:
            selection = proxy_api.select_runtime_proxy_for_device(
                device,
                fallback_proxy=proxy,
                server_converter=device.api.convert_server_to_linux_device,
                target_prober=device.api.probe_tcp_from_server,
            )
        except Exception as exc:
            log.warning("Runtime proxy selection unavailable for %s: %s",
                        getattr(device, 'name', '<device>'), exc)
        else:
            if selection:
                return (selection['proxy_device'], selection['device_ip'],
                        selection)
        if not allow_static_fallback:
            return None, None, None

    if proxy:
        proxy_dev = device.api.convert_server_to_linux_device(proxy) or \
            device.testbed.devices.get(proxy)
    else:
        proxy_dev = None
    management_ips = (
        proxy_api.device_management_ips(device) if runtime_config else [])
    return proxy_dev, management_ips[0] if management_ips else None, None


def _url_authority_host(address):
    """Bracket an IPv6 literal used as a URL authority."""
    try:
        return f'[{address}]' if ip_address(str(address)).version == 6 else str(address)
    except ValueError:
        return str(address)


def _socat_protocol(protocol, remote_ip):
    """Choose a relay protocol family from the relay's remote address."""
    try:
        family = ip_address(str(remote_ip)).version
    except ValueError:
        family = 4
    return ('UDP' if protocol == 'tftp' else 'TCP') + str(family)


def _copy_endpoint(device, *, mgmt_src_from_local=False, interface=None,
                   require_runtime=False):
    """Resolve the common local/proxy endpoint used by both copy flows."""
    proxy_dev, selected_mgmt_ip, selection = _copy_proxy(
        device, allow_static_fallback=not require_runtime)
    if require_runtime and not selection:
        raise RuntimeError('no remaining runtime proxy candidate')

    if proxy_dev:
        if not selection:
            proxy_dev.connect()
        local_ip = proxy_dev.api.get_local_ip()
        management = getattr(device, 'management', {}) or {}
        if selected_mgmt_ip:
            mgmt_ip = selected_mgmt_ip
        elif ipv4_address := management.get('address', {}).get('ipv4'):
            try:
                mgmt_ip = str(ip_interface(str(ipv4_address)).ip)
            except ValueError:
                # Preserve legacy device-object behavior for address wrappers
                # that expose only an ``ip`` attribute.
                mgmt_ip = str(getattr(ipv4_address, 'ip', ipv4_address))
        else:
            raise Exception('Device management IP address not found')
        _, mgmt_src_ip = proxy_dev.api.get_route_iface_source_ip(
            destination_ip=mgmt_ip)
        mgmt_interface = management.get('interface')
    else:
        local_ip = device.api.get_local_ip()
        if mgmt_src_from_local:
            mgmt_ip, mgmt_src_ip_addresses = \
                device.api.get_mgmt_ip_and_mgmt_src_ip_addresses(
                    mgmt_src_ip=local_ip)
        else:
            mgmt_ip, mgmt_src_ip_addresses = \
                device.api.get_mgmt_ip_and_mgmt_src_ip_addresses()
        mgmt_interface = interface or device.api.get_mgmt_interface(
            mgmt_ip=mgmt_ip)
        mgmt_src_ip = local_ip if (
            local_ip in mgmt_src_ip_addresses or
            _management_session_uses_gateway(
                device, mgmt_src_ip_addresses, mgmt_ip=mgmt_ip)
        ) else None

    if local_ip is None:
        raise RuntimeError(
            'Unable to determine local IP address, cannot copy file')
    return {
        'local_ip': local_ip,
        'mgmt_src_ip': mgmt_src_ip,
        'mgmt_interface': mgmt_interface,
        'proxy_device': proxy_dev,
        'selection': selection,
    }


class _ProxyPathError(RuntimeError):
    """A confirmed failure in the selected proxy relay path."""


def _copy_endpoint_authority(endpoint, protocol, local_port):
    """Create any proxy relay and return the URL authority and relay identity."""
    proxy_port = relay = None
    proxy_dev = endpoint['proxy_device']
    if proxy_dev:
        log.info('Setting up port relay via proxy')
        relay_target = {
            'remote_ip': endpoint['local_ip'],
            'remote_port': local_port,
            'protocol': _socat_protocol(protocol, endpoint['local_ip']),
        }
        try:
            started = proxy_dev.api.start_socat_relay(**relay_target)
        except Exception as exc:
            raise _ProxyPathError(f'proxy relay failed: {exc}') from exc
        if started:
            proxy_port, relay_pid = started
            relay = dict(relay_target, socat_pid=relay_pid)
        if not proxy_port:
            raise _ProxyPathError(
                'proxy relay failed: no relay port was returned')
    if not endpoint['mgmt_src_ip']:
        stop_proxy_relay(proxy_dev, relay)
        raise RuntimeError(
            'Unable to determine management IP address for file transfer')
    authority = '{}:{}'.format(
        _url_authority_host(endpoint['mgmt_src_ip']),
        proxy_port if proxy_dev else local_port,
    )
    return authority, relay


def _copy_with_runtime_proxy_retry(device, endpoint_kwargs, operation):
    """Retry one confirmed proxy-path failure with the next candidate."""
    from genie.libs.sdk.apis import proxy_selection as proxy_api

    first_error = None
    for attempt in range(2):
        try:
            endpoint = _copy_endpoint(
                device, require_runtime=attempt > 0, **endpoint_kwargs)
        except Exception:
            if first_error is not None:
                raise first_error
            raise
        try:
            return operation(endpoint)
        except _ProxyPathError as exc:
            selection = endpoint['selection']
            if attempt == 0 and selection:
                first_error = exc
                proxy_api.invalidate_runtime_proxy_cache(
                    device, selection['server_name'], reason=str(exc))
                log.warning(
                    "Runtime proxy %s failed during file transfer; retrying "
                    "the next candidate", selection['server_name'])
                continue
            if first_error is not None:
                raise first_error
            raise


def copy_to_device(device,
                   remote_path,
                   local_path=None,
                   server=None,
                   protocol=None,
                   vrf=None,
                   timeout=300,
                   compact=False,
                   use_kstack=False,
                   fu=None,
                   http_auth=True,
                   interface=None,
                   port=None,
                   **kwargs):
    """
    Copy file from linux server to the device.

    Args:
        device (Device): Device object
        remote_path (str): remote file path on the server
        local_path (str): local file path to copy to on the device (default: flash:)
        server (str): hostname or address of the server (default: None)
        protocol(str): file transfer protocol (https, http, scp, ftp, tftp, etc.).
                       Defaults to the server protocol, or locally to HTTPS on
                       IOSXE and SCP on other operating systems. Explicit HTTP
                       remains supported.
        vrf (str): vrf to use (optional)
        timeout(int): timeout value in seconds, default 300
        compact(bool): compress image option for n9k, defaults False
        fu(obj): FileUtils object to use instead of creating one. Defaults to None.
        use_kstack(bool): Use faster version of copy, defaults False
                            Not supported with a file transfer protocol
                            prompting for a username and password
        http_auth (bool): Use http authentication (default: True)
        interface (str): Interface name in string (default: None)
        port (int): optional server port for HTTP(S) transfers

    Returns:
        The underlying copy implementation's result, normally console output
        on success.

    Raises:
        TimeLimitExceededOnFileTransfer: A device CLI copy command timed out. The
            error identifies the credential-redacted command and timeout.
        Exception: A file copy failed. Errors from local file transfers are
            raised instead of returning ``None``.

    If the server is not specified, a temporary server using the selected
    protocol will serve the directory specified via remote_path locally.

    If the device is connected via CLI proxy (unix jump host) and the proxy has
    'socat' installed, the transfer will be done via the proxy automatically.
    """
    local_path = local_path or 'flash:'

    if not fu:
        fu = FileUtils.from_device(device, protocol=protocol)

    if server:
        server_block = fu.get_server_block(server, protocol=protocol)
        protocol = protocol or server_block.get('protocol')

        # re-instantiate FileUtils object now we have protocol
        fu = FileUtils.from_device(device, protocol=protocol)
        log.info('Using FileUtils %s for copy_to_device with protocol %s',
                 fu, protocol)

        if vrf is not None:
            server = fu.get_hostname(server, device, vrf=vrf)
        else:
            server = fu.get_hostname(server, device)

        if port and port != {'http': 80, 'https': 443}.get(protocol):
            if ':' in server and not server.startswith('['):
                server = '[{}]'.format(server)
            server = '{}:{}'.format(server, port)
        # Include the port only when it is not the protocol's default; this
        # keeps the generated source URL compatible with existing transfers.
        source = '{p}://{s}/{f}'.format(p=protocol, s=server, f=remote_path)
        copy_kwargs = dict(
            source=source,
            destination=local_path,
            device=device,
            timeout_seconds=timeout,
            compact=compact,
            use_kstack=use_kstack,
            protocol=protocol,
            **kwargs)
        if interface is not None:
            copy_kwargs['interface'] = interface
        try:
            if vrf is not None:
                copy_kwargs['vrf'] = vrf
                return fu.copyfile(**copy_kwargs)
            else:
                return fu.copyfile(**copy_kwargs)
        except Exception as e:
            copy_context = (
                "Failed to copy remote file '{}' to '{}' on device '{}' "
                "using protocol '{}' from server '{}' with timeout {} seconds"
                .format(redact_url_credentials(str(remote_path)).split('?')[0].split('#')[0],
                        redact_url_credentials(str(local_path)).split('?')[0].split('#')[0],
                        device.name, protocol,
                        redact_url_credentials(str(server)).split('?')[0].split('#')[0], timeout))
            log.error('%s: %s', copy_context,
                      str(e) if isinstance(e, TimeLimitExceededOnFileTransfer) else type(e).__name__)

            if compact or use_kstack:
                log.info("Failed to copy with compact/use-kstack option, "
                         "retrying again without compact/use-kstack")
                copy_kwargs.pop('compact', None)
                copy_kwargs.pop('use_kstack', None)
                copy_kwargs['vrf'] = vrf
                return fu.copyfile(**copy_kwargs)
            else:
                raise

    remote_path_parent = str(pathlib.PurePath(remote_path).parent)
    remote_filename = pathlib.PurePath(remote_path).name

    protocol = protocol or ('https' if device.os == 'iosxe' else 'scp')

    # Re-instantiate FileUtils so it loads the correct implementation
    fu = FileUtils.from_device(device, protocol=protocol)

    def operation(endpoint):
        with FileServer(protocol=protocol,
                        address=endpoint['local_ip'],
                        path=remote_path_parent,
                        custom=dict(http_auth=http_auth)) as fs:
            local_port = fs.get('port')
            authority, relay = _copy_endpoint_authority(
                endpoint, protocol, local_port)
            try:
                if protocol == 'https':
                    hostname = fs.get('hostname')
                    certificate = fs.get('certificate')
                    authority = '{}:{}'.format(hostname, authority.rsplit(':', 1)[1])
                    fu.url_mapping[hostname] = endpoint['mgmt_src_ip']
                    # Use the known local certificate, including through a relay.
                    fu.get_certificate_details = lambda *args, **kwargs: (
                        certificate, hostname)
                if protocol in ['scp', 'http', 'https']:
                    fs_credentials = fs.get('credentials', {}).get(protocol, {})
                    username = fs_credentials.get('username', '')
                    password = to_plaintext(fs_credentials.get('password', ''))
                    if protocol == 'https':
                        kwargs.setdefault('username', username)
                        kwargs.setdefault('password', password)
                    source = f'{protocol}://{username}:{password}@'
                else:
                    source = f'{protocol}://'
                source += f'{authority}/{remote_filename}'
                fu.validate_and_update_url = lambda url, *args, **kwargs: url  # override to avoid url changes
                fu.get_server = lambda *args, **kwargs: None  # override to suppress log messages
                return fu.copyfile(
                    source=source,
                    destination=local_path,
                    timeout_seconds=timeout,
                    device=device,
                    vrf=vrf,
                    interface=endpoint['mgmt_interface'],
                    compact=compact,
                    use_kstack=use_kstack,
                    protocol=protocol,
                    **kwargs)
            finally:
                stop_proxy_relay(endpoint['proxy_device'], relay)

    try:
        return _copy_with_runtime_proxy_retry(
            device, {'interface': interface}, operation)
    except Exception as e:
        log.error(
            "Failed to transfer file to '%s' using '%s' with timeout %s seconds: %s",
            device.name, protocol, timeout,
            str(e) if isinstance(e, TimeLimitExceededOnFileTransfer) else type(e).__name__)
        raise


def _copy_result(output=None,
                 requested_destination=None,
                 resolved_destination=None,
                 status='indeterminate',
                 verified=False,
                 bytes_copied=None,
                 source_size=None,
                 destination_size=None,
                 error=None):
    """Build the opt-in result returned by :func:`copy_from_device`."""
    return {
        'status': status,
        'verified': verified,
        'requested_destination': requested_destination,
        'resolved_destination': resolved_destination,
        'bytes_copied': bytes_copied,
        'source_size': source_size,
        'destination_size': destination_size,
        'output': output,
        'error': error,
    }


def _copy_redact_result_destinations(result):
    """Redact credentials from structured copy metadata."""
    for field in ('requested_destination', 'resolved_destination',
                  'output', 'error'):
        value = result.get(field)
        if isinstance(value, str):
            result[field] = redact_url_credentials(value)
    return result


def _copy_result_from_output(output, destination):
    """Normalize the result returned by FileUtils implementations."""
    if isinstance(output, Mapping):
        result = dict(output)
        result.setdefault('status', 'indeterminate')
        result.setdefault('verified', False)
        result.setdefault('requested_destination', destination)
        result.setdefault('resolved_destination', destination)
        result.setdefault('bytes_copied', None)
        result.setdefault('source_size', None)
        result.setdefault('destination_size', None)
        result.setdefault('output', None)
        result.setdefault('error', None)
        if result.get('bytes_copied') is None:
            result['bytes_copied'] = _copy_bytes_from_output(
                result.get('output'))
        return _copy_redact_result_destinations(result)

    if output is None or output is False:
        error = ('copy backend returned no result'
                 if output is None else 'copy backend reported failure')
        return _copy_redact_result_destinations(
            _copy_result(
                output=output,
                requested_destination=destination,
                resolved_destination=destination,
                status='failure',
                verified=False,
                error=error))

    return _copy_redact_result_destinations(
        _copy_result(output=output,
                     requested_destination=destination,
                     resolved_destination=destination,
                     bytes_copied=_copy_bytes_from_output(output)))


def _copy_bytes_from_output(output):
    """Extract the completed byte count reported by a copy operation."""
    if not isinstance(output, str):
        return None

    match = re.search(r'([\d,]+)\s+bytes copied\b', output,
                      flags=re.IGNORECASE)
    if not match:
        return None

    try:
        return int(match.group(1).replace(',', ''))
    except ValueError:
        return None


def _copy_stat_size(details):
    """Extract an integer file size from supported stat result shapes."""
    if details is None:
        return None

    if isinstance(details, Mapping):
        size = details.get('size')
    elif isinstance(details, (int, str)) and not isinstance(details, bool):
        size = details
    else:
        size = getattr(details, 'st_size', None)

    if not isinstance(size, (int, str)) or isinstance(size, bool):
        return None

    try:
        return int(size)
    except (TypeError, ValueError):
        return None


def _copy_local_destination_path(result, directory, default_filename):
    """Map a FileUtils destination URL to the local artifact path."""
    resolved = result.get('resolved_destination')
    filename = default_filename
    if isinstance(resolved, str):
        parsed = urlparse(resolved)
        candidate = (pathlib.PurePath(parsed.path).name
                     if parsed.scheme else pathlib.PurePath(resolved).name)
        if candidate:
            filename = candidate
    return os.path.join(str(directory), str(filename))


def _copy_source_size(device, file_utils, source, timeout):
    """Best-effort source size lookup used only by opt-in verification."""
    normalized_source = _copy_normalize_device_path(source)
    get_file_size = getattr(getattr(device, 'api', None),
                            'get_file_size', None)
    if callable(get_file_size):
        try:
            source_size = _copy_stat_size(
                get_file_size(file=normalized_source))
            if source_size is not None:
                return source_size
        except Exception as exc:
            log.warning(
                'Unable to determine source size for %s from device: %s',
                redact_url_credentials(normalized_source), exc)

    try:
        return _copy_stat_size(file_utils.stat(
            target=normalized_source,
            timeout_seconds=timeout,
        ))
    except Exception as exc:
        log.warning('Unable to determine source size for %s: %s',
                    redact_url_credentials(normalized_source), exc)
        return None


def _copy_normalize_device_path(path):
    """Normalize a device filesystem path for stat/get-file-size APIs."""
    if not isinstance(path, str):
        return path

    filesystem, separator, filename = path.partition(':')
    if separator and filename and not filename.startswith('/'):
        return '{}:/{}'.format(filesystem, filename)
    return path


def _copy_remote_verification_target(result, server, path, protocol):
    """Use the resolved destination URL for remote size verification."""
    resolved = result.get('resolved_destination')
    if not isinstance(resolved, str):
        return server, path, protocol

    parsed = urlsplit(resolved)
    if not parsed.scheme or not parsed.hostname:
        return server, path, protocol

    resolved_server = parsed.hostname
    if ':' in resolved_server and not resolved_server.startswith('['):
        resolved_server = '[{}]'.format(resolved_server)
    if parsed.port:
        resolved_server = '{}:{}'.format(resolved_server, parsed.port)

    resolved_path = parsed.path or path
    if isinstance(resolved_path, str) and resolved_path.startswith('/'):
        # get_file_size_from_server() inserts one separator between the
        # server and path. Remove only that separator so the stat URL remains
        # identical to the resolved copy URL for both relative and absolute
        # remote paths.
        resolved_path = resolved_path[1:]

    return (resolved_server, resolved_path, parsed.scheme or protocol)


def _copy_result_has_transfer_evidence(result):
    """Return whether the backend supplied evidence of a copy attempt."""
    if result.get('status') == 'failure':
        return False
    if result.get('bytes_copied') is not None:
        return True
    if result.get('status') == 'success':
        return True
    output = result.get('output')
    return isinstance(output, str) and bool(output.strip())


def _copy_remote_size(device, server, path, protocol, timeout):
    """Best-effort destination size lookup for supported remote protocols."""
    try:
        return get_file_size_from_server(
            device=device,
            server=server,
            path=path,
            protocol=protocol,
            timeout=timeout,
        )
    except Exception as exc:
        log.warning('Unable to determine copied file size on %s: %s',
                    redact_url_credentials(str(server)), exc)
        return None


def _verify_copy_result(result,
                        device,
                        file_utils,
                        source,
                        destination_path,
                        server,
                        remote_file_path,
                        protocol,
                        timeout):
    """Verify a copied file using device or source/destination sizes.

    For remote device-to-server copies, a device-reported completed byte count
    matching the device source size is sufficient. Otherwise, a transfer is
    considered verified only when both source and destination sizes are
    available and equal. A command that completed without an exception is
    intentionally reported as indeterminate when verification cannot be
    completed.
    """
    if result.get('status') == 'failure':
        result['verified'] = False
        return result

    if not _copy_result_has_transfer_evidence(result):
        result['status'] = 'indeterminate'
        result['verified'] = False
        return result

    source_size = _copy_source_size(device, file_utils, source, timeout)

    result['source_size'] = source_size
    result['bytes_copied'] = result.get('bytes_copied')

    # IOS-XE reports the completed byte count only after the device has
    # finished the transfer. When the source size matches that count, this is
    # a device-side verification and does not require the job runner to reach
    # the remote server independently.
    if (server and source_size is not None and
            result['bytes_copied'] == source_size):
        result['status'] = 'success'
        result['verified'] = True
        result['verification_method'] = 'device_reported_bytes'
        return result

    if server:
        server, remote_file_path, protocol = _copy_remote_verification_target(
            result, server, remote_file_path, protocol)
        destination_size = _copy_remote_size(
            device=device,
            server=server,
            path=remote_file_path,
            protocol=protocol,
            timeout=timeout,
        )
    else:
        try:
            destination_size = os.path.getsize(destination_path)
        except (OSError, TypeError):
            destination_size = None

    result['destination_size'] = destination_size
    # Prefer a count reported by the transfer backend.  Otherwise expose the
    # verified destination size as the number of bytes available at the
    # destination.
    result['bytes_copied'] = (
        result.get('bytes_copied')
        if result.get('bytes_copied') is not None else destination_size
    )

    if (source_size is not None and destination_size is not None and
            source_size == destination_size):
        result['status'] = 'success'
        result['verified'] = True
        result['verification_method'] = 'source_destination_size'
    else:
        result['status'] = 'indeterminate'
        result['verified'] = False

    return result


def _copy_failure_result(destination, error):
    """Create a safe failure result without exposing URL credentials."""
    result = _copy_result(
        requested_destination=redact_url_credentials(destination),
        resolved_destination=redact_url_credentials(destination),
        status='failure',
        verified=False,
        error=redact_url_credentials(str(error)),
    )
    phase = getattr(error, 'phase', None)
    if phase:
        result['phase'] = phase
    return result


def _log_copy_result(source, destination, result):
    """Log transfer metadata without exposing URL credentials."""
    if isinstance(result, Mapping):
        log_arguments = [
            redact_url_credentials(str(source)),
            redact_url_credentials(str(result.get(
                'resolved_destination', destination))),
            result.get('status', 'indeterminate'),
            result.get('verified', False),
            result.get('bytes_copied'),
        ]
        message = (
            'copy_from_device completed: source=%s destination=%s '
            'status=%s verified=%s bytes_copied=%s')
        if result.get('phase'):
            message += ' phase=%s'
            log_arguments.append(result['phase'])
        if result.get('verification_method'):
            message += ' verification_method=%s'
            log_arguments.append(result['verification_method'])
        log.info(message, *log_arguments)
    else:
        log.info(
            'copy_from_device completed: source=%s destination=%s '
            'legacy_result_type=%s',
            redact_url_credentials(str(source)),
            redact_url_credentials(str(destination)),
            type(result).__name__,
        )


def copy_from_device(device,
                     local_path,
                     remote_path=None,
                     server=None,
                     protocol=None,
                     vrf=None,
                     timeout=300,
                     timestamp=False,
                     http_auth=True,
                     port=None,
                     return_result=False,
                     verify_transfer=False,
                     remote_path_is_dir=None,
                     return_filename=False,
                     **kwargs):
    """
    Copy a file from the device to the server or local system (where the script is running).
    Local system copy is only supported via telnet or SSH sessions.

    Args:
        device (Device): device object
        local_path (str): local path from the device (path including filename)
        remote_path (str): Path on the server (default: .) (optionally include filename)
        server (str): Server to copy file to (optional)
        protocol (str): File transfer protocol (https, http, scp, ftp, tftp, etc.).
                        Defaults to the server protocol, or locally to HTTPS on
                        IOSXE and SCP on other operating systems. Explicit HTTP
                        remains supported.
        vrf (str): VRF to use for copying (default: None)
        timeout('int'): timeout value in seconds, default 300
        timestamp (bool): include timestamp in filename (default: False)
        http_auth (bool): Use http authentication (default: True)
        port(int): optional server port for HTTP(S) transfers
        return_result (bool): return structured transfer metadata instead of
            the legacy command output (default: False)
        verify_transfer (bool): verify the transfer using device-reported
            bytes or source and destination sizes when returning structured
            metadata (default: False)
        remote_path_is_dir (bool): whether ``remote_path`` identifies a remote
            directory. If omitted, a trailing path separator identifies a
            directory; otherwise ``remote_path`` is treated as a complete
            remote filename. Set this explicitly for remote-only directories.
        return_filename (bool): return the resolved filename for a successful
            local copy instead of console output. ``return_result=True`` takes
            precedence (default: False)

    Returns:
        The legacy console output on success. When
        ``return_result`` is True, returns a dictionary with these fields:

            * ``status``: ``success``, ``failure``, or ``indeterminate``.
            * ``verified``: ``True`` only when the transfer outcome is
              verified and safe for source cleanup.
            * ``requested_destination`` and ``resolved_destination``:
              credential-redacted destinations.
            * ``bytes_copied``, ``source_size``, and ``destination_size``:
              available transfer and size metadata in bytes.
            * ``verification_method``: present when verified, for example
              ``device_reported_bytes`` or size matching.
            * ``output`` and ``error``: legacy output and a safe error string.
              A prerequisite configuration failure also includes ``phase``.

            Callers must require both ``status == 'success'`` and
            ``verified is True`` before deleting the device source.
        For a successful local copy, ``return_filename=True`` returns the
        copied filename instead of the console output. A falsey transfer result
        is passed through unchanged. ``return_result`` takes precedence.

    Raises:
        TimeLimitExceededOnFileTransfer: A device CLI copy command timed out
            and ``return_result`` is False.
        Exception: A file copy failed and ``return_result`` is False. Errors
            from local file transfers are raised instead of returning ``None``.

    If the server is not specified, below logic applies.

    If no filename is specified, the filename will be based on the device hostname
    and slugified name of the file determined from the local_path.

    The local IP adddress will be determined from the spawned telnet or ssh session.
    A temporary server using the selected protocol will receive the file
    on the host where the script is running.

    If the device is connected via proxy (unix jump host) and the proxy has
    'socat' installed, the upload will be done via the proxy automatically.

    Note: if the file already exists, it will be overwritten.
    """

    fu = FileUtils.from_device(device, protocol=protocol)
    if server:

        if urlparse(local_path).scheme == 'core':
            filename = ''
        else:
            filename = pathlib.Path(os.path.basename(local_path.split(':')[-1]))
            filename = str(slugify((filename.stem.split('.')[0]))) + ''.join(filename.suffixes)

        if remote_path:
            if remote_path_is_dir is None:
                remote_path_is_dir = (
                    pathlib.Path(remote_path).is_dir() or
                    str(remote_path).endswith(('/', '\\')))
            if remote_path_is_dir:
                remote_path = pathlib.Path(remote_path) / filename
        else:
            remote_path = filename

        remote_file_path = str(remote_path)

        server_block = fu.get_server_block(server)
        protocol = server_block.get('protocol', protocol)

        # re-instantiate FileUtils object, now we have protocol
        fu = FileUtils.from_device(device, protocol=protocol)

        if vrf is not None:
            server = fu.get_hostname(server, device, vrf=vrf)
        else:
            server = fu.get_hostname(server, device)
        if port and port != {'http': 80, 'https': 443}.get(protocol):
            if ':' in server and not server.startswith('['):
                server = '[{}]'.format(server)
            server = '{}:{}'.format(server, port)
        effective_server = server
        destination = '{p}://{s}/{f}'.format(p=protocol, s=server, f=remote_path)

        copy_kwargs = dict(kwargs)
        if return_result:
            copy_kwargs['return_result'] = True

        try:
            if vrf is not None:
                output = fu.copyfile(source=local_path,
                                     destination=destination,
                                     device=device,
                                     vrf=vrf,
                                     timeout_seconds=timeout,
                                     **copy_kwargs)
            else:
                output = fu.copyfile(source=local_path,
                                     destination=destination,
                                     device=device,
                                     timeout_seconds=timeout,
                                     **copy_kwargs)
        except Exception as exc:
            if not return_result:
                raise
            result = _copy_failure_result(destination, exc)
            _log_copy_result(local_path, destination, result)
            return result

        if not return_result:
            _log_copy_result(local_path, destination, output)
            return output

        result = _copy_result_from_output(output, destination)
        result['requested_destination'] = redact_url_credentials(destination)
        if verify_transfer:
            result = _verify_copy_result(
                result=result,
                device=device,
                file_utils=fu,
                source=local_path,
                destination_path=None,
                server=effective_server,
                remote_file_path=remote_file_path,
                protocol=protocol,
                timeout=timeout,
            )
        _log_copy_result(local_path, destination, result)
        return result

    # Determine filename and path
    remote_path = remote_path or '.'

    if not pathlib.Path(remote_path).is_dir():
        filename = pathlib.PurePath(remote_path).name
        remote_path = pathlib.Path(remote_path).parent
    else:
        filename = None

    if not filename:
        filename = slugify_filename(device, local_path)

    if timestamp:
        ts = datetime.utcnow().strftime('%Y%m%dT%H%M%S%f')[:-3]
        filename = '{}_{}'.format(filename, ts)

    protocol = protocol or ('https' if device.os == 'iosxe' else 'scp')

    # Re-instantiate FileUtils so it loads the correct implementation
    fu = FileUtils.from_device(device, protocol=protocol)

    destination_path = os.path.join(str(remote_path), str(filename))

    def operation(endpoint):
        with FileServer(protocol=protocol,
                        address=endpoint['local_ip'],
                        path=remote_path,
                        custom=dict(http_auth=http_auth)) as fs:
            local_port = fs.get('port')
            authority, relay = _copy_endpoint_authority(
                endpoint, protocol, local_port)
            try:
                if protocol == 'https':
                    hostname = fs.get('hostname')
                    certificate = fs.get('certificate')
                    authority = '{}:{}'.format(hostname, authority.rsplit(':', 1)[1])
                    fu.url_mapping[hostname] = endpoint['mgmt_src_ip']
                    # Use the known local certificate, including through a relay.
                    fu.get_certificate_details = lambda *args, **kwargs: (
                        certificate, hostname)
                if protocol in ['scp', 'http', 'https']:
                    fs_credentials = fs.get('credentials', {}).get(protocol, {})
                    username = fs_credentials.get('username', '')
                    password = to_plaintext(fs_credentials.get('password', ''))
                    if protocol == 'https':
                        kwargs.setdefault('username', username)
                        kwargs.setdefault('password', password)
                    destination = f'{protocol}://{username}:{password}@'
                else:
                    destination = f'{protocol}://'
                destination += f'{authority}/{filename}'
                fu.validate_and_update_url = lambda url, *args, **kwargs: url  # override to avoid url changes
                fu.get_server = lambda *args, **kwargs: None  # override to suppress log messages
                copy_kwargs = dict(kwargs)
                if return_result:
                    copy_kwargs['return_result'] = True
                return fu.copyfile(source=local_path,
                                   destination=destination,
                                   timeout_seconds=timeout,
                                   device=device,
                                   vrf=vrf,
                                   interface=endpoint['mgmt_interface'],
                                   protocol=protocol,
                                   **copy_kwargs)
            finally:
                stop_proxy_relay(endpoint['proxy_device'], relay)
    try:
        output = _copy_with_runtime_proxy_retry(
            device, {'mgmt_src_from_local': True}, operation)
    except Exception as exc:
        log.error(
            "Failed to transfer file from '%s' using '%s' with timeout %s seconds: %s",
            device.name, protocol, timeout,
            str(exc) if isinstance(exc, TimeLimitExceededOnFileTransfer) else type(exc).__name__)
        if return_result:
            result = _copy_failure_result(destination_path, exc)
            result['requested_destination'] = destination_path
            _log_copy_result(local_path, destination_path, result)
            return result
        raise

    if return_filename and output and not return_result:
        return filename

    if not return_result:
        _log_copy_result(local_path, destination_path, output)
        return output

    result = _copy_result_from_output(output, destination_path)
    result['requested_destination'] = destination_path
    # The temporary FileServer URL is not a durable artifact location. Map
    # its final filename back to the local filesystem path. This also preserves
    # a filename selected by FileUtils after an overwrite retry.
    result['resolved_destination'] = _copy_local_destination_path(
        result, remote_path, filename)
    if verify_transfer:
        result = _verify_copy_result(
            result=result,
            device=device,
            file_utils=fu,
            source=local_path,
            destination_path=result['resolved_destination'],
            server=None,
            remote_file_path=None,
            protocol=protocol,
            timeout=timeout,
        )
    _log_copy_result(local_path, destination_path, result)
    return result


def get_available_space_after_cleanup(device, directory):
    """Get available space after a cleanup batch.

    Platforms can override this API when they provide a concise space query.
    The generic implementation preserves the existing directory-query
    behavior.

    Args:
        device ('obj'): Device object.
        directory ('str'): Directory to check.

    Returns:
        int or None: Available bytes, or None when space cannot be verified.
    """
    return device.api.get_available_space(directory=directory)


def get_file_size_from_server(device,
                              server,
                              path,
                              protocol,
                              timeout=300,
                              fu_session=None):
    """ Get file size from the server
    Args:
        device ('Obj'): Device object
        server ('str'): server address or hostname
        path ('str'): file path on server to check
        protocol ('srt'): protocol used to check file size
        timeout ('int'): check size timeout in seconds
        fu_session ('obj'): existing FileUtils object to reuse
    Returns:
         integer representation of file size in bytes
    Raises:
        RuntimeError: If the proxy relay cannot be started.
    """
    if fu_session:
        return _get_file_size_from_server(device,
                                          server,
                                          path,
                                          protocol,
                                          timeout=timeout,
                                          fu_session=fu_session)
    with FileUtils(testbed=device.testbed) as fu:
        return _get_file_size_from_server(device,
                                          server,
                                          path,
                                          protocol,
                                          timeout=timeout,
                                          fu_session=fu)


def _raise_redacted_file_size_error(error):
    """Re-raise file-size errors without exposing URL credentials."""
    raw_error = str(error)
    display_error = redact_url_credentials(raw_error)

    if isinstance(error, NotImplementedError):
        raise NotImplementedError(display_error) from None

    if isinstance(error, FileNotFoundError) or 'not found' in raw_error.lower():
        raise FileNotFoundError(display_error) from None

    raise Exception(
        "Failed to get file size : {}".format(display_error)
    ) from None


def _get_file_size_from_server(device,
                               server,
                               path,
                               protocol,
                               timeout=300,
                               fu_session=None):
    """ Get file size from the server (works for sftp and ftp)
        If a proxy (unix jump host) is configured on the device, the stat is done
        via the proxy using a short-lived socat relay (proxy:relay_port -> server:port).
        Args:
            server ('str'): server address or hostname
            path ('str'): file path on server to check
            protocol ('srt'): protocol used to check file size
            timeout ('int'): check size timeout in seconds
            fu_session ('obj'): existing FileUtils object to reuse
        Returns:
             integer representation of file size in bytes
        """
    proxy = device.api.get_proxy()
    if proxy:
        proxy_dev = (device.api.convert_server_to_linux_device(proxy)
                     or device.testbed.devices.get(proxy))
    else:
        proxy_dev = None

    if proxy_dev:
        proxy_dev.connect()

        url = '{p}://{s}/{f}'.format(p=protocol, s=server, f=path)
        url = fu_session.validate_and_update_url(url, device=device)

        # We `urlsplit()` the validated URL to (1) extract the real remote endpoint
        # for the proxy relay, and (2) later `urlunsplit()` a new URL whose netloc
        # points to the proxy (proxy_host:relay_port) while preserving scheme,
        # userinfo, path, query, and fragment.
        parsed = urlsplit(url)
        remote_ip = parsed.hostname
        if not remote_ip:
            raise Exception(
                "Unable to determine remote host from URL: "
                f"{redact_url_credentials(url)}"
            )

        default_ports = {
            'ftp': '21',
            'http': '80',
            'https': '443',
            'scp': '22',
            'sftp': '22',
            'ssh': '22',
            'tftp': '69',
        }
        remote_port = str(parsed.port) if parsed.port else default_ports.get(parsed.scheme)
        if not remote_port:
            raise Exception(f'Unable to determine remote port for protocol {parsed.scheme!r}')

        socat_protocol = 'UDP4' if parsed.scheme == 'tftp' else 'TCP4'
        relay = proxy_dev.api.start_socat_relay(
            remote_ip=remote_ip,
            remote_port=remote_port,
            protocol=socat_protocol)
        if not relay:
            raise RuntimeError('Unable to set up proxy relay for file verification')
        relay_port, relay_id = relay

        try:
            # Redirect the URL's netloc to proxy_host:relay_port, keeping any
            # userinfo.
            proxy_host = fu_session.get_hostname(proxy)
            userinfo = ''
            if parsed.username:
                if parsed.password is not None:
                    userinfo = f'{parsed.username}:{parsed.password}@'
                else:
                    userinfo = f'{parsed.username}@'
            proxied_netloc_base = f'{userinfo}{proxy_host}'

            proxied_url = urlunsplit((
                parsed.scheme,
                f'{proxied_netloc_base}:{relay_port}',
                parsed.path,
                parsed.query,
                parsed.fragment,
            ))

            return fu_session.stat(
                target=proxied_url,
                timeout_seconds=timeout,
            ).st_size
        except Exception as e:
            _raise_redacted_file_size_error(e)
        finally:
            proxy_dev.api.stop_socat_relay(relay_id)

    # No proxy: do a direct stat on the validated URL.
    url = '{p}://{s}/{f}'.format(p=protocol, s=server, f=path)
    url = fu_session.validate_and_update_url(url, device=device)
    try:
        return fu_session.stat(target=url, timeout_seconds=timeout).st_size
    except NotImplementedError as e:
        log.warning(
            'The protocol {} does not support file listing, unable to get file '
            'size.'.format(protocol))
        _raise_redacted_file_size_error(e)
    except FileNotFoundError as e:
        log.error("Can not find file {} on server {}".format(path, server))
        _raise_redacted_file_size_error(e)
    except Exception as e:
        _raise_redacted_file_size_error(e)


def modify_filename(device,
                    file,
                    directory,
                    protocol,
                    server=None,
                    append_hostname=False,
                    check_image_length=False,
                    limit=63,
                    unique_file_name=False,
                    unique_number=None,
                    new_name=None):
    """ Truncation is done such that protocol:/directory/image should not
        exceed the limited characters.
        This for older devices, where it does not allow netboot from rommon,
        if image length is more than provided limit (63 characters by default).
        Returns truncated image name, if protocol:/directory/image length
        exceeds limit, else image return without any change
        Args:
            device
            file ('str'): the file to be processed
            directory ('str'): the directory where the image will be copied
            protocol ('str'): the protocol used in the url
            server ('str'): server address used in calculation, if not provided then it
                            will take the longest server address from the testbed
            append_hostname ('bool'): option to append hostname to the end of the file
            check_image_length ('bool'): option to check the name length exceeds the limit
            limit ('int'): character limit of the url, default 63
            unique_file_name ('bool'): append a six digit random number to the end of
                                        file name to make it unique
            unique_number ('int'): provide a number to be used with unique_file_name
                                    instead of a random one
            new_name ('str'): replace original file name with new_name

        Raises:
            ValueError
        Returns:
            truncated image name
            """
    if not server:
        server = device.api.get_longest_server_address()

    if new_name:
        file = new_name

    image_name, image_ext = os.path.splitext(file)
    if check_image_length:
        log.info(
            'Checking if file length exceeds the limit of {}'.format(limit))
        url = ''.join([protocol, ':/', server, '//', directory])

        if not url.endswith('/'):
            url = url + '/'
        if len(url) + len(image_ext) + 1 > limit:
            raise ValueError('The length of the directory URL already exceeds'
                             ' {} characters.'.format(limit))

        length = len(url) + len(file)

        # counts hostname in length if provided
        if append_hostname:
            length += len(device.name) + 1

        # counts random number in length.  6 digits + underscore = 7
        if unique_file_name:
            length += 7

        # truncate image
        if length > limit:
            # always negative number
            diff = limit - length
            if abs(diff) > len(image_name):
                raise Exception('File name {} does not have enough '
                                'characters {} to truncate.'.format(
                                    image_name, abs(diff)))
            image_name = image_name[:diff]

    if append_hostname:
        image_name += '_' + device.name

    if unique_file_name:
        if unique_number:
            image_name += '_' + str(unique_number)
        else:
            rand_num = random.randint(100000, 999999)
            image_name += '_' + str(rand_num)

    new_name = ''.join([image_name, image_ext])
    if new_name != file:
        log.info('File name changed to {}'.format(new_name))

    return new_name


def get_longest_server_address(device):
    """
    get the longest server address from the devices's testbed
    Args:
        device ('obj'): Device object
    Returns:
        the longest address in the testbed
    """
    addresses = []
    for server in device.testbed.servers.values():
        addr = server.get('address', '')
        if isinstance(addr, list):
            addresses.extend(addr)
        else:
            addresses.append(addr)

    if addresses:
        return max(addresses, key=len)


def delete_file_on_server(testbed,
                          server,
                          path,
                          protocol='sftp',
                          timeout=300,
                          fu_session=None):
    """ delete the file from server
    Args:
        testbed ('obj'): testbed object containing the server info
        server ('str"): server address or hostname
        path ('str'): file path on server
        protocol ('str'): protocol used for deletion, defaults to sftp
        timeout ('int'):  connection timeout
    Returns:
        None
    """
    if fu_session:
        return _delete_file_on_server(server,
                                      path,
                                      protocol=protocol,
                                      timeout=timeout,
                                      fu_session=fu_session)
    with FileUtils(testbed=testbed) as fu:
        return _delete_file_on_server(server,
                                      path,
                                      protocol=protocol,
                                      timeout=timeout,
                                      fu_session=fu)


def _delete_file_on_server(server,
                           path,
                           protocol='sftp',
                           timeout=300,
                           fu_session=None):

    url = '{p}://{s}/{f}'.format(p=protocol, s=server, f=path)
    url = fu_session.validate_and_update_url(url)

    try:
        return fu_session.deletefile(target=url, timeout_seconds=timeout)
    except Exception as e:
        raise Exception("Failed to delete file : {}".format(str(e)))


def tftp_config(device, server, cfg_block, timeout=120):
    """ tftp_config proc
    Args:
        device ('obj'): Device object
        testbed ('obj'): testbed object containing the server info
        server ('str"): Embedded pyATS File Transfer Server in testbed yaml
        cfg_block ('str'): Configuration block
    Returns:
        None
    """

    try:
        PATH = server.get('myftpserver').get('custom').get('scale_config_path')
        proto = server.get('myftpserver').get('protocol')
    except Exception:
        raise Exception('custom.scale_config_path and protocol is mandatory.')

    log.info('ftp/tftp server path: {}'.format(PATH))
    FileName = device.alias + '_config_tmp_file'

    try:
        f = open(PATH + FileName, 'w')
        f.write(cfg_block)
        f.close()
    except Exception:
        f.close()
        raise Exception('Error when writing config file {}.\
            Check ftp_PATH.'.format(FileName))

    try:
        log.info(
            'Copy config file {0} to device {1}'.format(
                FileName, device.hostname))
        device.api.copy_to_device(protocol=proto,
                                  server='myftpserver',
                                  remote_path=PATH + FileName,
                                  local_path='bootflash:/')

        log.info(
            'Merge to running-config on device {0}'.format(
                device.hostname))
        device.api.copy_file_to_running_config(
            'bootflash:', FileName, timeout=timeout)

    except Exception:
        raise Exception(
            'TFTP config failed on device {}'.format(device.hostname))
    finally:
        log.info('Remove configuration files located at remote path')
        file_list = glob.glob(PATH + FileName)
        for f in file_list:
            os.remove(f)

        log.info('Delete local configuration files in bootflash')
        device.execute('delete /force ' + FileName)


def _ordered_ssh_services(server_block):
    """Return SSH services by numeric order, then exported insertion order."""
    services = server_block.get('services', {}) or {}
    if not isinstance(services, Mapping):
        return []
    ordered = []
    for index, (name, service) in enumerate(services.items()):
        if not isinstance(service, Mapping) or service.get('protocol') != 'ssh':
            continue
        order = service.get('order')
        ordered.append((service.get('application') != 'proxy',
                        order if isinstance(order, int) else float('inf'),
                        index, name, service))
    ordered.sort(key=lambda item: item[:3])
    return [(name, service) for _, _, _, name, service in ordered]


def convert_server_to_linux_device(device, server):
    """
    Args
        converts a server block to a device object
        device ('obj'): Device object
        server ('str'): server hostname

    Returns:
        A Device object that can be connected, or None if no server block exists
    """
    with FileUtils(testbed=device.testbed) as fu:
        server_block = fu.get_server_block(server)
        hostname = fu.get_hostname(server)

    if server_block:
        exported = getattr(device.testbed, 'servers', {}).get(
            server, server_block)
        exported = exported if isinstance(exported, Mapping) else server_block
        services = copy.deepcopy(exported.get('services', {}) or {})
        connection = {
            'ip': hostname,
            'protocol': 'ssh',
            # A user SSH config may disable password authentication. Server
            # blocks carry their own credentials, so make that authentication
            # method available to Unicon for this generated connection.
            'ssh_options': '-o PasswordAuthentication=yes',
        }
        ssh_services = _ordered_ssh_services(exported)
        if ssh_services:
            port = ssh_services[0][1].get('port')
            if port is not None:
                connection['port'] = _validate_tcp_port(port)
        custom = copy.deepcopy(exported.get('custom', {}) or {})
        custom.setdefault('abstraction', {'order': ['os']})
        return Device(
            name=server,
            os="linux",
            credentials=server_block.get("credentials"),
            connections={"linux": connection},
            custom=custom,
            services=services,
            # Credentials can contain pyATS SecretString/NestedAttrDict
            # instances that are not deepcopy-safe.  They are already passed
            # to Device through the dedicated credentials argument and are not
            # server-selection metadata.
            server_metadata=copy.deepcopy({
                key: value for key, value in exported.items()
                if key != 'credentials'
            }),
            type="linux",
            testbed=device.testbed,
        )


def get_username_password(device, username=None, password=None, creds=None):
    """ Gets the username and password to use to log into the device console.
    """
    if username is None or password is None:
        if hasattr(device, 'credentials') and device.credentials:
            if creds is not None:
                cred = creds[0] if isinstance(creds, list) else creds
            # only 1 credential, but not 'default'
            elif len(device.credentials) == 1:
                for name in device.credentials:
                    cred = name
            else:
                cred = 'default'
            username = device.credentials.get(cred, {}).get("username", "")
            password = to_plaintext(
                device.credentials.get(cred, {}).get("password", ""))
        else:
            username = device.tacacs.get("username", "")
            password = device.passwords.get("line", "")

    if not username or not password:
        raise Exception("No username or password was provided.")

    return username, password


def compared_with_running_config(device, config):
    """ Show difference between given config and current config
        Args:
            config ('dict'): Config to compare with
        Raise:
            None
        Returns:
            Diff
    """
    current = device.api.get_running_config_dict()
    diff = Diff(current, config)

    diff.findDiff()

    return diff


def diff_configuration(device, config1, config2):
    """ Show difference between two configurations
        Args:
            config1 ('str'): Configuration one
            config2 ('str'): Configuration two
        Raise:
            None
        Returns:
            Diff
    """
    configObject1 = Config(config1)
    configObject2 = Config(config2)
    configObject1.tree()
    configObject2.tree()

    diff = Diff(configObject1.config, configObject2.config)

    diff.findDiff()

    return diff


def dynamic_diff_parameterized_running_config(device,
                                              base_config,
                                              mapping,
                                              running_config=None):
    """ Parameterize device interface from the configuration and return the parameterized configuration
        with respect to the mapping.
        Args:
            base_config ('str'): Content of the base config
            mapping ('dict'): Interface to variable mapping
            ex.) {'Ethernet2/1-48': '{{ int_1 }}', 'Ethernet5': '{{ int_2 }}'}
            running_config ('str'): The running config. If set to None, running config will be retrieved
                from currently connected device
        Raise:
            None
        Returns:
            Templated Config ('str'): The config that is parameterized
    """
    if running_config is None:
        running_config = device.execute('show running-config')

    output = diff_configuration(device, base_config,
                                running_config).diff_string('+')
    converted_map = {}

    # Make sure each mapping is not in short form
    for interface, variable in mapping.items():
        full_info = device.execute(
            'show interface {}'.format(interface)).split(' ')
        if len(full_info) > 0:
            # Assume full interface name is first word of output
            converted_map.setdefault(full_info[0], variable)
        else:
            raise Exception("Invalid interface short form")

    for interface, variable in converted_map.items():
        output = output.replace(' {} '.format(interface),
                                ' {} '.format(variable))
        output = output.replace(' {}\n'.format(interface),
                                ' {}\n'.format(variable))

    # Remove the end markers that are not at the end of file
    # End of file end markers will have the pattern '\nend' or '\nend '
    output = output.replace('\nend \n', '\n')
    output = output.replace('\nend\n', '\n')

    return output


def dynamic_diff_create_running_config(device, mapping, template, base_config):
    """ Creates a merged running config from template dynamic diff with
        variables replaced by mapping and merged with base config
        Args:
            mapping ('dict'): Variable to interface mapping
            ex.) {'{{ int_1 }}': 'Ethernet2/1-48', '{{ int_2 }}': 'Ethernet5'}
            template ('str'): Content of the dynamic diff template
            base_config ('str'): Content of the base config
        Raise:
            None
        Returns:
            Config ('str'): The merged running config from template
    """
    for variable, value in mapping.items():
        template = template.replace(variable, value)

    # Remove all end markers if any
    template = template.replace('\nend \n', '\n')
    template = template.replace('\nend\n', '\n')
    if template.endswith('\nend'):
        template = template[:-4]
    if template.endswith('\nend '):
        template = template[:-5]

    return '{}{}'.format(template, base_config)


def save_info_to_file(filename, parameters, header=[], separator=','):
    """ save information to a file in runtime directory
        Args:
            filename ('str'): Log file name
            parameters ('list'): Parameters list
            header ('list'): Header list
            separator ('str'): Separator for the parameters

            example for traffic loss:
                parameters = ['TC1', 'PE1-PE2-1000pps', '0.0', 'PASSED']
                header = ['uid', 'flows', 'outage', 'result']
                save_info_to_file('logs.txt', parameters, header=header)

                - in logs.txt
                uid,flows,outage,result
                TC1,PE1-PE2-1000pps,0.0,PASSED

        Returns:
            None
    """
    log_file = runtime.directory + "/" + filename
    hasFile = os.path.isfile(log_file)

    params = [str(p) for p in parameters]
    with open(log_file, 'a+') as f:
        if not hasFile and header:
            f.write(separator.join(header) + '\n')
        f.write(separator.join(params) + '\n')


def string_to_number(word):
    """ Converts from number(string) to number(integer)
        Args:
            word (`str`): number (string)
        Raise:
            Exception
        Returns:
            ret_num ('int|float'): number (integer|float)

        Example:

        >>> dev.api.string_to_number('1')
        1

        >>> dev.api.string_to_number('1.1')
        1.1

    """
    try:
        ret_num = int(word)
    except Exception:
        try:
            ret_num = float(word)
        except Exception:
            raise Exception(
                "'{word}' could not be converted to number.".format(word=word))

    return ret_num


def number_to_string(number):
    """ Converts from number(integer|float) to number(string)
        Args:
            number (`int|float`): number (integer|float)
        Raise:
            Exception
        Returns:
            ret_str ('str'): number (string)

        Example:

        >>> dev.api.number_to_string(1)
        '1'

        >>> dev.api.number_to_string(1.1)
        '1.1'

        >>> dev.api.number_to_string('1')
        '1'

        >>> dev.api.number_to_string('1.1')
        '1.1'

    """
    # if string, try to convert to number(string)
    if isinstance(number, str):
        try:
            number = float(number) if '.' in number else int(number)
        except Exception:
            try:
                number = float(number)
            except Exception:
                raise Exception(
                    "'{number}' could not be converted to string from number.".
                    format(number=number))

    if not isinstance(number, (int, float)):
        raise Exception(
            "'{number}' could not be converted to string from number.".format(
                number=number))

    try:
        ret_str = str(number)
    except Exception:
        raise Exception(
            "'{number}' could not be converted to string from number.".format(
                number=number))
    return ret_str


def get_list_items(name, index, index_end='', to_num=False, to_str=False):
    """ Get one or any of list items
        Args:
            name (`list`): list data
            index (`int`): number of index for list to get
            index_end (`int`): end number of index for list to get
            to_num (`bool`): flag to change value from str to number
            to_str (`bool`): flag to change value from number to str
        Raise:
            Exception
        Returns:
            ret_item (`any`): one or any of list items

        Example:

        >>> dev.api.get_list_items([1,2,3], 0)
        1

        >>> dev.api.get_list_items([[1,4],2,3], 0)
        [1, 4]

        >>> dev.api.get_list_items([[1,4],2,3], 1, to_str=True)
        '2'

        >>> dev.api.get_list_items([[1,4],2,'3'], 2, to_str=True)
        '3'

        >>> dev.api.get_list_items([[1,4], 2, '3'], 2, to_num=True)
        3

        >>> dev.api.get_list_items([[1,4], 2, '3'], 1, 2)
        [2, '3']

    """

    if not isinstance(name, list):
        raise Exception("{name} was not list.".format(name=name))

    try:
        ret_item = name[index:index_end + 1] if index_end else name[index]
    except BaseException:
        raise Exception("Could not get the item from {name}".format(name=name))
    if to_num:
        ret_item = string_to_number(ret_item)
    elif to_str:
        ret_item = number_to_string(ret_item)
    return ret_item


def get_dict_items(name,
                   keys,
                   contains='',
                   to_num=False,
                   to_str=False,
                   headers=False,
                   regex=False):
    """ Get one or any of dict items
        Args:
            name (`dict`): dict data
            key (`str|int|list`): key in dict. one or any
            contains (`str`): filter with Dq by this keyword
            regex (`bool`): if use regex for contains
            to_num (`bool`): flag to change value from str to number
            to_str (`bool`): flag to change value from number to str
            headers (`bool`): if return contains headers, or not
        Raise:
            Exception
        Returns:
            ret_item (`any`): list of one or of dict key/value items

        Example:

            bgp = {
                'id': '65000',
                'shutdown': False,
                'address_family': {
                    'ipv4': {
                        'total_neighbor': 3,
                        'neighbors': {
                            '10.1.1.1': {
                                'status': 'up',
                                'routes': 10,
                            },
                            '10.2.2.2': {
                                'status': 'down',
                                'routes': '20',
                            },
                            '10.3.3.3': {
                                'status': 'up',
                                'routes': 30
                            }
                        }
                    }
                }
            }

            Some examples with above structure data.

            >>> dev.api.get_dict_items(bgp, 'neighbors')
            [['10.1.1.1'], ['10.2.2.2'], ['10.3.3.3']]

            >>> dev.api.get_dict_items(bgp, ['id', 'shutdown'])
            [['65000', False]]

            >>> dev.api.get_dict_items(bgp, ['neighbors', 'routes', 'status'])
            [['10.1.1.1', 10, 'up'], ['10.2.2.2', '20', 'down'], ['10.3.3.3', 30, 'up']]

            >>> dev.api.get_dict_items(bgp, ['neighbors', 'routes', 'status'], 'ipv4')
            [['10.1.1.1', 10, 'up'], ['10.2.2.2', '20', 'down'], ['10.3.3.3', 30, 'up']]

            >>> dev.api.get_dict_items(bgp, ['neighbors', 'routes', 'status'], '10.1.1.1')
            [['10.1.1.1', 10, 'up']]

            >>> dev.api.get_dict_items(bgp, ['neighbors', 'routes', 'status'], ['10.1.1.1', '10.2.2.2])
            [['10.1.1.1', 10, 'up'], ['10.2.2.2', '20', 'down']]

            >>> dev.api.get_dict_items(bgp, 'routes', ['10.1.1.1', '10.2.2.2'])
            [[10], ['20']]

            >>> dev.api.get_dict_items(bgp, 'routes', ['10.1.1.1', '10.2.2.2'], to_str=True)
            [['10'], ['20']]

            >>> dev.api.get_dict_items(bgp, 'routes', ['10.1.1.1', '10.2.2.2'], to_num=True)
            [[10], [20]]

            >>> dev.api.get_dict_items(bgp, ['neighbors', 'routes', 'status'], ['10.1.1.1', '10.2.2.2])
            [['10.1.1.1', 10, 'up'], ['10.2.2.2', '20', 'down']]

            (Speceial case) if only one item in list, it will return value without list.
            >>> dev.api.get_dict_items(bgp, 'routes', '10.1.1.1')
            10

    """

    ret_item = []

    if not isinstance(name, dict):
        raise Exception("{name} was not dict.".format(name=name))

    if contains:
        if isinstance(contains, list):
            name2 = {}
            for item in contains:
                name2 = merge_dict(
                    name2,
                    Dq(name).contains(item, regex=regex).reconstruct())
            name = name2
        else:
            name = Dq(name).contains(contains, regex=regex).reconstruct()
    if isinstance(keys, list):
        ret_item.append(keys)
        value_lists = []
        for key in keys:
            dq_list = Dq(name).get_values(key)
            if len(keys) != len(dq_list):
                dq_list = sorted(set(dq_list), key=dq_list.index)
            value_list = [value for value in dq_list]
            value_lists.append(value_list)
        for i in range(len(value_list)):
            item_row = [item_column[i] for item_column in value_lists]
            ret_item.append(item_row)
    else:
        ret_item.append([keys])
        # get values by Dq
        dq_list = Dq(name).get_values(keys)
        dq_list = sorted(set(dq_list), key=dq_list.index)
        for value in dq_list:
            if to_num:
                ret_item.append([string_to_number(value)])
            elif to_str:
                ret_item.append([number_to_string(value)])
            else:
                ret_item.append([value])
    if headers is False:
        ret_item.pop(0)
    # special case. if only one item, return just one without list for ease of
    # use
    if len(ret_item) == 1 and len(ret_item[0]) == 1:
        ret_item = ret_item[0][0]
    return ret_item


def get_interfaces(device, link_name=None, opposite=False, phy=False, num=0):
    """ Get current or opposite interface from topology section of testbed file

        Args:
            device ('obj'): Device object
            link_name ('str'): link name
            opposite ('bool'): find opposite device interface
            phy ('bool'): find only physical interface
            num ('int'): num of interface to return

        Returns:
            topology dictionary

        Raises:
            None

    """
    # Example topology section in testbed yaml file:
    #         topology:
    #             # D1:
    #             Device1:
    #                 interfaces:
    #                     ge-0/0/1.0:
    #                         alias: D1-D2-1
    #                         link: D1-D2-1
    #                         type: ethernet
    #             # D2:
    #             Device2:
    #                 interfaces:
    #                     ge-0/0/0.0:
    #                         alias: D1-D2-1
    #                         link: D1-D2-1
    #                         type: ethernet
    if link_name:
        try:
            link = device.testbed.find_links(
                interfaces__device__name=device.name, name=link_name).pop()
        except Exception as e:
            log.error(str(e))
            return None
        intf_list = link.find_interfaces(
            device__name=Not(device.name) if opposite else device.name)
    else:
        intf_list = device.find_interfaces()

    if intf_list:
        intf_list.sort()

        if num > 0 and num <= len(intf_list):
            return intf_list[num - 1]
        phy_intf_list = []
        if phy:
            for intf in intf_list:
                phy_intf = copy.copy(intf)
                phy_intf.name = phy_intf.name.split('.')[0]
                phy_intf_list.append(phy_intf)

        return phy_intf_list if phy else intf_list
    else:
        return {}


def get_interface_interfaces(device,
                             link_name=None,
                             opposite=False,
                             phy=False,
                             num=0):
    """ Get current or opposite interface from topology section of testbed file

        Args:
            device ('obj'): Device object
            link_name ('str'): link name
            opposite ('bool'): find opposite device interface
            phy ('bool'): find only physical interface
            num ('int'): num of interface to return

        Returns:
            topology dictionary

        Raises:
            None
    """
    return get_interfaces(device=device,
                          link_name=link_name,
                          opposite=opposite,
                          phy=phy,
                          num=num)


def get_power_cycler_configs(device):
    """Get power cycler peripheral configs for a device

    Args:
        device ('obj'): Device object

    Raises:
        Exception if powercycler info (including the outlets corresponding
        to the devices power supplies) are not supplied

    Returns:
        list of tuples, each tuple has format:
        (powercycler configuration, list of outlets)
    """

    # Find device's power cycler information
    power_cyclers = getattr(device, 'peripherals', {}).get('power_cycler')
    if not power_cyclers:
        raise Exception(
            "Powercycler information is not provided in the testbed YAML file "
            f"for device '{device.name}'\n"
        )

    # type(device['peripherals']['power_cycler']) should be a list to support
    # redundant PDUs. It can also be a dict in case of single PDU (legacy).
    if isinstance(power_cyclers, dict):
        power_cyclers = [power_cyclers]

    pcs = []

    for power_cycler in power_cyclers:
        power_cycler = dict(power_cycler)
        if not power_cycler.get('host'):
            raise Exception(
                f"Powercycler host/IP is missing for device '{device.name}'."
            )
        # Cyberswitching based powercyclers require the testbed object
        power_cycler['testbed'] = device.testbed
        power_cycler['device'] = device
        outlets = power_cycler.get('outlets', [])
        if not outlets:
            log.warning(
                "Powercycler outlets have not been provided:\n"
                f"    Device: {device.name}\n"
                f"    Powercycler info: {power_cycler}"
            )
        pcs.append((power_cycler, outlets))

    return pcs


def get_power_cyclers(device):
    """Get power cycler peripherals for a device

    Args:
        device ('obj'): Device object

    Raises:
        Exception if powercycler info (including the outlets corresponding
        to the devices power supplies) are not supplied

    Returns:
        list of tuples, each tuple has format:
        (initialized powercycler, list of outlets)
    """

    return [
        (PowerCycler(**power_cycler), outlets)
        for power_cycler, outlets in get_power_cycler_configs(device)
    ]


def verify_pcap_has_imcp_destination_unreachable(pcap_location,
                                                 msg_type=3,
                                                 msg_code=0):
    """ Verify that the pcap file has messages with imcp destination
        unreachable with type and code

        Args:
            pcap_location ('str'): location of pcap file
            msg_type ('int'): pcap message type
            msg_code ('int'): pcap message code
        Returns:
            Boolean if icmp destination reachable message in pcap
    """

    try:
        import scapy.all
        rdpcap = scapy.all.rdpcap
        ICMP = scapy.layers.inet.ICMP
        ICMPv6 = scapy.layers.inet6._ICMPv6
        ICMPv6DestUnreach = scapy.layers.inet6.ICMPv6DestUnreach
    except ImportError:
        raise ImportError(
            'scapy is not installed, please install it by running: '
            'pip install scapy') from None

    pcap_object = rdpcap(pcap_location)

    for packet in pcap_object:
        if (packet.haslayer(ICMP) and packet.getlayer(ICMP).type == msg_type
                and packet.getlayer(ICMP).code == msg_code):
            return True
    return False


def verify_pcap_has_imcpv6_destination_unreachable(pcap_location,
                                                   msg_type=1,
                                                   msg_code=3):
    """ Verify that the pcap file has messages with imcpv6 destination
        unreachable with type and code

        Args:
            pcap_location ('str'): location of pcap file
            msg_type ('int'): pcap message type
            msg_code ('int'): pcap message code
        Returns:
            Boolean if icmpv6 destination reachable message in pcap
    """

    try:
        import scapy.all
        rdpcap = scapy.all.rdpcap
        ICMP = scapy.layers.inet.ICMP
        ICMPv6 = scapy.layers.inet6._ICMPv6
        ICMPv6DestUnreach = scapy.layers.inet6.ICMPv6DestUnreach
    except ImportError:
        raise ImportError(
            'scapy is not installed, please install it by running: '
            'pip install scapy') from None

    pcap_object = rdpcap(pcap_location)

    for packet in pcap_object:
        if (packet.haslayer(ICMPv6DestUnreach)
                and packet.getlayer(ICMPv6DestUnreach).type == msg_type
                and packet.getlayer(ICMPv6DestUnreach).code == msg_code):
            return True
    return False


def slugify(word):
    """ update all special characters in string to underscore
        Args:
            word (`str`): string which you want to convert special characters in the word to underscore
        Raise:
            Exception
        Returns:
            word

        Example:

        >>> dev.api.slugify('Ethernet1/1.100')
        Ethernet1_1_100

        >>> dev.api.slugify('2020-05-26_14:15:36.555')
        2020_05_26_14_15_36_555

    """
    return re.sub(r'\W+', '_', word)

def slugify_filename(device, local_path, suffixes=None):
    """
    Build a safe export filename from a device local_path.

    Preserves multi-part suffixes (e.g. .tar.gz) if in suffixes list
    but still slugifies base. Hostname is prepended if not already in filename.
    """
    if suffixes is None:
        suffixes = [".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst"]

    device_hostname = device.hostname 
    filename = pathlib.Path(local_path.split(':')[-1])

    # Determine if we have a multi-part suffix
    full_suffix = ''.join(filename.suffixes)
    if full_suffix in suffixes:
        base = slugify(filename.name.split(full_suffix)[0])
        preserved_suffix = full_suffix
    else:
        base = slugify(filename.stem)
        preserved_suffix = filename.suffix

    # Add hostname if missing
    if device_hostname not in str(filename):
        base = f"{device_hostname}_{base}"

    return f"{base}{preserved_suffix}"


def repeat_command_save_output(device, command, command_interval,
                               command_count, report_file):
    """
        Execute the {command} on the device and store the output to file, can
        repeat the same command with {command_count} and a sleep interval with
        {command_interval}.

        Args:
            command ('str'): Command to run on device
            command_interval ('int'): Waiting between command calls
            command_count ('int'): Number of times to call command
            report_file ('str'): File name to store in archive

        Raises:
            Parser and python file exceptions

        Returns:
            None
    """
    command_output_data = ""

    for i in range(command_count):
        log.info("Iteration: {}".format(str(i)))
        command_output_data += "\nIteration {iteration} of \"{command}\":\n".format(
            iteration=i, command=command)
        try:
            command_output_data += device.execute(command)

        except Exception as e:
            raise Exception("Failed to execute command {} error: {}".format(
                command, str(e)))

        time.sleep(command_interval)
        log.info("Going to sleep for {command_interval}".format(
            command_interval=command_interval))
    path = "{}/{}.txt".format(runtime.directory, report_file)
    try:
        with open(path, "w") as report_file_object:
            report_file_object.write(command_output_data)

    except Exception as e:
        raise Exception("Failed to write file {} error: {}".format(
            path, str(e)))

    return path


def send_email(from_email,
               to_email,
               subject='',
               body='',
               attachments=None,
               html_email=False,
               html_body=''):
    """
        Send an email from execution server where pyATS runs.
        Plain or HTML email can be sent.

        Args:
            from_email (list/str): list or string-list of addresses to be used
                                   in the generated email's "From:" field.
            to_email(list/str): list or string-list of addresses to be used
                                in the generated email's "To:" field.
            subject (str): alternate subject for the report email
            body (string): message body in the email
            attachments (list): list of attachments paths
            html_email (bool): flag to enable alternative email format
            html_body (string): html content

        Raises:
            python file exceptions

        Returns:
            None
    """
    email = EmailMsg(from_email, to_email, subject, body, attachments,
                     html_email, html_body)
    email.send()


def get_tolerance_min_max(value, expected_tolerance):
    """
       Get minimum and maximum tolerance range

        Args:
            value(int): value to find minumum and maximum range
            expected_tolerance ('int'): Expected tolerance precentage

        Returns:
            minimum and maximum value of tolerance
    """
    # Convert it to int
    value = int(value)

    # Expected tolerance %
    tolerance = (value * expected_tolerance) / 100

    # Minimum tolerance value
    min_value = abs(value - tolerance)

    # Maximum tolerance value
    max_value = abs(value + tolerance)

    return (min_value, max_value)


def verify_mpls_experimental_bits(pcap_location, expected_dst_address,
                                  expected_bit_value):
    """ Verify the first packet to have expected_dst_address has the
        MPLS experiement bits set to expected_bit_value

    Args:
        pcap_location (obj): PCAP file location
        expected_dst_address (str): Destination IP address to search for
        expected_bit_value (int): Expected bit value to check
    """

    try:
        from scapy.contrib.mpls import MPLS
        from scapy.all import rdpcap, IP, Raw
    except ImportError:
        raise ImportError(
            'scapy is not installed, please install it by running: '
            'pip install scapy') from None

    pcap_object = rdpcap(pcap_location)

    for packet in pcap_object:
        if IP in packet and packet[IP].dst == expected_dst_address:
            if MPLS in packet:
                return expected_bit_value == packet[MPLS].cos
        else:
            mpls_ = MPLS(packet[Raw])
            if IP in packet and packet[IP].dst == expected_dst_address:
                if MPLS in packet:
                    return expected_bit_value == packet[MPLS].cos

    return False

def verify_pcap_dscp_bits(pcap_location, expected_bits, position=0, expected_protocol=None,
                          expected_protocol_message_type=None, expected_dst_port_number=None,
                          expected_src_address=None, expected_dst_address=None, check_all=True,
                          expected_src_port_number=None, port_and_or='and'):
    """Verifies the dscp bits of packets in a capture file

    Args:
        pcap_location (str): Location of pcap file
        expected_bits (str/int): Expeceted bits to find / Integer to be converted to bits
        position (int, optional): Which packet to check. Defaults to 0.
        expected_protocol (str, optional): Expected protocol to verify against. Defaults to None
        expected_protocol_message_type (str, optional): Expected protocol message type. Defaults to None
                                                        Eg.BGPOpen, BGPUpdate, BGPKeepAlive
        expected_dst_port_number (int, optional): Expected destination port number to verify again. Defaults to None
        expected_src_address (str, optional): Expected source IP address. Defaults to None
        expected_dst_address (str, optional): Expected destination IP address. Defaults to None
        check_all (bool, optional): Ignore position and check all packets until one is found that meets criteria. Defaults to False
        expected_src_port_number (int, optional): Expected source port number to verify again. Defaults to None
        port_and_or (str, optional): Whether to and/or the expected port number results. Defaults to 'and'

    Returns:
        bool: True or False
    """
    # Defines whether to check for one or both port numbers
    if port_and_or.lower() == 'and':
        port_and_or_op = operator.and_
    elif port_and_or.lower() == 'or':
        port_and_or_op = operator.or_
    else:
        raise Exception("port_and_or must be either 'and' or 'or'")

    # Converts int to bit string, IE, 56 == '111000'
    if isinstance(expected_bits, int):
        expected_bits = format(expected_bits, '#010b')[4:]

    # Converts CS# into bit string, IE, CS7 == '111000'
    dscp_options_ = {
        'cs' + str(num): format(num, '#010b')[7:]
        for num in range(8)
    }
    if expected_bits.lower() in dscp_options_:
        expected_bits = dscp_options_.get(expected_bits.lower())

    # Import modules from scapy
    try:
        from scapy.all import rdpcap, IP, IPv6, UDP, Raw, TCP, load_contrib
        from scapy.contrib.ospf import OSPF_Hdr, OSPF_Hello
        from scapy.contrib.bgp import BGPKeepAlive, BGPOpen, BGPUpdate, BGP
        from scapy.contrib.rsvp import RSVP
        load_contrib("mpls")

    except ImportError:
        log.info('scapy is not installed, please install it by running: '
                 'pip install scapy')
        return False

    # If expected_protocol is an int, convert it to its respective protocol string
    if isinstance(expected_protocol, int):
        protocols_ = {46: 'rsvp'}
        expected_protocol = protocols_.get(expected_protocol)
        if not expected_protocol:
            raise Exception(
                "Supplied protocol integer is not currently available, please supply string representation instead"
            )

    pcap_object = rdpcap(pcap_location)

    for packet in pcap_object:
        if not check_all:
            packet = pcap_object[position]
        bits_ = None
        if IP in packet:
            # Six bits 111000
            bits_ = bin(packet[0].tos)[2:8]
        elif IPv6 in packet:
            # Six bits 111000
            bits_ = bin(packet[0].tc)[2:8]

        # Handles looking for protocols
        try:
            if str(expected_protocol).lower(
            ) == 'ospf' and OSPF_Hello not in OSPF_Hdr(packet[Raw]):
                continue
        except Exception:
            pass

        if str(expected_protocol).lower() == 'rsvp' and RSVP not in packet:
            continue

        if str(expected_protocol).lower() == 'udp' and UDP not in packet:
            continue

        if str(expected_protocol).lower() == 'tcp' and TCP not in packet:
            continue

        if str(expected_protocol_message_type).lower() == 'bgpkeepalive' and BGPKeepAlive not in packet:
            continue

        if str(expected_protocol_message_type).lower() == 'bgpopen' and BGPOpen not in packet:
            continue

        if str(expected_protocol_message_type).lower() == 'bgpupdate' and BGPUpdate not in packet:
            continue

        # Handles port numbers
        if expected_dst_port_number and expected_src_port_number:
            if not port_and_or_op(expected_dst_port_number == packet.dport,
                                  expected_src_port_number == packet.sport):
                continue
        else:
            if expected_dst_port_number and expected_dst_port_number != packet.dport:
                continue

            if expected_src_port_number and expected_src_port_number != packet.sport:
                continue

        # Handles src IPv4/IPv6 addresses
        if expected_src_address:
            if IP in packet and packet[IP].src != expected_src_address.split(
                    '/')[0]:
                continue
            if IPv6 in packet and packet[
                    IPv6].src != expected_src_address.split('/')[0]:
                continue

        # Handles dst IPv4/IPv6 addresses
        if expected_dst_address:
            if IP in packet and packet[IP].dst != expected_dst_address.split('/')[0]:
                continue
            if IPv6 in packet and packet[IPv6].dst != expected_dst_address.split('/')[0]:
                continue

        if bits_ and bits_.startswith(str(expected_bits)):
            return True

        if not check_all:
            break

    return False


def verify_pcap_packet_type(pcap_location, expected_type, position=0):
    """Verifies expected type of a packet

    Args:
        pcap_location (`str`): Location of pcap file
        expected_type (`str`): Expected type
        position (`int`, optional): Which packet to check. Defaults to 0.

    Returns:
        bool: True or False
    """

    try:
        from scapy.all import rdpcap, IP
    except ImportError:
        log.info('scapy is not installed, please install it by running: '
                 'pip install scapy')
        return False

    pcap_object = rdpcap(pcap_location)
    packet = pcap_object[position]
    target_type_ = packet[IP].version

    if expected_type == target_type_:
        return True

    return False


def verify_pcap_packet_protocol(pcap_location, expected_protocol, position=0):
    """Verifies expected protocol of a packet

    Args:
        pcap_location (`str`): Location of pcap file
        expected_protocol (`str`): Expected protocol name
        position (`int`, optional): Which packet to check. Defaults to 0.

    Returns:
        bool: True or False
    """

    try:
        from scapy.all import rdpcap, IP
    except ImportError:
        log.info('scapy is not installed, please install it by running: '
                 'pip install scapy')
        return False

    pcap_object = rdpcap(pcap_location)
    packet = pcap_object[position]
    protocol_ = packet[IP].proto

    if expected_protocol == protocol_:
        return True

    return False


def verify_pcap_packet_source_port(pcap_location,
                                   expected_source_port,
                                   position=0):
    """Verifies expected source port of a packet

    Args:
        pcap_location (`str`): Location of pcap file
        expected_source_port (`str`): Expected source port
        position (`int`, optional): Which packet to check. Defaults to 0.

    Returns:
        bool: True or False
    """

    try:
        from scapy.all import rdpcap, IP
    except ImportError:
        log.info('scapy is not installed, please install it by running: '
                 'pip install scapy')
        return False

    pcap_object = rdpcap(pcap_location)
    packet = pcap_object[position]
    src_port_ = packet[IP].sport

    if expected_source_port == src_port_:
        return True

    return False


def verify_pcap_packet_destination_port(pcap_location,
                                        expected_destination_port,
                                        position=0):
    """Verifies expected destination port of a packet

    Args:
        pcap_location (`str`): Location of pcap file
        expected_destination_port (`str`): Expected destination port
        position (`int`, optional): Which packet to check. Defaults to 0.

    Returns:
        bool: True or False
    """

    try:
        from scapy.all import rdpcap, IP
    except ImportError:
        log.info('scapy is not installed, please install it by running: '
                 'pip install scapy')
        return False

    pcap_object = rdpcap(pcap_location)
    packet = pcap_object[position]
    dst_port_ = packet[IP].dport

    if expected_destination_port == dst_port_:
        return True

    return False

def verify_pcap_mpls_packet(pcap_location, expected_src_address=None, expected_dst_address=None,
    expected_src_port_number=None, expected_dst_port_number=None, port_and_or='and',
    expected_inner_exp_bits=None, expected_outer_exp_bits=None, expected_tos=None,
    expected_protocol_message_type=None, expected_mpls_label=None,
    check_all=False, ipv6_flag=False):
    """ Verify pcap mpls packets values

    Args:
        pcap_location (obj): PCAP file location
        expected_src_address (str): Source IP address to search for
        expected_dst_address (str): Destination IP address to search for
        expected_src_port_number(int): Expected source port number to verify again. Defaults to None
        expected_dst_port_number (int): Expected destination port number to verify again. Defaults to None
        port_and_or (str, optional): Whether to and/or the expected port number results. Defaults to 'and'
        expected_inner_exp_bits (int): Expected inner Exp bits
        expected_outer_exp_bits (int): Expected outer Exp bits
        expected_tos (int): Expected tos value
        expected_protocol_message_type (str, optional): Expected protocol message type. Defaults to None
                                                        Eg.BGPOpen, BGPUpdate, BGPKeepAlive
        expected_mpls_label (str): Expected mpls label
        check_all (bool): Check all matching packets

    Returns:
        bool: True or False
    """

    # Defines whether to check for one or both port numbers
    if port_and_or.lower() == 'and':
        port_and_or_op = operator.and_
    elif port_and_or.lower() == 'or':
        port_and_or_op = operator.or_
    else:
        raise Exception("port_and_or must be either 'and' or 'or'")

    try:
        from scapy.contrib.mpls import MPLS
        from scapy.all import rdpcap, IP, IPv6, load_contrib
        from scapy.contrib.bgp import BGPKeepAlive, BGPOpen, BGPUpdate
        load_contrib("mpls")
    except ImportError:
        raise ImportError(
            'scapy is not installed, please install it by running: '
            'pip install scapy') from None

    pcap_object = rdpcap(pcap_location)
    supported = [IP, MPLS, IPv6]
    ip_packet = None

    for packet in pcap_object:
        if any(i for i in supported if i in packet):
            if not ipv6_flag:
                ip_packet = packet.getlayer(IP)
            else:
                if IPv6 in packet:
                    ip_packet = packet.getlayer(IPv6)
                else:
                    continue

            if expected_dst_address:
                if not ip_packet:
                    continue
                dst = ip_packet.dst
                if dst != expected_dst_address:
                    continue

            if expected_src_address:
                if not ip_packet:
                    continue
                src = ip_packet.src
                if src != expected_src_address:
                    continue


            # Handles port numbers
            if expected_dst_port_number and expected_src_port_number:
                if getattr(packet, "sport", None) and getattr(packet, "dport", None):
                    if not port_and_or_op(
                            expected_dst_port_number == packet.dport,
                            expected_src_port_number == packet.sport):
                        continue
            else:
                # To check the destination port. Here "continue" helps in checking all the packets with
                # destination port, If port is matched it returns True at the end of loop. If none of the
                # port matches, it goes out of loop and return False at the end of api.
                if expected_dst_port_number:
                    if getattr(packet, "dport", None):
                        if expected_dst_port_number != packet.dport:
                            continue
                    else:
                        continue

                #To check the source port
                if expected_src_port_number:
                    if getattr(packet, "sport", None):
                         if expected_src_port_number != packet.sport:
                            continue
                    else:
                        continue


            # Handles looking for protocol message types
            if str(expected_protocol_message_type).lower() == 'bgpkeepalive' and BGPKeepAlive not in packet:
                continue

            if str(expected_protocol_message_type).lower() == 'bgpopen' and BGPOpen not in packet:
                continue

            if str(expected_protocol_message_type).lower() == 'bgpupdate' and BGPUpdate not in packet:
                continue

            if expected_outer_exp_bits:
                if not packet.haslayer(MPLS):
                    continue
                mpls_layer = packet.getlayer(MPLS)
                mpls_outer = mpls_layer[0]
                mpls_outer_cos = mpls_outer.cos
                if bin(mpls_outer_cos) != bin(expected_outer_exp_bits):
                    if check_all:
                        return False
                    continue

            if expected_mpls_label:
                if not packet.haslayer(MPLS):
                    continue
                mpls_layer = packet.getlayer(MPLS)
                mpls_outer = mpls_layer[0]
                mpls_outer_label = mpls_outer.label
                if bin(mpls_outer_label) != bin(expected_mpls_label):
                    if check_all:
                        return False
                    continue

            if expected_inner_exp_bits:
                if not packet.haslayer(MPLS):
                    continue
                mpls_layer = packet.getlayer(MPLS)
                mpls_inner = mpls_layer[1]
                mpls_inner_cos = mpls_inner.cos
                if bin(mpls_inner_cos) != bin(expected_inner_exp_bits):
                    if check_all:
                        return False
                    continue

            if expected_tos is not None:
                # If it is an IPv6 packet, use .tc to get tos value
                # otherwise use .tos
                if not ip_packet:
                    continue
                ip_tos = ip_packet.tc if IPv6 in ip_packet else ip_packet.tos
                if not bin(ip_tos).startswith(bin(expected_tos)):
                    if check_all:
                        return False
                    continue
            return True

    return False


def verify_no_mpls_header(pcap_location, expected_dst_address=None):
    """ Verify no mpls header

    Args:
        pcap_location (obj): PCAP file location
        expected_dst_address (str): Destination IP address to search for

    Returns:
        bool: True or False

    """
    try:
        from scapy.contrib.mpls import MPLS
        from scapy.all import rdpcap, IP, load_contrib
        load_contrib("mpls")
    except ImportError:
        raise ImportError(
            'scapy is not installed, please install it by running: '
            'pip install scapy') from None

    pcap_object = rdpcap(pcap_location)
    for packet in pcap_object:
        if IP in packet:

            ip_packet = packet.getlayer(IP)

            if expected_dst_address:

                dst = ip_packet.dst
                if dst == expected_dst_address and MPLS not in packet:
                    return True

    return False


def save_dict_to_json_file(data, filename):
    """ merge a list of Python dictionaries into one dictionary
        and save the dictionary to a JSON file
        If same key exists in data(dicts) which will be merged,
        the key will be overridden.

        Args:
            data (`list`): list of dictionaries
            filename (`string`): filename to save
        Raise:
            Exception
        Returns:
            output (`dict`): Python dictionary

        Example:

        >>> dev.api.save_dict_to_file(data=[dict1, dict2], 'merged_dict')
        {
            'a': {        # came from `dict1`
                'b': 1,
            },
            'c': {        # came from `dict2`
                'd': 2,
            }
        }

    """
    if isinstance(data, list):
        output = {}
        for dict_ in data:
            if isinstance(dict_, dict):
                output.update(dict_)
            else:
                raise Exception(
                    '{dict_} is not dictionary.'.format(dict_=dict_))
        with open(filename, 'w+') as f:
            f.write(json.dumps(output))
    else:
        raise Exception('`data` {data} is not list.'.format(data=data))

    return output


def load_dict_from_json_file(filename):
    """ load python dictionary from a JSON file
        Args:
            filename (`string`): JSON file name
        Raise:
            Exception
        Returns:
            output (`dict`): Python dictionary

        Example:

        >>> dev.api.load_dict_from_json_file('merged_dict')
        {
            'a': {
                'b': 1,
            },
            'c': {
                'd': 2,
            }
        }

    """
    with open(filename, 'r') as f:
        output = json.loads(f.read())

    return output


def verify_pcap_packet(pcap_location,
                       expected_src_address=None,
                       expected_dst_address=None,
                       expected_protocol=None,
                       expected_dst_port_number=None,
                       expected_tos=None,
                       expected_src_port_number=None,
                       expected_traffic_class=None,
                       expected_fragment_flag=None,
                       check_all=False):
    """ Verify pcap mpls packets values

    Args:
        pcap_location (obj): PCAP file location
        expected_src_address (str): Source IP address to search for
        expected_dst_address (str): Destination IP address to search for
        expected_protocol (str): Expected protocol in packet
        expected_dst_port_number (int): Expected destination port number
        expected_src_port_number (int): Expected source port number
        expected_tos (int): Expected type of service(tos) value
        expected_traffic_class (str): Expected traffic class
        expected_fragment_flag (bool): Expected Fragment flag
        check_all (bool): Check all matching packets

    Returns:
        bool: True or False
    """

    try:
        from scapy.contrib.mpls import MPLS
        from scapy.all import rdpcap, IP, load_contrib, IPv6, TCP, UDP
        load_contrib("mpls")
    except ImportError:
        raise ImportError(
            'scapy is not installed, please install it by running: '
            'pip install scapy') from None

    pcap_object = rdpcap(pcap_location)

    for packet in pcap_object:
        if IP in packet or IPv6 in packet:
            #To check the packet is IPv4 or Ipv6
            ip_packet = packet.getlayer(
                IP) if IP in packet else packet.getlayer(IPv6)

            #To check the expected destination address
            if expected_dst_address:
                dst = ip_packet.dst
                if dst != expected_dst_address:
                    continue

            # To check the expected source address
            if expected_src_address:
                src = ip_packet.src
                if src != expected_src_address:
                    continue

            #Type of Service
            if expected_tos is not None:
                if getattr(ip_packet, "tos", None):
                    ip_tos = ip_packet.tos
                    if not bin(ip_tos).startswith(bin(expected_tos)):
                        if check_all:
                            return False
                        continue
                else:
                    continue

            #To check the expected protocols eg: tcp, udp
            if expected_protocol and expected_protocol.lower(
            ) == 'tcp' and TCP not in packet:
                continue

            if expected_protocol and expected_protocol.lower(
            ) == 'udp' and UDP not in packet:
                continue

            #To check the destination port. Here "continue" helps in checking all the packets with
            #destination port, If port is matched it returns True at the end of loop. If none of the
            #port matches, it goes out of loop and return False at the end of api.
            if expected_dst_port_number:
                if getattr(packet, "dport", None):
                    if expected_dst_port_number != packet.dport:
                        continue
                else:
                    continue

            #To check the source port
            if expected_src_port_number:
                if getattr(packet, "sport", None):
                    if expected_src_port_number != packet.sport:
                        continue
                else:
                    continue

            #To check the Traffic class for IPv6
            if expected_traffic_class is not None:
                if IPv6 in packet and ip_packet.tc != expected_traffic_class:
                    continue

            #To check the fragmented packet
            if expected_fragment_flag is not None:
                if IP in packet:
                    #For fragment packet
                    # The More Fragments(MF) flag should be non zero.
                    if str(ip_packet.flags
                           ) != "MF" and ip_packet.flags.value == 0:
                        continue

                if IPv6 in packet:
                    #Here 44 denotes the IPv6 Fragment extension header
                    #https://www.iana.org/assignments/ipv6-parameters/ipv6-parameters.xhtml
                    next_header = ip_packet.fields.get('nh', None)
                    if next_header != 44:
                        continue
                log.info(f'The fragmented packet is {ip_packet.fields}')
            return True

    return False


def verify_login_with_credentials(device,
                                  hostname,
                                  username,
                                  password,
                                  start_cmd,
                                  learn_hostname=False,
                                  proxy_connections=None,
                                  invert=False):
    """
        Verify device is logged in with correct credentials and
        can not be logged in with wrong credentials when start command is given.

        Args:
            device('obj'): device to use
            hostname('str') : hostname
            username('str') : username
            password('str'): password
            start_cmd('list'): list of commands to execute
            learn_hostname('bool', optional): learn hostname. Default to False.
            proxy_connections('str', optional): proxy_connections. Default to None.
            invert ('bool', optional): True if device can't be logged in with wrong credentials. Default to False.

        Returns:
            Boolean
        Raises:
            N/A
    """

    op = operator.eq if not invert else operator.ne

    try:
        terminal = Connection(hostname=hostname,
                              learn_hostname=learn_hostname,
                              start=start_cmd,
                              credentials={
                                  'default': {
                                      'username': username,
                                      'password': password
                                  }
                              },
                              os=device.os,
                              timeout=300,
                              prompt_recovery=True,
                              proxy_connections=proxy_connections)
        terminal.connect()
    except Exception as ex:
        log.warning(
            f"Executing {start_cmd} with {username}(username) and {password}(password) "
            f"failed with error {ex}")

    return op(terminal.connected, True)


def get_connection(device,
                   hostname,
                   username,
                   password,
                   start_cmd,
                   learn_hostname=False,
                   proxy_connections=None):
    """
        Get connection object.

        Args:
            device('obj'): device to use
            hostname('str') : hostname
            username('str') : username
            password('str'): password
            start_cmd('list'): list of commands to execute
            learn_hostname('bool', optional): learn hostname. Default to False.
            proxy_connections('str', optional): proxy_connections. Default to None.

        Returns:
            Connection object
        Raises:
            N/A
    """

    try:
        terminal = Connection(hostname=hostname,
                              learn_hostname=learn_hostname,
                              start=start_cmd,
                              credentials={
                                  'default': {
                                      'username': username,
                                      'password': password
                                  }
                              },
                              os=device.os,
                              timeout=300,
                              prompt_recovery=True,
                              proxy_connections=proxy_connections)
    except Exception as ex:
        log.warning(
            f"Get connection object for {start_cmd} with {username}(username) and {password}(password) "
            f"failed with error {ex}")

    return terminal


def get_devices(testbed=None,
                os=None,
                regex=None,
                regex_key='os',
                pick_type='all',
                only_connected=False,
                with_os=False):
    """ Get devices from testbed object
        Args:
            testbed (`obj`): testbed object. Defaults to None
            os (`str`): specify os to choose. Defaults to None
            regex (`str`): regex to chose devices based against regex_key
                           Defaults to None
            regex_key (`str`): specify key in testbed yaml where use regex
                               default to `os`
            pick_type (`str`) : specify how to pick up
                                default to `all`
                                choices:
                                  `all`: pick up all devices
                                         return device names as list
                                  `first_one`: pick up first one device
                                               return device name as string
                                  `random_one`: pick up one device randomly
                                                return device name as string
                                  `random_order`: randomize order of devices
                                                  return device names as list
            only_connected (`bool`) : check if device is connected and return
                                      only connected ones. Default to False
            with_os (`bool`): return dict with device name and os as key/value pair
                              Defaults to False

        Raise:
            Exception
        Returns:
            picked_devices (`list` or `str`, or dict): list of device names
                                              device name as string in case of
                                              `first_one` or `random_one`
                                              if with_os is True, will return dict with os
                                              ex.)
                                              {
                                                  'R1_xe': 'iosxe',
                                                  'R2_xr': 'iosxr',
                                              }

        Example:

        >>> dev.api.get_devices(testbed)
        ['terminal_server',
         'internet-rtr01',
         'internet-host01',
         'edge-firewall01',
         'core-rtr01',
         'core-rtr02',
         'dist-rtr01',
         'dist-rtr02',
         'dist-sw01',
         'dist-sw02',
         'inside-host01',
         'edge-sw01',
         'inside-host02']

        >>> dev.api.get_devices(testbed, os='iosxe')
        ['internet-rtr01', 'dist-rtr01', 'dist-rtr02']

        >>> dev.api.get_devices(testbed, regex='iosxe')
        ['internet-rtr01', 'dist-rtr01', 'dist-rtr02']

        >>> dev.api.get_devices(testbed, regex='ios.*')
        ['internet-rtr01',
         'core-rtr01',
         'core-rtr02',
         'dist-rtr01',
         'dist-rtr02',
         'edge-sw01']

        >>> dev.api.get_devices(testbed, regex='iosxrv', regex_key='series')
        ['core-rtr01', 'core-rtr02']

        >>> dev.api.get_devices(testbed, os='iosxe', regex='.*n0.*', regex_key='command')
        ['internet-rtr01']

        >>> dev.api.get_devices(testbed, pick_type='first_one')
        'terminal_server'

        >>> dev.api.get_devices(testbed, os='nxos', pick_type='random_one')
        'dist-sw02'

        >>> dev.api.get_devices(testbed, os='iosxe', pick_type='random_order')
        ['internet-rtr01', 'dist-rtr01', 'dist-rtr02']

    """
    def _create_dict_with_os(testbed, picked_devices):
        dev_dict = {}
        for dev in picked_devices:
            os = Dq(testbed.raw_config).contains_key_value('devices',
                                                           dev).get_values(
                                                               'os', 0)
            dev_dict.update({dev: os})
        return dev_dict

    if not testbed:
        testbed = runtime.testbed

    picked_devices = None
    if os:
        if regex and regex_key:
            picked_devices = Dq(testbed.raw_config).contains(
                os, level=-1).contains_key_value(
                    regex_key, regex, value_regex=True).get_values('devices')
        else:
            picked_devices = Dq(testbed.raw_config).contains_key_value(
                'os', os).get_values('devices')
    else:
        if regex and regex_key:
            picked_devices = Dq(testbed.raw_config).contains_key_value(
                regex_key, regex, value_regex=True).get_values('devices')
        else:
            picked_devices = Dq(testbed.raw_config).get_values('devices')

    # check if device is connected or not from picked_devices
    if only_connected:
        connected_devices = [
            dev for dev in picked_devices if testbed.devices[dev].connected
        ]
        # overwrite picked_devices by connected_devices
        picked_devices = connected_devices

    if picked_devices:
        if pick_type == 'first_one':
            return picked_devices[0]
        elif pick_type == 'random_one':
            return random.choice(picked_devices)
        elif pick_type == 'random_order':
            random.shuffle(picked_devices)
            if with_os:
                picked_devices = _create_dict_with_os(testbed, picked_devices)
            return picked_devices
        else:
            if with_os:
                picked_devices = _create_dict_with_os(testbed, picked_devices)
            return picked_devices
    else:
        if hasattr(runtime, 'testbed') and runtime.testbed != testbed:
            log.warning('testbed object is not same with runtime.testbed. Please make sure device is connected via runtime.testbed for easypy plugins.')
        if only_connected:
            raise Exception("Couldn't find any connected device from testbed object.")
        else:
            raise Exception("Couldn't find any device from testbed object.")


def get_devices_simple(regex, regex_key='devices'):
    """ Get devices from runtime testbed object
        Args:
            regex (`str`): regex to chose devices based against regex_key
                           Defaults to None
            regex_key (`str`): specify key in testbed yaml where use regex
                               default to `os`

        Returns:
            picked_devices

    """

    testbed = runtime.testbed


    if regex and regex_key:
        picked_devices = Dq(testbed.raw_config).contains_key_value(
            regex_key, regex, value_regex=True).get_values('devices')
    else:
        picked_devices = []

    return picked_devices

def get_interface_from_yaml(local, remote, value, testbed_topology, **kwargs):
    """ Get interface name from the testbed yaml file

        To be used within datafile

        Args:
            local (`str`): local device to get interface from
            remote (`str`): Remote device where the interface is connected to
            value (`str`): Either link name or a number and a link will be randomly chosen
            testbed_topology (`dict`): `testbed.topology` or `testbed`

        Raise:
            Exception
        Returns:
            Interface name

        Example:

            interface: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_from_yaml(uut,helper,0,%{testbed.topology})}"

            interface: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_from_yaml(uut,helper,r1_r4_1,%{testbed.topology})}"

            interface: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_from_yaml(alias,helper,0,%{testbed})}"
    """
    # Put it back as a dictionary

    if not isinstance(testbed_topology, dict):
        topology = ast.literal_eval(','.join(testbed_topology).lstrip())
    else:
        topology = testbed_topology
    data = Dq(topology)

    # Get all the links for local
    local_links = data.contains(local.strip()).get_values('link')

    # If the links are not part of the topology section, try to find it via the
    # devices structure. It is unclear how the data is structured for this
    # scenario.
    #TODO: update documentation/comments
    if not local_links:
        local = data.contains(local.strip()).contains('devices')[0].path[1]
        local_links = data.contains(local.strip()).get_values('link')

    # Get all the segments for local
    local_segments = data.contains(local.strip()).get_values('segment')

    # If user gives a segment name, get the link connected to the segment
    if remote in local_segments:
        interface = data.contains(value).contains(local).get_values(
            'interfaces', 0)
        return interface

    # Get all the links for remote
    remote_links = data.contains(remote.strip()).get_values('link')

    # If the links are not part of the topology section, try to find it via the
    # devices structure. It is unclear how the data is structured for this
    # scenario.
    #TODO: update documentation/comments
    if not remote_links:
        remote = data.contains(remote.strip()).contains('devices')[0].path[1]
        remote_links = data.contains(remote.strip()).get_values('link')

    # Now find the one connected to the remote
    common_links = sorted(set(local_links).intersection(set(remote_links)))
    # if value is an int
    if isinstance(value, int) or value.isnumeric():
        try:
            value = common_links[int(value)]
        except Exception as e:
            raise Exception("Link '{n}' between '{l}' and "
                            "'{r}' does not exists; there is only '{m}' links "
                            "between them".format(n=value,
                                                  l=local,
                                                  r=remote,
                                                  m=len(common_links)))

    # Get interface related to it
    interface = data.contains(value).contains(local.strip()).get_values(
        'interfaces', 0)
    if isinstance(interface, list):
        raise Exception(
            "Could not find an interface for device '{d}'".format(d=local))
    return interface


def get_interface_type_from_yaml(local, remote, value, testbed_topology, **kwargs):
    """ Get interface type from the testbed yaml file

        To be used within datafile

        Args:
            local (`str`): local device to get interface from
            remote (`str`): Remote device where the interface is connected to
            value (`str`): Either link name or a number and a link will be randomly chosen
            testbed_topology (`dict`): `testbed.topology` or `testbed`

        Raise:
            N/A
        Returns:
            Interface type or `None` if not found

        Example:

            interface_type: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_type_from_yaml(uut,helper,0,%{testbed.topology})}"

            interface_type: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_type_from_yaml(uut,helper,r1_r4_1,%{testbed.topology})}"

            interface_type: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_type_from_yaml(alias,helper,0,%{testbed})}"
    """
    if not isinstance(testbed_topology, dict):
        topology = ast.literal_eval(','.join(testbed_topology).lstrip())
    else:
        topology = testbed_topology
    data = Dq(topology)

    # Get type related to the interface
    interface = get_interface_from_yaml(local, remote, value, testbed_topology)
    type = data.contains(interface).contains(local.strip()).get_values('type', 0)
    if isinstance(type, list):
        log.error("Could not find a type for device '{d}' interface '{i}'"
                  .format(d=local, i=interface))
        # Empty list is given if the type is not found. Return `None` instead.
        return None
    return type


def get_interface_attr_from_yaml(local,
                                 remote,
                                 value,
                                 testbed_topology,
                                 attr,
                                 ipv4_with_netmask=False,
                                 **kwargs):
    """ Get interface attribute from the testbed yaml file
        To be used within datafile
        Args:
            local ('str'): local device to get interface from
            remote ('str'): Remote device where the interface is connected to
            value ('str'): Either link name or a number and a link will be randomly chosen
            testbed_topology (`dict`): 'testbed.topology' or 'testbed'
            attr ('str'): interface attribute to get
            ipv4_with_netmask ('bool'): Return ipv4 with netmask or not, default is False

            accepts keyword arguments
        Raise:
            N/A
        Returns:
            Interface attr value or None if not found
        Example:
            interface_type: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_attr_from_yaml(uut,helper,0,%{testbed.topology},ipv4)}"
            interface_type: "%CALLABLE{genie.libs.sdk.apis.utils.get_interface_attr_from_yaml(uut,helper,r1_r4_1,%{testbed.topology},ipv4,True)}"
    """
    if not isinstance(testbed_topology, dict):
        topology = ast.literal_eval(','.join(testbed_topology).lstrip())
    else:
        topology = testbed_topology
    data = Dq(topology)

    interface = get_interface_from_yaml(local, remote, value, testbed_topology, **kwargs)
    res_attr = data.contains(interface).contains(local.strip()).get_values(attr, 0)
    if isinstance(res_attr, list):
        log.error("Could not find attr '{a}' for device '{d}' interface '{i}'"
                  .format(a=attr, d=local, i=interface))
        return None
    if attr == 'ipv4' and ipv4_with_netmask:
        ipv4_addr = IPv4Interface(res_attr)
        res_attr = f"{ipv4_addr.ip} {ipv4_addr.netmask}"

    return res_attr


def get_device_connections_info(device):
    """ Get connection information of a device from testbed file.
            Args:
                device (`obj`): device object
            Returns:
                device.connections (`dict`)
    """

    return device.connections


def get_running_config_all(device):
    """ Return raw running configuration

        Args:
            device ('obj')  : Device object to extract configuration
        Returns:
            Raw output
    """
    if device.os == 'junos':
        return device.execute("show configuration")

    try:
        return device.execute("show running-config all")
    except Exception:
        pass
    log.info("Device doesn't have 'show running-config all'...")
    return device.execute("show running-config")


def verify_pcap_as_path(
    pcap_location,
    layer,
    expected_as_path,
):
    """ Verify pcap AS path values
    Args:
        pcap_location (obj): PCAP file location
        layer (str): Given target route address
        expected_as_path (str): Expected AS path value

    Returns:
        bool: True of False
    """

    try:
        from scapy.all import rdpcap, IP, IPv6
        from scapy.contrib.bgp import BGPPathAttr, BGP
    except ImportError:
        log.info('scapy is not installed, please install it by running: '
                 'pip install scapy')
        return False

    pcap_packets = rdpcap(pcap_location)

    for i in range(len(pcap_packets)):
        packet = pcap_packets[i]

        # Determine IPv4 or IPv6
        if ':' in layer:
            try:
                packet_26 = IPv6(packet.load[26:])
                log.info(
                    f"IPv6(packet.load[26:]) is \n {packet_26.show()}\n\n")
                try:
                    packet_36 = IPv6(packet.load[36:])
                    log.info(
                        f"IPv6(packet.load[36:]) is \n {packet_36.show()}\n\n")
                except Exception:
                    continue
            except IndexError:
                log.info('Failed to load packets in IndexError')
                continue
        else:
            packet_26 = IP(packet.load[26:])
            packet_36 = IP(packet.load[36:])

            log.info(f"IP(packet.load[26:]) is \n {packet_26.show()}\n\n")
            log.info(f"IP(packet.load[36:]) is \n {packet_36.show()}\n\n")

        if BGPPathAttr in packet_26 or BGPPathAttr in packet_36:

            # ###[ UPDATE ]###
            #    withdrawn_routes_len= 0
            #    \withdrawn_routes\
            #    ...
            #    \nlri      \
            #     |###[ IPv4 NLRI ]###
            #     |  prefix    = 123.123.123.0/32 <------------
            try:
                # IPv6:
                # (Pdb) IPv6(pcap_packets[54].load[36:]).path_attr[-1].attribute.nlri[0].prefix
                # '2001:123::/64'
                if ':' in layer:

                    path_attr_lists_26 = packet_26.path_attr
                    for path_attr_item in path_attr_lists_26:
                        try:
                            if path_attr_item.attribute.nlri[
                                    0].prefix == layer:
                                if (expected_as_path).to_bytes(
                                        4, byteorder='big'
                                ) in pcap_packets[i].load:
                                    return True
                        except AttributeError:
                            continue

                    path_attr_lists_36 = packet_36.path_attr
                    for path_attr_item in path_attr_lists_36:
                        try:
                            if path_attr_item.attribute.nlri[
                                    0].prefix == layer:
                                if (expected_as_path).to_bytes(
                                        4, byteorder='big'
                                ) in pcap_packets[i].load:
                                    return True
                        except AttributeError:
                            continue
                # IPv4
                else:
                    if packet_26.nlri[0].prefix or packet_36.nlri[0].prefix:
                        if packet_26.nlri[0].prefix == layer or packet_36.nlri[
                                0].prefix == layer:
                            if (expected_as_path).to_bytes(
                                    4,
                                    byteorder='big') in pcap_packets[i].load:
                                return True

            except AttributeError:
                continue

    return False


def verify_pcap_capability(
    pcap_location,
    source,
    destination,
    expected_capability,
):
    """ Verify pcap AS path values
    Args:
        pcap_location (obj): PCAP file location
        source (str): Source address
        destination (str): Destination address
        expected_capability (str or int): Expected capability in string or integer

    Returns:
        bool: True of False
    """
    # verify code or name
    # reference: https://www.iana.org/assignments/capability-codes/capability-codes.xhtml
    capabilities_dict = {
        '0':
        'Reserved',
        '1':
        'Multiprotocol Extensions for BGP-4',
        '10-63':
        'Unassigned',
        '128':
        'Prestandard Route Refresh (deprecated)',
        '129':
        'Prestandard Outbound Route Filtering (deprecated), prestandard '
        'Routing Policy Distribution (deprecated)',
        '130':
        'Prestandard Outbound Route Filtering (deprecated)',
        '131':
        'Prestandard Multisession (deprecated)',
        '132-183':
        'Unassigned',
        '184':
        'Prestandard FQDN (deprecated)',
        '185':
        'Prestandard OPERATIONAL message (deprecated)',
        '186-238':
        'Unassigned',
        '2':
        'Route Refresh Capability for BGP-4',
        '239-254':
        'Reserved for Experimental Use',
        '255':
        'Reserved',
        '3':
        'Outbound Route Filtering Capability',
        '4':
        'Multiple routes to a destination capability (deprecated)',
        '5':
        'Extended Next Hop Encoding',
        '6':
        'BGP Extended Message',
        '64':
        'Graceful Restart Capability',
        '65':
        'Support for 4-octet AS number capability',
        '66':
        'Deprecated (2003-03-06)',
        '67':
        'Support for Dynamic Capability (capability specific)',
        '68':
        'Multisession BGP Capability',
        '69':
        'ADD-PATH Capability',
        '7':
        'BGPsec Capability',
        '70':
        'Enhanced Route Refresh Capability',
        '71':
        'Long-Lived Graceful Restart (LLGR) Capability',
        '72':
        'Routing Policy Distribution',
        '73':
        'FQDN Capability',
        '74-127':
        'Unassigned',
        '8':
        'Multiple Labels Capability',
        '9':
        'BGP Role (TEMPORARY - registered 2018-03-29, extension registered '
        '2020-03-20, expires 2021-03-29)'
    }

    try:
        from scapy.all import rdpcap, IP, IPv6
        from scapy.contrib.bgp import BGPPathAttr, BGP
    except ImportError:
        log.info('scapy is not installed, please install it by running: '
                 'pip install scapy')
        return False

    # read pcap file
    pcap_packets = rdpcap(pcap_location)

    for packet in pcap_packets:

        #    ###[ OPEN ]###
        #    version   = 4
        #    my_as     = 1
        #    hold_time = 90
        #    bgp_id    = 1.1.1.1
        #    opt_param_len= 30
        #    \opt_params\
        #     |###[ Optional parameter ]###
        #         |  param_type= Capabilities
        #         |  param_length= 6
        #         |  \param_value\
        #         |   |###[ Support for 4-octet AS number capability ]###
        #         |   |  code      = Support for 4-octet AS number capability
        #         |   |  length    = 4
        #         |   |  asn       = 1

        if ':' in source:
            try:
                packet_26 = IPv6(packet.load[26:])
                log.info(
                    f"IPv6(packet.load[26:]) is \n {packet_26.show()}\n\n")
                try:
                    packet_36 = IPv6(packet.load[36:])
                    log.info(
                        f"IPv6(packet.load[36:]) is \n {packet_36.show()}\n\n")
                except Exception:
                    continue
            except IndexError:
                continue
        else:
            packet_26 = IP(packet.load[26:])
            packet_36 = IP(packet.load[36:])

            log.info(f"IP(packet.load[26:]) is \n {packet_26.show()}\n\n")
            log.info(f"IP(packet.load[36:]) is \n {packet_36.show()}\n\n")

        try:
            # IPv6
            # (Pdb) IPv6(pcap_packets[449].load[36:]).show()
            if ':' in source:
                opt_params_lst = packet_26[IPv6].opt_params or packet_36[
                    IPv6].opt_params

            # IPv4:
            else:
                opt_params_lst = packet_26[IP].opt_params or packet_36[
                    IP].opt_params

            for opt_param in opt_params_lst:

                # Given capability code, find its context
                if type(expected_capability) == int:
                    expected_capability = capabilities_dict[str(
                        expected_capability)]

                # packet_26[IP].opt_params[0].param_value.name
                # -> 'Multiprotocol Extensions for BGP-4'
                if opt_param.param_value.name == expected_capability:
                    return True

        except AttributeError:
            continue

    return False


def get_connected_alias(device):
    """ Get connected alias from device object

        Args:
            device ('obj')  : Device object
        Returns:
            aliases (`dict`) : dict with alias key with value
                               which contains all related info
                               for the connection
    """
    aliases = {}
    connections = device.connectionmgr.connections

    for alias in connections.keys():
        aliases.setdefault(alias, connections[alias].__dict__)
    return aliases


def verify_keywords_in_output(device,
                              keywords,
                              output,
                              max_time=60,
                              check_interval=10,
                              invert=False):
    """
    Verify if keywords are in output

    Args:
        device(`obj`): device to use
        max_time (`int`): Maximum time to keep checking. Default to 60 secs
        check_interval (`int`): How often to check. Default to 10 secs
        keywords (`list`, `str`): list of keywords to find
        output (`str`): output of show command.
        invert (`bool`): invert result. (check all keywords not in log)
                         Default to False

    Returns:
        Boolean : if True, find the keywords in log
    Raises:
        N/A
    """

    if not isinstance(keywords, list):
        keywords = [str(keywords)]

    timeout = Timeout(max_time, check_interval)
    while timeout.iterate():

        # dictionary of information what found with keyword
        # {
        #     <keyword>: <the line where the keyword found>
        #}
        found = {}
        for line in output.splitlines():
            line = line.strip()
            for kw in keywords:
                if kw in line or re.match(kw, line):
                    found[kw] = line

        if not invert and len(found) == len(keywords) or invert and not found:
            return True
        elif not invert:
            timeout.sleep()
        else:
            # in case of revert=True, no need to retry
            return False

    return False


def get_structure_output(device,
                         command=None,
                         exclude=['!'],
                         negative_keyword='no',
                         output=None):
    """
    Get structure output from any test data. Data will be divided by space
    and generate structure data.

    Args:
        device (`obj`): device to use
        command (`str`): show command. Default to None
        exclude (`list`): patter to excute in text output
                          Default to ['!']
        negative_keyword (`str`): keyword to set value as False
                                  Default to 'no'
        output (`str`): text output

    Returns:
        Dict : structure data (python dictionary)
    Raises:
        N/A
    """

    if not output and not command:
        log.warn('output or/and command were not provided.')
        return {}

    base = []
    ld = ListDict()
    priv_line = ''
    priv_orig_line = ''
    priv_line_list = []

    if not output and command:
        output = device.execute(command)

    def _check_output(line, priv_orig_line, priv_line, config_flag, base):
        line_space = re.search(r'^\s+', line)
        if line_space:
            start, end = line_space.span()
            line_space = end
        else:
            line_space = 0
        priv_orig_line_space = re.search(r'^\s+', priv_orig_line)
        if priv_orig_line_space:
            start, end = priv_orig_line_space.span()
            priv_orig_line_space = end
        else:
            priv_orig_line_space = 0
        # check if same level(indentation)
        if line_space == priv_orig_line_space:
            # check if no indentation
            # (=global configuration)
            if line.split(' ').count('') == 0:
                base = []
            priv_line_list = priv_orig_line.strip().split(' ')
            # check if negative_keyword(default `no`) in output line
            # (mainly for iosxe/nxos)
            if priv_line.strip().split(' ')[0] == negative_keyword:
                priv_line_list = priv_line.strip().split(' ')
                priv_line_list.pop(0)
                priv_line = ' '.join(priv_line_list)
                config_flag = False
            # add base to priv_line_list. and then have complete priv_line
            # without config_flag
            if priv_orig_line_space != 0:
                priv_line = ' '.join(base) + ' ' + ' '.join(priv_line_list)
            priv_line_list = priv_line.split(' ')
            # if not only spaces, add priv_line_list to ld(ListDict)
            if priv_line.replace(' ', ''):
                ld.append(((tuple(priv_line_list)), config_flag))
                log.debug('append_ld_path: {}'.format(priv_line_list))
        else:
            # check if line is more deeper indentation comparing to priv_line
            # ex.)
            # interface GigabitEthernet1 # priv_line
            #   ip address 10.1.1.1      # line
            if line.split(' ').count('') > priv_line.split(' ').count(
                    '') and line.split(' ').count('') != len(base):
                base.append(priv_line.strip())
                priv_line = line
                priv_orig_line = orig_line
            # check if line is less deeper indentation comparing to priv_line
            # ex.)
            # interface GigabitEthernet1
            #   ip address 10.1.1.1      # priv_line
            # end                        # line
            if (line.split(' ').count('') < priv_line.split(' ').count('')
                    and priv_line != ''):
                diff_count = priv_line.split(' ').count('') - line.split(
                    ' ').count('')
                # check if line of indentation is not same with base
                if line.split(' ').count('') != len(base):
                    priv_line_list = priv_orig_line.strip().split(' ')
                    if priv_line.strip().split(' ')[0] == negative_keyword:
                        priv_line_list = re.sub(r'\s+', ' ',
                                                priv_line.strip()).split(' ')
                        priv_line_list.pop(0)
                        config_flag = False
                    # to add LD, add base
                    priv_line = ' '.join(base) + ' ' + ' '.join(priv_line_list)
                    priv_line_list = re.sub(r'\s+', ' ', priv_line).split(' ')
                    if priv_line.replace(' ', ''):
                        ld.append(((tuple(priv_line_list)), config_flag))
                        log.debug('append_ld_path: {}'.format(priv_line_list))
                    log.debug('diff_count: {}'.format(diff_count))
                    for _ in range(diff_count):
                        try:
                            base.pop()
                        except IndexError:
                            break
            line_list = line.split(' ')
            # check if negative_keyword(default `no`) in line
            if negative_keyword in line_list:
                line_list.remove(negative_keyword)
                config_flag = False
                line = ' '.join(line_list)
            if line not in base:
                line = ' '.join(base) + line
        line_list = line.split(' ')
        priv_line = line
        priv_orig_line = orig_line
        return priv_orig_line, priv_line, config_flag, base

    output = output.splitlines()

    while output:
        line = output.pop(0)
        line = line.rstrip()
        line = re.sub(r'\s+', ' ', line)
        # debug messages
        log.debug('-' * 50)
        log.debug('line: {}'.format(line))
        log.debug('base: {}'.format(base))
        log.debug('priv_line: {}'.format(priv_line))
        log.debug('priv_line_list: {}'.format(priv_line_list))
        orig_line = line
        # ignore empty line
        if not line or line.strip() in exclude:
            continue
        config_flag = True
        # check if global config
        priv_orig_line, priv_line, config_flag, base = _check_output(
            line, priv_orig_line, priv_line, config_flag, base)

    # handle last one
    config_flag = True
    # check if global config
    _check_output(line, priv_orig_line, priv_line, config_flag, base)

    # remove items which should be ignored because ignored ones prevent to build
    # dictionary

    # need sorting to check from longer ones to shorter ones
    ld.sort(reverse=True)
    # final config parse result
    ld_final = ListDict()
    # ignored items
    ld_final_ignored = ListDict()
    ld_final_paths = []
    match_flag = False
    for item in ld:
        if not ld_final_paths:
            ld_final_paths.append(item.path)
            ld_final.append(((tuple(item.path)), item.value))
            continue
        match_flag = False
        for each_final_path in ld_final_paths:
            # check shorter DictItem exists in longer DictItem
            # and move matched item to ld_final_ignored list
            if set(item.path) == (set(item.path) & set(each_final_path)):
                match_flag = True
                ld_final_ignored.append(((tuple(item.path)), item.value))
        # if item is unique and longer than other items, added to ld_final list
        if not match_flag:
            ld_final_paths.append(item.path)
            ld_final.append(((tuple(item.path)), item.value))

    log.debug(json.dumps(ld_final.reconstruct(), indent=2, sort_keys=True))
    if ld_final_ignored:
        log.debug('below DictItem are ignored:')
        for item in set(ld_final_ignored):
            log.debug(item)

    return ld_final.reconstruct()


def arithmetic_operations(operation=None, operands=None):
    """
    Perform arithmetic operations on operands.

    Args:
        operation (`str`): string indicating the calculation method.
                           'addition' is '+'
                           'subtraction' is '-'
                           'multiplication' is '*'
                           'division' is '/'
        operands (`list`): operands to be calculated.
                           example: [1, 2]

    Returns:
        Numerical : Calculation result
        None      : When an abnormality occurs during calculation
    Raises:
        N/A
    """
    # debug
    log.debug("operation: {}".format(operation))
    log.debug("operands: {}".format(operands))

    # Initialize
    result = None

    try:
        # check operands list
        if operands is None:
            log.error("'operands' is not set.")
            log.error("Please check 'operands' argument.")
            result = None
            return result

        if len(operands) != 2:
            log.error("Invalid argument: {}".format(operands))
            log.error("Please check 'operands' argument.")
            result = None
            return result

        # calculation
        if operation == '+':
            # addition
            result = operands[0] + operands[1]
        elif operation == '-':
            # subtraction
            result = operands[0] - operands[1]
        elif operation == '*':
            # multiplication
            result = operands[0] * operands[1]
        elif operation == '/':
            # division
            result = operands[0] / operands[1]
        else:
            log.error("Invalid argument: {}".format(operation))
            log.error("Please check 'operation' argument.")
            result = None

    except (ValueError, ZeroDivisionError, TypeError, IndexError) as e:
        # Calculation error
        log.error("Calculation error has occurred : {}".format(e))
        log.error("Please check 'operation' and 'operands' arguments.")
        result = None
    except Exception as e:
        # Unexpected error
        log.error("Unexpected error has occurred : {}".format(e))
        result = None
    finally:
        log.debug("Calculation result: {}".format(result))
        return result


def get_single_interface(device, link_name=None, opposite=False, phy=False):
    """"
    Returns the single interface and fails if multiple interfaces
    are found.

    Args:
        device (`obj`): device to use
        link_name ('str'): link name
        opposite ('bool'): find opposite device interface
        phy ('bool'): find only physical interface

    Raise:
        N/A

    Return:
        Interface Object
    """

    interface = device.api.get_interfaces(link_name=link_name,
                                          opposite=opposite,
                                          phy=phy)

    if interface == None:
        log.warning(
            "found no interface found on device {} with link {}".format(
                device.name, link_name))
        return None

    if len(interface) != 1:
        log.warning("{} interfaces on {} with link {} but expected 1".format(
            len(interface), device.name, link_name))
        return None

    interface = interface[0]

    try:
        interface_name = interface.name
    except AttributeError:
        log.error('Interface object does not have attribute "name"')
        return None

    log.info("found the interface {}".format(interface_name))

    return interface_name


def get_local_ip(device, alias=None):
    ''' Get the local IP address that is used to connect to devices.

    Looks up the IP address via the spawn process ID.

    Args:
        device (Device): device object
        alias (str): alias name of the connection

    Returns:
        IP address (str)
    '''
    if alias:
        conn = getattr(device, alias)
    else:
        conn = device
    p = psutil.Process(conn.spawn.pid)
    conns = p.connections()
    if conns:
        conn = conns[0]
        local_ip = conn.laddr[0]
        log.info('Local IP: {}'.format(local_ip))
        return local_ip
    else:
        log.warning('Unable to determine local IP address')


def get_remote_ip(device, alias=None):
    ''' Get the remote IP address that is used to connect to devices.

    Looks up the IP address via the spawn process ID.

    Args:
        device (Device): device object
        alias (str): alias name of the connection

    Returns:
        IP address (str)
    '''
    if alias:
        conn = getattr(device, alias)
    else:
        conn = device
    p = psutil.Process(conn.spawn.pid)
    conns = p.connections()
    if conns:
        conn = conns[0]
        remote_ip = conn.raddr[0]
        log.info('Remote IP: {}'.format(remote_ip))
        return remote_ip
    else:
        log.warning('Unable to determine remote IP address')


def get_bool(value=None):
    ''' Get boolean result against given value

        Use-case:
        %CALLABLE Markup doesn't support built-in function bool().
        This API can be used when you want to get boolean result via %CALLABLE
        or can directly calling this API with value in Blitz YAML or etc

    Args:
        device (Device): device object
        value (`any`): any such as string, integer, list, dict etc.

    Returns:
        Bool: True or False
    '''
    return bool(value)


def get_testcase_name(runtime=runtime, escape_regex_chars=False):
    ''' Get testcase name from runtime

    Args:
        runtime (`obj`, optional): easypy runtime object
        escape_regex_chars (`bool`): escapre regex special chars. Default to False

    Returns:
        str: testcase name
    '''
    try:
        testcase_name = runtime.reporter.client.get_section(
        )['idlist'][1].split('.')[0]
    except Exception:
        testcase_name = ''
        log.error("Couldn't get testcase name from easypy runtime object.")

    if escape_regex_chars:
        return re.escape(testcase_name)

    return testcase_name

def get_list_length(target_list):
    """"
    Returns length of target_list.

    Args:
        target_list (`list`): target list

    Raise:
        N/A

    Return:
        length of target list(int)
    """

    if type(target_list) != list:
        log.error("{} is not list".format(target_list))
        return None

    try:
        list_length = len(target_list)
    except AttributeError:
        log.error("cannot get length of {}".format(target_list))
        return None

    log.info("lentgh of {} is {}".format(target_list, list_length))

    return list_length


def web_interaction(subject, message, section_name, **kwargs):
    """
    Returns result of user choice after changes in physical world.

    Use-case:

    There are rare cases when a result must be manually determined by a human.
    Such as a test that relies upon changes that happen in the physical world.
    For these cases this utility that allows a user to decide the result.

    This api web_interaction can pause test execution and notify a user via email
    that input is required. This email has a link to a webpage hosted by WebInteraction
    that has a form for the user to submit to give a result.

    Args:
        subject (str) : A brief description of the interaction.
        message (str) : This is the message that describes to the
                        user what the test is and how they determine
                        the result.
        section_name (ref) : Reference to section or step that called interaction.
                        This provides the name of the test to the user,
                        as well as the APIs to return a test result.

        [optional args]
        from_address(str): The email address that the notification will be sent from.
                           Defaults to the user login.
        to_address(str): The email address that the notification will be sent to.
                         Defaults to the user login.

    Returns:
        result (str)
        Eg. aborted, blocked, errored, failed, passed, passx, skipped

    Note:
        You can apply additional arguments to webinteraction api.
        List of arguments for the api can be found at the link below:
        https://pubhub.devnetcloud.com/media/pyats/docs/aetest/results.html?highlight=webinteraction#interaction-results
        In this api, section_name is equal to section in the above docs.

    Blitz example:

        - api:
              function: web_interaction
              common_api: True
              alias: To wait, till manual work is done.
              arguments:
                subject: "Testing web interaction api"
                message: "Message for the user about how to assess this test"
                section_name: "%VARIABLES{section}"  #section ref can be passed like this.
                from_address: "example@cisco.com"
              result_status: "passx"
              include:
                  - "passx"
    """

    #To get the WebInteraction object
    web_int = WebInteraction(subject=subject,
                             message=message,
                             section=section_name,
                             **kwargs)

    # Set up any prerequisites for the interaction loop
    web_int._setup_interact()

    if not web_int.email_disabled:
        # Send an email notification
        web_int._send_email()

    # Instantiate empty results from interaction
    results = None

    # Calculate timeout target
    timeout_target = time.time() + web_int.timeout

    while not results:
        # Attempt to get results from interaction
        results = web_int._check_interact()

        # Check if timeout has passed. If timeout is 'inf', this will always
        # return false
        if time.time() > timeout_target:
            break

    #When Timelimit is exceeded the result is set to blocked.
    if web_int.timeout and results is None:
        results = {'choice': 'blocked'}
        log.warning('The time limit {} exceeded for the '
                    'web_interation api '.format(web_int.timeout))

    # Teardown any allocated resources
    web_int._teardown_interact()

    return results.get('choice', None)


def verify_pcap_ldp_packet(pcap_location,
                           expected_ldp_hello=None,
                           expected_ldp_keepalive=None):
    """Verifies expected type of a packet
    Args:
        pcap_location (str): Location of pcap file
        expected_ldp_hello (bool): Expected LDPHello
        expected_ldp_keepalive (bool): Expected LDPKeepAlive
    Returns:
        bool: True or False
    """

    try:
        from scapy.all import rdpcap, IP
        from scapy.contrib.ldp import LDP, LDPKeepAlive, LDPHello
    except ImportError:
        log.warning('scapy is not installed, please install it by running: '
                    'pip install scapy')
        return False

    # To check the params are given
    if not expected_ldp_hello and not expected_ldp_keepalive:
        log.warning(
            'expected_ldp_hello or expected_ldp_keepalive must be True')
        return False

    #Load pcap file
    pcap_object = rdpcap(pcap_location)

    for packet in pcap_object:

        #Check LDP layer in packet
        if LDP in packet:
            ldp_packet = packet.getlayer(LDP)
            ip_packet = packet.getlayer(IP)

            #To check the expected LDPHello packet
            if expected_ldp_hello:
                if LDPHello not in ldp_packet:
                    continue

            #To check the expected LDPKeepAlive packet
            if expected_ldp_keepalive:
                if LDPKeepAlive not in ldp_packet:
                    continue

            log.info(f'The matched LDP packet is {ldp_packet.fields}')
            log.info(f'The IP layer of matched packet is {ip_packet.fields}')
            return True

    log.warning(
        "No matching packets found in the Pcap file {}".format(pcap_location))
    return False

def device_recovery_boot(device, console_activity_pattern=None, console_breakboot_char=None,
                        console_breakboot_telnet_break=None, grub_activity_pattern=None,
                        grub_breakboot_char=None, break_count=None, timeout=None, golden_image=None, tftp_boot=None,
                        recovery_password=None):
    '''Boot device using golden image or using tftp server
        Args:
            device: device object
            break_count: <Send break count, 'int'>
            console_activity_pattern: <Break pattern on the device for normal boot mode, 'str'>
            console_breakboot_char: <Character to send when console_activity_pattern is matched, 'str'>
            console_breakboot_telnet_break: Use telnet `send break` to interrupt device boot
            grub_activity_pattern: <Break pattern on the device for grub boot mode, 'str'>
            grub_breakboot_char: <Character to send when grub_activity_pattern is matched, 'str'>
            timeout: <Timeout in seconds to recover the device, 'int'>
            recovery_password: <Device password after coming up, 'str'>
            golden_image: <Golden image to boot the device with, 'list' or 'dict' in the format below>
                kickstart: <Golden kickstart image, 'str'>
                system: <Golden system image, 'str'>
            tftp_boot:
                image: <Image to boot with `list`> (Mandatory)
                ip_address: <Management ip address to configure to reach to the TFTP server `list`> (Mandatory)
                subnet_mask: <Management subnet mask `str`> (Mandatory)
                gateway: <Management gateway `str`> (Mandatory)
                tftp_server: <tftp server is reachable with management interface> (Mandatory)
                ether_port: <To configure the ether_port> (Optional) (Default to 0)
        Return:
            None
        Raise:
            Exception
            '''
    if threading.current_thread() != threading.main_thread():
        raise Exception('This API is not supported with threading. '
                        'This implementation uses genie.libs.clean '
                        'which uses the signal library. '
                        'Signals are not supported with threading.')

    log.info(f'Get the recovery details from clean for device {device.name}')
    try:
        recovery_info = device.clean.get('device_recovery')
    except AttributeError:
        log.info(f'There is no recovery info for device {device.name}')
        recovery_info = {}

    console_activity_pattern = console_activity_pattern or recovery_info.get('console_activity_pattern')
    console_breakboot_char = console_breakboot_char or recovery_info.get('console_breakboot_char') or '\x03'
    console_breakboot_telnet_break =  console_breakboot_telnet_break or recovery_info.get('console_breakboot_telnet_break') or False
    grub_breakboot_char = grub_breakboot_char or recovery_info.get('grub_breakboot_char') or 'c'
    break_count = break_count or recovery_info.get('break_count') or 15
    timeout = timeout or recovery_info.get('timeout') or 750
    ether_port = 0
    golden_image = golden_image or recovery_info.get('golden_image', [])
    tftp_boot = tftp_boot or recovery_info.get('tftp_boot', {})


    log.info('Destroy device connection.')
    try:
        device.destroy()
    except Exception:
        log.warning("Failed to destroy the device connection but "
                    "attempting to continue", exc_info=True)

    if golden_image:
        log.info(banner("Booting device '{}' with the Golden images".\
                        format(device.name)))
        log.info("Golden image information found:\n{}".format(golden_image or recovery_info.get('golden_image')))

    elif tftp_boot:
        # set ether_port to default value 0
        tftp_boot.setdefault('ether_port', ether_port)
        log.info(banner("Booting device '{}' with the Tftp images".\
                        format(device.name)))
        log.info("Tftp boot information found:\n{}".format(tftp_boot))

    else:
        raise Exception('Global recovery only support golden image and tftp '
                         'boot recovery and neither was provided')

    device.instantiate(connection_timeout=timeout)

    try:
        from genie.libs import clean
        abstract = Lookup.from_device(device, packages={'clean': clean})

        # SD-WAN recovery creates its own Spawn and therefore requires the
        # instantiated connection start command. A connection index is also
        # required when selecting TFTP recovery parameters.
        # IOS XE HA recovery uses subconnections; the parent start can be empty.
        start = device.start
        if isinstance(start, (list, tuple)):
            start = start[0] if start else None

        abstract.clean.recovery.recovery.recovery_worker(
            start=start,
            item=0,
            device=device,
            console_activity_pattern=console_activity_pattern,
            console_breakboot_char=console_breakboot_char,
            console_breakboot_telnet_break=console_breakboot_telnet_break,
            grub_activity_pattern=(
                grub_activity_pattern
                or recovery_info.get('grub_activity_pattern')
            ),
            grub_breakboot_char=grub_breakboot_char,
            break_count=break_count,
            timeout=timeout,
            golden_image=golden_image,
            tftp_boot=tftp_boot,
            recovery_password=(
                recovery_password
                or recovery_info.get('recovery_password')
            ),
        )
    except Exception as e:
        log.error(str(e))
        raise Exception(f"Failed to boot the device {device.name}") from e
    else:
        log.info(f"Successfully boot the device {device.name}")


def sanitize(s):
    """

    Wipes out all the whitespace

    """

    ansi_escape = re.compile(r'\x1B\[[0-?]*[ -/]*[@-~]')
    s = ansi_escape.sub('', s)

    return s.translate(dict.fromkeys(range(32))).strip().replace(' ', '')

def check_and_wait(expect, max_time, poll_time, call_on_fail_func=None, **call_on_fail_func_args):
    '''A decorator to check the return value of a function
       and wait until it matches the expected value or timeout.
       Args:
            expect(`bool`): True or False
            max_time(`int`): Maximum time to keep checking. seconds
            poll_time(`int`): How often to check. seconds
    '''
    def decorator(func):
        @wraps(func)
        def inner_func(*args, **kargs):
            start_time = time.time()
            result = False
            while int(time.time() - start_time) < max_time:
                result = func(*args, **kargs)
                if isinstance(result, bool) and result == expect:
                    return result
                else:
                    time.sleep(poll_time)
            if call_on_fail_func is not None:
                call_on_fail_func(**call_on_fail_func_args)
            return result
        return inner_func
    return decorator


def get_management_interface_settings_from_testbed(device, interface=None, **kwargs):
    """Get management interface settings from the testbed and overrides.

    Args:
        device: Device with optional testbed management settings.
        interface (str, optional): Layer 3 interface override.
        **kwargs: Additional settings accepted by platform-specific APIs.

    Returns:
        dict: The Layer 3 interface under the interface key. Platform APIs
            may supply additional settings.
    """
    return {'interface': interface or getattr(device, 'management', {}).get('interface')}


def configure_management_console(device, connection_timeout=30, check_interval=5, max_time=30):
    ''' Configure and verify serial console speed on device and terminal server peripheral
    Args:
        device('obj'): device object
        connection_timeout('int'): connection timeout seconds
        check_interval('int'): check interval seconds
        max_time('int'): maximum time to keep checking seconds
    '''
    SPEEDS = [9600, 115200, 19200]
    connected = False
    terminal_servers = get_terminal_server(device)
    try:
        log.info(f'Connecting to device {device.name}')
        device.connect(connection_timeout=connection_timeout, settings=dict(GRACEFUL_DISCONNECT_WAIT_SEC=0, POST_DISCONNECT_WAIT_SEC=0))
        connected = True
    except Exception:
        device.disconnect()
        log.info(f'Could not connect to device {device}, updating the line speed and trying again.')
        for speed in SPEEDS:
            for terminal_server, terminal_server_lines in terminal_servers.items():
                if terminal_server in device.testbed.devices and not device.testbed.devices[terminal_server].is_connected():
                    log.info(f'Connecting to terminal server {terminal_server} to configure line speed')
                    device.testbed.devices[terminal_server].connect()
                elif terminal_server not in device.testbed.devices:
                    continue
                lines = get_lines(terminal_server_lines)
                for line in lines:
                    log.debug(f'Configure speed {speed} for line {line}')
                    device.api.configure_terminal_line_speed(device.testbed.devices[terminal_server], line, speed)
            try:
                connected = verify_device_connection(device, timeout=max_time, interval=check_interval)
            except (UniconBackendDecodeError, ConnectionError):
                log.info(f'Could not connect to device {device} at speed {speed}')
                continue
            if connected:
                log.info(f'Successfully configured {device.name} at speed {speed}')
                break

    if connect_to_device(device):
        try:
            out = device.parse('show terminal')
        except SchemaEmptyParserError as e:
            log.error(e)
            out = {}
        device_speed = out.get('baud_rate', {}).get('tx')
        testbed_speed = get_speed(terminal_servers)
        if device_speed and testbed_speed and device_speed != testbed_speed:
            device.switchto('config')
            device.execute('line 0')
            device.sendline(f'speed {testbed_speed}')
            for terminal_server, terminal_server_lines in terminal_servers.items():
                lines = get_lines(terminal_server_lines)
                if terminal_server in device.testbed.devices and not device.testbed.devices[terminal_server].is_connected():
                    log.info(f'Connecting to terminal server {terminal_server} to configure line speed')
                    device.testbed.devices[terminal_server].connect()
                elif terminal_server not in device.testbed.devices:
                    continue
                for line in lines:
                    log.debug(f'Configure speed {testbed_speed} for line {line}')
                    device.api.configure_terminal_line_speed(device.testbed.devices[terminal_server], line, testbed_speed)
            device_connection_provider_connect(device)
            if device.state_machine.current_state != 'enable':
                log.exception(f'Could not configure speed on device {device.name}')
            else:
                log.info(f'Successfully connected to device after configuring defined speed {testbed_speed}')
    for terminal_server in terminal_servers:
        if terminal_server in device.testbed.devices and device.testbed.devices[terminal_server].is_connected():
            device.testbed.devices[terminal_server].disconnect()


def configure_terminal_line_speed(device, terminal_device, terminal_line, speed):
    ''' Configure terminal line speed
    Args:
        device: device object
        terminal_device: terminal device object
        terminal_line(int): line number
        speed(int): speed to configure
    '''
    cmd = []
    cmd.append(f'line {terminal_line}')
    cmd.append(f'speed {speed}')
    log.info(f'Configuring speed {speed} on line {terminal_line}')
    try:
       terminal_device.configure(cmd)
    except SubCommandFailure as e:
        log.exception(f"Failed to configure speed {speed} for line {terminal_line} for device {device}")

def configure_peripheral_terminal_server(device):
    ''' configure terminal server lines for peripherals
    Args:
        device: device object
    '''
    if hasattr(device, 'peripherals') and 'terminal_server' in device.peripherals:
        for terminal_server, terminal_server_lines in device.peripherals['terminal_server'].items():
            if isinstance(terminal_server_lines, list) and terminal_server in device.testbed.devices:
                with ensure_connection(device.testbed.devices[terminal_server]):
                    for line in terminal_server_lines:
                        if isinstance(line, dict) and line.get('speed') and line.get('line'):
                            configure_terminal_line_speed(device, device.testbed.devices[terminal_server], line['line'], line['speed'])
                        else:
                            log.error('the value for line or speed is not provided!')
            else:
                log.error(f'Terminal server {terminal_server} is not in the testbed or the line is not a list')
    else:
        log.error(f'Device {device} has no peripherals or terminal_server!')


def load_image(device, images, server=None, protocol=None, **kwargs):
    ''' Load image api
    Args:
        device (obj): Device object
        images (list): Image to install
        server (str): Name of the server. Defaults to None
        protocol (str): Protocol used for copy operation. Defaults to None
    '''

    # default template is set to LOAD IMAGE because
    # it will not have the reset_configuration stage
    kwargs.setdefault("template_name", "LOAD_IMAGE")

    if server and protocol:
        device.api.clean(images=images,
                        copy_to_device__origin__hostname=server,
                        copy_to_device__protocol=protocol,
                        **kwargs)
    elif server:
        device.api.clean(images=images,
                        copy_to_device__origin__hostname=server,
                        **kwargs)
    elif protocol:
        device.api.clean(images=images,
                        copy_to_device__protocol=protocol,
                        **kwargs)
    else:
        device.api.clean(images=images, **kwargs)

def get_server_certificate_pem(device, hostname, port=443):
    """ Retrieve server certificate in PEM format from a server.
    
    Args:
        device (obj): Device object.
        hostname (str): Hostname or IP address of the server.
        port (int, optional): Port number of the server. Default is 443.
    
    Returns:
        str: Server certificate in PEM format.

    Raises:
        RuntimeError: If the proxy relay cannot be started.
    """
    server_hostname = hostname

    # Check if a proxy is configured for the device
    # If so, establish a socat relay through the proxy
    proxy = device.api.get_proxy()
    if proxy:
        proxy_dev = device.api.convert_server_to_linux_device(proxy) or \
            device.testbed.devices.get(proxy)
        proxy_dev.connect()
        relay = proxy_dev.api.start_socat_relay(
            remote_ip=hostname, remote_port=port)
        if not relay:
            raise RuntimeError('Unable to set up proxy relay for server certificate retrieval')
        proxy_port, proxy_pid = relay
        
        hostname = device.testbed.servers[proxy]['address']
        port = proxy_port

    # Fetch the PEM cert and return it, then close the socat relay if created
    context = ssl._create_unverified_context()
    try:
        with socket.create_connection((hostname, port)) as sock:
            with context.wrap_socket(sock, server_hostname=server_hostname) as ssock:
                der_cert = ssock.getpeercert(binary_form=True)
                # Convert DER to PEM (base64 encoded with header/footer)
                pem_cert = ssl.DER_cert_to_PEM_cert(der_cert)
                return pem_cert
    finally:
        if proxy:
            proxy_dev.api.stop_socat_relay(proxy_pid)


def check_config_options(device, cmd, options, timeout=30):
    """ Return True if all expected options are present in '<cmd> ?' help in config mode.
    Suppresses '% Incomplete command.' so we can parse the help text.
    
    Args:
        device (obj): Device object.
        cmd (str): Command to retrieve configuration options.
        options (list): List of configuration options to look for.
        timeout (int, optional): Timeout for command execution. Default is 30 seconds.
    
    Returns:
        bool: True if all expected options are present, False otherwise.
    """
    base_cmd = cmd.strip()

    try:
        # Issue '<cmd> ?' in config mode and disable error matching to avoid SubCommandFailure.
        output = device.configure(
            f"{base_cmd} ?",
            timeout=timeout,
            state='config',
            error_pattern=[]  # critical: ignore '% Incomplete command.'
        )
    except SubCommandFailure as e:
        # Should not happen with error_pattern=[], but keep for completeness.
        log.error(f"Failed to get help for '{base_cmd}' on {device.name}: {e}")
        return False

    # Normalize output to a string (older Unicon may return dict when list is passed)
    if isinstance(output, dict):
        output = "\n".join(str(v) for v in output.values())

    # Collect only help lines that look like: "  token    description"
    help_lines = [ln for ln in output.splitlines()
                  if re.match(r'^\s+[A-Za-z0-9._-]+\s+', ln)]

    if not help_lines:
        log.error("No help lines captured; try increasing timeout or disabling paging (terminal length 0).")
        return False

    # Verify each expected option appears at start of a help line.
    # log all options that aren't found before returning False.
    i = 0
    for opt in options:
        pat = rf'^\s*{re.escape(opt)}\s+'
        if not any(re.match(pat, ln) for ln in help_lines):
            log.error(f"Option '{opt}' not found in output")
            i += 1

    if i > 0:
        log.error(f"Total options not found: {i} out of {len(options)}")
        return False

    log.debug("All options found in output")
    return True

  
def get_proxy(device):
    """ Retrieve proxy server for the device if configured.

    Args:
        device (obj): Device object.

    Returns:
        str: Proxy server hostname or IP address, or None if not configured.
    """

    proxy = None

    # Check if a proxy is configured for the device
    if getattr(device, 'via', None):
        conn_info = device.connections[device.via]
        proxy = conn_info.get('proxy') or conn_info.get('sshtunnel', {}).get('host')
    else:
        # Loop through all connections to find a proxy
        for conn_name, conn_info in device.connections.items():
            if conn_name == 'defaults':
                continue
            proxy = conn_info.get('proxy') or conn_info.get('sshtunnel', {}).get('host')
            if proxy:
                break
    return proxy


def get_slot_num_by_interface(interface):
    """
    Get slot num by interface
    Args:
        interface(`str`): Interface name, example GigabitEthernet0/1/2
    Returns:
        slot_num(`str`): slot num, example 0/1
    """
    # GigabitEthernet0/1/2
    pattern = re.compile(r"(?P<slot_num>\d+/\d+)")
    match = pattern.search(interface)
    slot_num = match.groupdict().get('slot_num') if match else None
    return slot_num


def _resolve_ping_diagnostic_interface(device, name):
    try:
        interface = device.interfaces[name]
    except (AttributeError, KeyError, TypeError):
        interface = None
    resolved = getattr(interface, 'name', None)
    return (resolved if isinstance(resolved, str) else name), interface


def _run_ping_diagnostic_commands(device, commands):
    results = {}
    for command in commands:
        try:
            output = device.execute(command)
        except Exception as error:
            log.warning("Connectivity diagnostic %r on %s failed: %s",
                        command, device.name, error)
            results[command] = None
        else:
            log.info("Connectivity diagnostic on %s: %s\n%s",
                     device.name, command, output)
            results[command] = output
    return results


def collect_ping_failure_diagnostics(device, peer_ip, vrf=None,
                                     interface=None, linux_device=None,
                                     linux_interface=None, linux_peer_ip=None):
    """Log Cisco and optional Linux state after a failed ping.

    Args:
        device (obj): Cisco device on which to run diagnostics.
        peer_ip (str): Ping target for the Cisco route lookup.
        vrf (str, optional): VRF for the Cisco route lookup.
        interface (str, optional): Cisco interface name or testbed alias.
        linux_device (obj or str, optional): Linux device object or its
            testbed name or alias.
        linux_interface (str, optional): Linux interface name or testbed alias.
        linux_peer_ip (str, optional): Target for the Linux route lookup;
            defaults to the Cisco interface's IPv4 address when available.

    Returns:
        dict: ``{'cisco': {command: output}, 'linux': {command: output}}``.
        The ``cisco`` mapping is always present; ``linux`` is present only
        when the Linux device resolves. Failed commands have a ``None`` output.
    """
    results = {}
    interface_name, interface_obj = _resolve_ping_diagnostic_interface(
        device, interface)

    commands = ['show clock detail', 'show ip arp']
    if interface_name:
        commands.extend((f'show interfaces {interface_name}',
                         f'show ip interface {interface_name}',
                         f'show running-config interface {interface_name}'))
    try:
        destination = ip_address(peer_ip)
    except (TypeError, ValueError):
        log.warning("Skipping Cisco route diagnostic: %r is not an IP address",
                    peer_ip)
    else:
        route = 'show ip route' if destination.version == 4 else 'show ipv6 route'
        if vrf:
            route += f' vrf {vrf}'
        commands.append(f'{route} {destination}')
    results['cisco'] = _run_ping_diagnostic_commands(device, commands)

    if not linux_device:
        return results

    if isinstance(linux_device, str):
        devices = getattr(getattr(device, 'testbed', None), 'devices', {})
        linux_name = linux_device
        linux_device = devices.get(linux_name)
        if linux_device is None:
            linux_device = next(
                (candidate for candidate in devices.values()
                 if getattr(candidate, 'alias', None) == linux_name), None)
        if linux_device is None:
            log.warning("Skipping Linux connectivity diagnostics: %s is not in the testbed",
                        linux_name)
            return results

    commands = ['date -u', 'ip -br address']
    linux_interface_name, _ = _resolve_ping_diagnostic_interface(
        linux_device, linux_interface)
    if linux_interface_name:
        commands.append(f'ip -s link show dev {linux_interface_name}')
    if not linux_peer_ip and interface_obj is not None:
        linux_peer_ip = getattr(getattr(interface_obj, 'ipv4', None), 'ip', None)
    if linux_peer_ip:
        try:
            destination = ip_address(linux_peer_ip)
        except (TypeError, ValueError):
            log.warning("Skipping Linux route diagnostic: %r is not an IP address",
                        linux_peer_ip)
        else:
            commands.append(f'ip route get {destination}')
    if linux_interface_name:
        commands.append(f'ip neigh show dev {linux_interface_name}')
    results['linux'] = _run_ping_diagnostic_commands(linux_device, commands)
    return results
