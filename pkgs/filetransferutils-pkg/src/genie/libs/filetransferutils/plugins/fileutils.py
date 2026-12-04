""" File utils common base class """
from genie import abstract
abstract.declare_token()

import os
import re
import logging
import contextlib
import ipaddress
import socket
import time
import shlex
import subprocess
from functools import lru_cache
from urllib.parse import urlparse
from unicon.eal.dialogs import Statement, Dialog
from unicon.core.errors import SubCommandFailure
from genie.libs.filetransferutils.bases.fileutils import redact_url_credentials
from genie.libs.filetransferutils.exceptions import TimeLimitExceededOnFileTransfer

import contextlib

from functools import cache
from uuid import uuid4
from urllib.parse import urlparse

from cryptography import x509
from cryptography.hazmat.backends import default_backend

try:
    from genie.libs.filetransferutils.bases.fileutils import FileUtilsBase as server
    from genie.libs.filetransferutils.ftp.fileutils import filemode_to_mode
except ImportError:
    # For apidoc building only
    from unittest.mock import Mock
    server = Mock
    filemode_to_mode = Mock

logger = logging.getLogger(__name__)


class FileTransferConfigurationError(RuntimeError):
    """Raised when transfer prerequisite configuration cannot be completed."""

    phase = 'prerequisite_configuration'


def _refresh_device_state(device):
    """Refresh and return the current state for a connected device."""
    state_machine = getattr(device, 'state_machine', None)
    current_state = getattr(state_machine, 'current_state', None)
    detect_state = getattr(state_machine, 'detect_state', None)
    spawn = getattr(device, 'spawn', None)
    if not callable(detect_state) or spawn is None:
        return current_state

    context = getattr(device, 'context', None)
    if context is None:
        detect_state(spawn)
    else:
        detect_state(spawn, context=context)
    return getattr(state_machine, 'current_state', None)


# Error patterns to be caught when executing CLI on a device
FAIL_MSG = [
    'Permission denied[^,]', 'failed to copy', 'Unable to find',
    r'Error(?! opening tftp://255\.255\.255\.255)', 'operation failed',
    'Compaction is not supported', 'Copy failed', 'No route to host',
    'Connection timed out', 'not found', 'No space', 'not a remote file',
    'Could not resolve', 'Invalid URI', "couldn't connect to host",
    "no such file or directory (invalid server)", ".*Cannot overwrite/delete.*",
    "No such file or directory",
    r"(?m)^% Invalid input detected at '\^' marker\.[ \t]*\r?$"
]

# Parent inheritance
from .. import FileUtils as FileUtilsCommonDeviceBase


class FileUtils(FileUtilsCommonDeviceBase):

    def _normalize_destination_filename(self, destination):
        if destination:
            # proto://server:port//filename.bin -> /filename.bin
            # bootflash:/filename.bin -> /filename.bin
            try:
                p = urlparse(destination)
                # if destination ends with a slash, assume it's a directory
                # rather than a filename
                if not p.path.endswith('/'):
                    return p.path.replace('//', '/')
            except Exception:
                pass

    def send_cli_to_device(self, cli, used_server=None, invalid=None,
                           timeout_seconds=300, prompt_recovery=True,
                           destination='', **kwargs):
        """ Send command to a particular device and deal with its result

            Parameters
            ----------
                cli: `str`
                  Full command to be executed on the device
                invalid: `str`
                  Any invalid patterns need to be caught during execution
                timeout_seconds: `str`
                  The number of seconds to wait before aborting the operation.
                used_server: `str`
                  Server address/name
                destination: `str`
                  Destination url/path

            Returns
            -------
                `None`

            Raises
            ------
                Exception
                    When a device object is not present or device execution encountered
                    an unexpected behavior.

                ValueError
                    When a device execution output shows one of the invalid patterns.

            Examples
            --------
                # FileUtils
                >>> from ..fileutils import FileUtils

                  # copy flash:/memleak.tcl ftp://10.1.0.213//auto/tftp-ssr/memleak.tcl
                  >>> cmd = 'copy {f} {t}'.format(f=source, t=destination)

                  >>> FileUtils.send_cli_to_device(cli=cmd,
                  ...   timeout_seconds=timeout_seconds, **kwargs)
        """

        # Extract device from the keyword arguments, if not passed raise an
        # AttributeError
        device = kwargs.get('device') or getattr(self, 'device', None)
        if not device:
            raise AttributeError("Device object is missing, can't proceed with execution")

        # Extracting username and password to be used during device calls
        if used_server:
            # Case when cli sent contains the username
            # EX: admin@1.1.1.1

            if 'username' in kwargs and kwargs['username'] and kwargs['username'] in used_server:
                used_server = used_server.split('@')[1]
            username, password = self.get_auth(used_server,
                                               protocol=kwargs.get('protocol'))
        else:
            username = kwargs.get('username', '')
            password = kwargs.get('password', '')

        destination_filename = self._normalize_destination_filename(destination) or ''

        # Checking if user passed any extra invalid patterns
        if 'invalid' in kwargs:
            invalid = kwargs['invalid']

        # Create unicon dialog
        dialog = Dialog([
            Statement(pattern=r'Address or name of remote host.*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Destination filename.*$',
                      action=f'sendline({destination_filename})',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Abort Copy\? \[confirm\]\s*$',
                      action='sendline(n)',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'(?<!Abort Copy\? )\[confirm\]\s*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Are you sure you want to continue connecting.*$',
                      action='sendline(yes)',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Destination username.*$',
                      action='sendline({username})'.format(username=username),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Destination password.*$',
                      action='sendline({password})'.format(password=password),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'.*[D|d]estination file *name.*$',
                      action=f'sendline({destination_filename})',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Enter username:\s*$',
                      action='sendline({username})'.format(username=username),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'.*[P|p]assword:\s*$',
                      action='sendline({password})'.format(password=password),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'[P|p]assword for .*$',
                      action='sendline({password})'.format(password=password),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Do you want to delete.*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Host name or IP address.*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Delete filename.*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Source username.*$',
                      action='sendline({username})'.format(username=username),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Source filename.*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r' *[O|o]verwrite.*continu.*$',
                      action='sendline({overwrite})'.format(overwrite='yes' if kwargs.get('overwrite', True) else 'no'),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'.*Do you want to (overwrite|overwritte|overwrit).*$',
                      action='sendline({overwrite})'.format(
                          overwrite='y' if kwargs.get('overwrite', True) else 'n'),
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'Enter vrf.*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False),
            Statement(pattern=r'.*This is a directory. +Do you want to continue.*$',
                      action='sendline()',
                      loop_continue=True,
                      continue_timer=False)
            ])

        error_pattern = FAIL_MSG
        # Check if user passed extra error/fail patterns to be caught
        if invalid:
            error_pattern.extend(invalid)

        if hasattr(device, 'testbed'):
            if hasattr(device.testbed, 'custom'):
                if hasattr(device.testbed.custom, 'fileutils'):
                    error_pattern = device.testbed.custom.fileutils.get('error_pattern')
                    if isinstance(error_pattern, list):
                        error_pattern = error_pattern
                    append_error_pattern = device.testbed.custom.fileutils.get('append_error_pattern')
                    if isinstance(append_error_pattern, list):
                        error_pattern.extend(append_error_pattern)
        output = device.execute(cli,
                                prompt_recovery=prompt_recovery,
                                timeout=timeout_seconds,
                                reply=dialog,
                                error_pattern=error_pattern)

        return output

    def _ensure_temporary_transfer_route(self, device=None, **kwargs):
        """ Optionally install a temporary route towards the transfer
            endpoint for the duration of the transfer.

            The base implementation is intentionally a no-op so that every
            OS keeps its current behaviour. OS specific plugins may override
            this method and return a description of the route they added.

            Returns
            -------
                `None` when nothing was configured, otherwise a dict which is
                handed back to :meth:`_remove_temporary_transfer_route` for
                cleanup.
        """
        return None

    def _remove_temporary_transfer_route(self, device, temporary_route):
        """ Remove a route previously installed by
            :meth:`_ensure_temporary_transfer_route`.

            Only the exact route recorded at install time is removed, so a
            pre-existing route is never touched.
        """
        return None

    @contextlib.contextmanager
    def file_transfer_config(self, server=None, interface=None, **kwargs):
        """ Context manager to try configuring a device for an upcoming file
            transfer. Saves a configuration checkpoint, applies configuration,
            and upon exit reverts the configuration.

            Arguments
            ---------
            server: `str`
                The server address to copy files to or from.

            interface: `str`
                Device interface to use as source interface (will apply
                protocol source interface configuration to the device if provided)

        """
        device = kwargs.get('device') or getattr(self, 'device', None)
        if not device:
            raise AttributeError("Device object is missing, can't proceed with"
                                 " configuration")
        # device might be a connection, get actual device
        device = device.device

        # Optionally install a temporary route towards the transfer
        # endpoint. This is a no-op unless the OS plugin implements it, and
        # the route is removed again during cleanup below.
        temporary_route_kwargs = dict(kwargs)
        temporary_route_kwargs['device'] = device
        temporary_route_kwargs['interface'] = interface
        temporary_route = self._ensure_temporary_transfer_route(
            **temporary_route_kwargs)

        vrf = kwargs.get('vrf')
        strict_binding = (device.os == 'iosxe' and bool(vrf) and bool(interface) and
                          any(urlparse(kwargs.get(location) or '').scheme.lower() in ('http', 'https')
                              for location in ('source', 'destination')))
        # Retrieve correct config template for this OS
        if vrf:
            copy_config = getattr(self, 'COPY_CONFIG_VRF_TEMPLATE', None)
        else:
            copy_config = getattr(self, 'COPY_CONFIG_TEMPLATE', None)
        if strict_binding:
            # Generic IOS XE instances also need the HTTP client binding.
            copy_config = ['ip http client source-interface {interface}']

        if not (interface and copy_config):
            copy_config = None

        config_restore = []
        configuration_started = False
        configuration_failed = False
        configuration_complete = False

        try:
            if copy_config:
                config_send = []
                config_restore = []
                for each_config in copy_config:
                    config_line = each_config.split('{', 1)[0].strip()
                    is_negative = config_line.startswith('no ')
                    cfg_include = (config_line[3:].strip()
                                   if is_negative else config_line)
                    if interface:
                        each_config = each_config.format(vrf=vrf,
                                                         interface=interface,
                                                         blocksize=8192)
                    output = device.execute(
                        'show running-config | include {}'.format(cfg_include))
                    output = re.sub(r'.*Building configuration...',
                                    '',
                                    output,
                                    flags=re.S)
                    running_lines = [line.strip() for line in output.splitlines()
                                     if line.strip()]
                    if is_negative:
                        negative_configs = [
                            line for line in running_lines
                            if (line == config_line or
                                line.startswith(config_line + ' '))]
                        positive_configs = [
                            line for line in running_lines
                            if (line == cfg_include or
                                line.startswith(cfg_include + ' '))]

                        # A negative prerequisite is already satisfied when
                        # its negative form is configured or no positive form
                        # is present. Only remove and restore an active
                        # positive variant.
                        if negative_configs or not positive_configs:
                            continue

                        config_send.append(each_config)
                        config_restore.extend(positive_configs)
                        continue

                    running_configs = [
                        line for line in running_lines
                        if (line == cfg_include or
                            line.startswith(cfg_include + ' '))]
                    if each_config.strip() not in running_configs:
                        # prepare configure config and restore config
                        config_send.append(each_config)
                        if running_configs:
                            # A source-interface command can already exist with
                            # a different interface. Restore that exact command
                            # after the transfer instead of leaving the device
                            # configured with the transfer interface.
                            config_restore.append('no ' + each_config)
                            config_restore.extend(running_configs)
                        elif each_config.startswith('no '):
                            config_restore.append(each_config[3:])
                        else:
                            config_restore.append('no ' + each_config)
                if config_send:
                    # A configure timeout can happen after the device has
                    # committed the transaction while the connection is
                    # still in config mode.  Do not allow a transfer to run
                    # unless configure completed successfully.
                    configuration_started = True
                    device.configure(config_send)
                    current_state = getattr(
                        getattr(device, 'state_machine', None),
                        'current_state', None)
                    if current_state not in (None, 'enable'):
                        raise RuntimeError(
                            'Device is not in enable mode after file transfer '
                            'configuration: {}'.format(current_state))

            configuration_complete = True
            # Inside context manager
            yield

        except Exception as exc:
            if configuration_complete:
                # Preserve the original exception raised by the copy body.
                raise

            configuration_failed = True
            logger.warning(
                'Failed to apply file transfer configuration on %s; '
                'transfer was not attempted' % str(device),
                exc_info=True)
            raise FileTransferConfigurationError(
                'File transfer prerequisite configuration failed; '
                'transfer was not attempted: {}'.format(exc)) from exc

        finally:
            try:
                if config_restore and configuration_started:
                    restore_configuration = True
                    if configuration_failed:
                        try:
                            current_state = getattr(
                                getattr(device, 'state_machine', None),
                                'current_state', None)
                            if current_state != 'enable':
                                # ``end`` intentionally changes the connection
                                # state from config to enable. Allow that state
                                # change so Unicon does not reject the command
                                # after the device has already reached enable.
                                device.execute('end', allow_state_change=True)
                            detected_state = _refresh_device_state(device)
                            logger.info(
                                'File transfer configuration recovery for %s: '
                                'cached state before recovery=%s, detected '
                                'state after recovery=%s',
                                str(device), current_state, detected_state)
                            current_state = detected_state
                            if current_state not in (None, 'enable'):
                                logger.warning(
                                    'Unable to recover %s to enable mode; '
                                    'temporary file transfer configuration '
                                    'not restored', str(device))
                                restore_configuration = False
                        except Exception:
                            logger.warning(
                                'Failed to recover %s to enable mode; '
                                'temporary '
                                'file transfer configuration was not restored',
                                str(device), exc_info=True)
                            restore_configuration = False
                    if not restore_configuration and strict_binding:
                        raise FileTransferConfigurationError(
                            'Unable to restore HTTP/S source-interface configuration; '
                            'device did not recover to enable mode')
                    if restore_configuration:
                        try:
                            device.configure(config_restore)
                            # If specified, wait for a period of time after
                            # restoring configuration to let it settle
                            wait_time = kwargs.get('wait_after_restore', 1)
                            time.sleep(wait_time)
                        except Exception:
                            if strict_binding:
                                raise
                            logger.warning(
                                'Failed to restore configuration on %s'
                                % str(device), exc_info=True)
            finally:
                if temporary_route:
                    self._remove_temporary_transfer_route(
                        device, temporary_route)

    @lru_cache(maxsize=32)
    def is_valid_ip_cache(self, ip, device, vrf=None):
        # check if ip is reachable from device by sending ping command,
        # this one is cached that it only pings the first time
        try:
            if vrf:
                device.ping(ip, vrf=vrf)
            else:
                device.ping(ip)
            return True
        except SubCommandFailure:
            return False

    def is_valid_ip_no_cache(self, ip, device, vrf=None):
        # check if ip is reachable from device by sending ping command, not cached version
        try:
            if vrf:
                device.ping(ip, vrf=vrf)
            else:
                device.ping(ip)
            return True
        except SubCommandFailure:
            return False

    def is_valid_ip(self, ip, device=None, vrf=None, cache_ip=True):
        device = device or getattr(self, 'device')
        if cache_ip:
            return self.is_valid_ip_cache(ip, device, vrf)
        else:
            return self.is_valid_ip_no_cache(ip, device, vrf)

    def _get_certificate_address(self, hostname):
        """Resolve legacy aliases, stopping at a recorded automation endpoint."""
        certificate_addresses = getattr(self, '_certificate_addresses', {})
        address = hostname
        visited = set()
        while address not in certificate_addresses and self.url_mapping.get(address):
            if address in visited:
                raise ValueError('Cyclic certificate address mapping for {}'.format(hostname))
            visited.add(address)
            address = self.url_mapping[address]
        return certificate_addresses.get(address, address)

    def _resolve_server_route_url(self, url, device=None):
        """Rewrite URL hostname using server route lookup.

        If the URL hostname matches a known server in the testbed and that
        server has a management route covering the device's management IP,
        replace the hostname with the server's interface IP for the matching
        route.  This ensures the device reaches the *same* server via a
        device-reachable interface (preserving URL-path validity such as
        short-path symlinks).

        Never switches to a different server — only rewrites the hostname
        to a different interface on the same server.  If the server has no
        routes or no matching route, the URL is returned unchanged.

        Returns the (possibly rewritten) URL unchanged if no match is found.
        """
        parsed = urlparse(url)
        if not parsed.hostname:
            return url

        if device is None:
            return url

        # Get the actual device object if this is a connection
        dev = getattr(device, 'device', device)
        testbed = getattr(dev, 'testbed', None) or getattr(self, 'testbed', None)
        if testbed is None:
            return url

        # Get device management IP
        mgmt = getattr(dev, 'management', None)
        if not mgmt:
            mgmt = dev.get('management', {}) if hasattr(dev, 'get') else {}
        if not mgmt:
            return url

        address = mgmt.get('address', {}) if hasattr(mgmt, 'get') else getattr(mgmt, 'address', {})
        if not address:
            return url

        # Try ipv4 first, then ipv6
        device_ip = None
        for family in ('ipv4', 'ipv6'):
            raw = address.get(family) if hasattr(address, 'get') else getattr(address, family, None)
            if raw:
                raw_str = str(raw)
                # Strip prefix length (e.g. '192.168.3.2/16' -> '192.168.3.2')
                if '/' in raw_str:
                    raw_str = raw_str.split('/')[0]
                device_ip = raw_str
                break

        if not device_ip:
            return url

        servers = getattr(testbed, 'servers', None)
        if not servers:
            return url

        # Only look for a route on the SAME server the URL points to.
        # Never switch to a different server.
        # Resolve through url_mapping in case HTTPS CN rewriting has changed
        # the hostname (validate_and_update_url replaces IP with CN).
        lookup_hostname = parsed.hostname
        if hasattr(self, 'url_mapping'):
            if parsed.scheme.lower() == 'https':
                lookup_hostname = self._get_certificate_address(parsed.hostname)
            else:
                lookup_hostname = self.url_mapping.get(parsed.hostname, parsed.hostname)
        try:
            resolved_ip = dev.api.find_server_ip_for_device_ip(
                device_ip, servers, server_hostname=lookup_hostname)
        except Exception:
            logger.debug("Server route lookup failed for device IP %s",
                         device_ip, exc_info=True)
            return url

        if not resolved_ip or not isinstance(resolved_ip, str):
            logger.info("No route-based server IP found for device IP %s "
                        "— URL unchanged: %s", device_ip,
                        redact_url_credentials(url))
            return url

        # Validate resolved_ip is a usable IP address
        try:
            ipaddress.ip_address(resolved_ip)
        except (ValueError, TypeError):
            logger.info("Route lookup returned invalid IP '%s' for device IP %s "
                        "— URL unchanged: %s", resolved_ip, device_ip,
                        redact_url_credentials(url))
            return url

        # Only rewrite if the resolved IP differs from current hostname
        if resolved_ip == parsed.hostname:
            logger.info("Resolved server IP '%s' matches current URL host "
                        "— URL unchanged: %s", resolved_ip,
                        redact_url_credentials(url))
            return url

        logger.info("Resolved server route IP '%s' for device IP %s (URL host: '%s')",
                    resolved_ip, device_ip, parsed.hostname)

        original_hostname = parsed.hostname

        # Determine if URL hostname is a DNS name (not a raw IP).
        hostname_is_ip = False
        try:
            ipaddress.ip_address(parsed.hostname)
            hostname_is_ip = True
        except ValueError:
            pass

        # Only preserve DNS hostnames for HTTPS (cert CN validation).
        # For non-HTTPS protocols, rewrite DNS hostnames to the route IP
        # directly — there is no cert CN concern and the device may not
        # have `ip host` configured to resolve the name.
        if hostname_is_ip or parsed.scheme.lower() != 'https':
            logger.info("Rewriting URL host from '%s' to '%s' based on "
                        "server route for device IP %s",
                        parsed.hostname, resolved_ip, device_ip)
            url = url.replace(parsed.hostname, resolved_ip, 1)

        if hasattr(self, 'url_mapping'):
            https = parsed.scheme.lower() == 'https'
            if https:
                # Keep automation endpoints separate from device-facing host entries.
                if not hasattr(self, '_certificate_addresses'):
                    self._certificate_addresses = {}
                self._certificate_addresses[original_hostname] = lookup_hostname
                self._certificate_addresses[resolved_ip] = lookup_hostname
            # Retain legacy reverse aliases without creating name/route-IP cycles.
            if resolved_ip not in self.url_mapping and (not https or lookup_hostname != original_hostname):
                self.url_mapping[resolved_ip] = lookup_hostname
            if https or original_hostname in self.url_mapping:
                self.url_mapping[original_hostname] = resolved_ip

        return url

    def copyfile(self, source, destination, timeout_seconds, cmd, used_server,
                 *args, interface=None, **kwargs):
        """ Copy a file to/from device

            Copy any file to/from a device to any location supported on the
            device and on the running-configuration.

            Parameters
            ----------
                source: `str`
                    Full path to the copy 'from' location
                destination: `str`
                    Full path to the copy 'to' location
                timeout_seconds: `str`
                    The number of seconds to wait before aborting the operation
                cmd: `str`
                    Command to be executed on the device
                used_server: `str`
                    Server address/name

            Returns
            -------
                `str` or `dict`
                    Device command output by default. When ``return_result``
                    is passed as ``True``, a dictionary containing the legacy
                    output and resolved destination is returned.

            Raises
            ------
                TimeLimitExceededOnFileTransfer
                    The device CLI copy command exceeded ``timeout_seconds``.
                    The error identifies the credential-redacted command,
                    configured timeout, and elapsed time.
                Exception
                    When a device object is not present or device execution encountered
                    an unexpected behavior. Other copy failures keep their
                    original exception type.

            Examples
            --------
                # FileUtils
                >>> from pyats.utils.fileutils import FileUtils

                # Instanciate a filetransferutils instance for NXOS device
                >>> fu_device = FileUtils.from_device(device)

                # copy file from device to server
                >>> fu_device.copyfile(
                ...     source='flash:/memleak.tcl',
                ...     destination='ftp://10.1.0.213//auto/tftp-ssr/memleak.tcl',
                ...     timeout_seconds='300', device=device)

                # copy file from server to device
                >>> fu_device.copyfile(
                ...     source='ftp://10.1.0.213//auto/tftp-ssr/memleak.tcl',
                ...     destination='flash:/new_file.tcl',
                ...     timeout_seconds='300', device=device)

                # copy file from server to device running configuration
                >>> fu_device.copyfile(
                ...     source='ftp://10.1.0.213//auto/tftp-ssr/memleak.tcl',
                ...     destination='running-config',
                ...     timeout_seconds='300', device=device)
        """

        return_result = kwargs.pop('return_result', False)
        device = kwargs.get('device') or getattr(self, 'device', None)

        def result(output, resolved_destination):
            if not return_result:
                return output
            return {
                'status': 'indeterminate',
                'verified': False,
                'requested_destination': redact_url_credentials(destination),
                'resolved_destination': redact_url_credentials(
                    resolved_destination),
                'bytes_copied': None,
                'source_size': None,
                'destination_size': None,
                'output': redact_url_credentials(output),
                'error': None,
            }

        def execute_copy(cmd, destination):
            start_time = time.monotonic()
            try:
                return self.send_cli_to_device(
                    cli=cmd,
                    timeout_seconds=timeout_seconds,
                    used_server=used_server,
                    destination=destination,
                    **kwargs)
            except Exception as e:
                elapsed_time = time.monotonic() - start_time
                display_cmd = redact_url_credentials(cmd.replace('\r', ' ').replace('\n', ' '))
                # SCP/SFTP command operands can contain unescaped credentials.
                if display_cmd.lstrip().startswith(('scp ', 'sftp ')) or '://' not in display_cmd:
                    display_cmd = re.sub(r'(?<=\s).*@', '****@', display_cmd)
                display_cmd = re.sub(r'[?#]\S+', '', display_cmd)
                device_name = getattr(device, 'name', 'unknown')
                if any(isinstance(error, (TimeoutError, TimeLimitExceededOnFileTransfer))
                       for error in (e,) + e.args):
                    error_str = (
                        "File copy command '{}' on device '{}' timed out after "
                        "{:.1f} seconds (configured timeout: {} seconds)"
                        .format(display_cmd, device_name, elapsed_time,
                                timeout_seconds))
                    logger.error(error_str)
                    raise TimeLimitExceededOnFileTransfer(error_str) from None
                logger.error(
                    "File copy command '%s' on device '%s' failed after "
                    "%.1f seconds (configured timeout: %s seconds, error: %s)",
                    display_cmd, device_name, elapsed_time, timeout_seconds,
                    type(e).__name__)
                raise

        with self.file_transfer_config(
                used_server, interface=interface, **kwargs,
                source=source, destination=destination):
            try:
                output = execute_copy(cmd, destination)
                return result(output, destination)
            except Exception as e:
                error_str = str(e)

                # Retry with timestamp appended filename if permission denied to overwrite
                if "Permission denied" in error_str and "Cannot overwrite existing file" in error_str:
                    
                    device = kwargs.get('device') or getattr(self, 'device', None)
                    if not device:
                        logger.error("Device object not available for modify_filename")
                        raise e

                    # Extract directory and filename from destination
                    if ':' in destination:
                        dest_parts = destination.rsplit(':', 1)
                        prefix = dest_parts[0] + ':'
                        filepath = dest_parts[1].lstrip('/')  # Remove leading slash
                    else:
                        prefix = ''
                        filepath = destination

                    # Split into directory and filename
                    directory = os.path.dirname(filepath) if os.path.dirname(filepath) else ''
                    filename = os.path.basename(filepath)

                    # Use modify_filename API to generate unique name with timestamp
                    # This handles image length validation and consistent naming
                    new_filename = device.api.modify_filename(
                        file=filename,
                        directory=prefix + directory if directory else prefix,
                        protocol=used_server.get('protocol', 'https') if isinstance(used_server, dict) else 'https',
                        unique_file_name=True,
                        check_image_length=True
                    )

                    # Construct new destination
                    if directory:
                        new_destination = f"{prefix}{directory}/{new_filename}"
                    else:
                        # Avoid double slash when prefix already ends with ':'
                        new_destination = f"{prefix}{new_filename}"

                    # Update cmd with new destination
                    new_cmd = cmd.replace(destination, new_destination)

                    logger.warning("Permission denied to overwrite, retrying with new filename")
                    output = execute_copy(new_cmd, new_destination)
                    return result(output, new_destination)

                raise e

    def parsed_dir(self, target, timeout_seconds, dir_output, *args, **kwargs):
        """ Retrieve filenames contained in a directory.

            Do not recurse into subdirectories, only list files at the top level
            of the given directory.

            Parameters
            ----------
                target : `str`
                    The directory whose details are to be retrieved.

                timeout_seconds : `int`
                    The number of seconds to wait before aborting the operation.

                dir_output : `obj`
                    The OS corresponding `dir` parser object

            Returns
            -------
                `dict` : Dict of filename URLs and the corresponding info (ex:size)

            Raises
            ------
                AttributeError
                    device object not passed in the function call

                Exception
                    Parser encountered an issue

            Examples
            --------
                # FileUtils
                >>> from pyats.utils.fileutils import FileUtils

                # Instanciate a filetransferutils instance for NXOS device
                >>> fu_device = FileUtils.from_device(device)

                # list all files on the device directory 'flash:'
                >>> directory_output = fu_device.dir(target='flash:',
                ...     timeout_seconds=300, device=device)

                >>> directory_output['dir']['flash:/']['files']
                ...     (Pdb) directory_output['dir']['flash:/']['files']['boothelper.log']
                        {'index': '69699', 'permissions': '-rw-', 'size': '76',
                        'last_modified_date': 'Mar 20 2018 10:25:46 +00:00'}

        """

        # Extract device from the keyword arguments, if not passed raise an
        # AttributeError

        device = kwargs.get('device') or getattr(self, 'device', None)
        if not device:
            raise AttributeError("Device object is missing, can't proceed with"
                                 " execution")

        # Call the parser

        obj = dir_output(device=device)
        return obj.parse()

    def stat(self, target, timeout_seconds, dir_output, *args, **kwargs):
        """ Retrieve file details such as length and permissions.

            Parameters
            ----------
                target : `str`
                    The URL of the file whose details are to be retrieved.

                timeout_seconds : `int`
                    The number of seconds to wait before aborting the operation.

                dir_output : `obj`
                    The OS corresponding `dir` parser object

            Returns
            -------
                `file_details` : File details including size, permissions, index
                    and last modified date.

            Raises
            ------
                AttributeError
                    device object not passed in the function call

                Exception
                    Parser encountered an issue

            Examples
            --------
                # FileUtils
                >>> from pyats.utils.fileutils import FileUtils

                # Instanciate a filetransferutils instance for NXOS device
                >>> fu_device = FileUtils.from_device(device)

                # list the file details on the device 'flash:' directory
                >>> directory_output = fu_device.stat(target='flash:memleak.tcl',
                ...     timeout_seconds=300, device=device)

                >>> directory_output['size']
                ...     '104260'
                >>> directory_output['permissions']
                ...     '-rw-'

        """

        # Extract device from the keyword arguments, if not passed raise an
        # AttributeError
        device = kwargs.get('device') or getattr(self, 'device', None)
        if not device:
            raise AttributeError("Device object is missing, can't proceed with"
                                 " execution")

        return self.parsed_dir(target=target,
                               timeout_seconds=timeout_seconds,
                               dir_output=dir_output,
                               **kwargs)

    def deletefile(self, target, timeout_seconds, cmd = None, *args, **kwargs):
        """ Delete a file

            Parameters
            ----------
                target : `str`
                    The URL of the file whose details are to be retrieved.

                timeout_seconds : `int`
                    The number of seconds to wait before aborting the operation.

                cmd : `str`
                    Command to override the default delete command

            Returns
            -------
                None

            Raises
            ------
            Exception
                When a device object is not present or device execution encountered
                an unexpected behavior.

            Examples
            --------
                # FileUtils
                >>> from pyats.utils.fileutils import FileUtils

                # Instanciate a filetransferutils instance for NXOS device
                >>> fu_device = FileUtils.from_device(device)

                # delete a specific file on device directory 'flash:'
                >>> directory_output = fu_device.deletefile(
                ...     target='flash:memleak_bckp.tcl',
                ...     timeout_seconds=300, device=device)

        """

        # delete flash:memleak.tcl
        cmd = cmd or 'delete {f}'.format(f=target)

        self.send_cli_to_device(cli=cmd,
                                timeout_seconds=timeout_seconds,
                                **kwargs)

    def renamefile(self, source, destination, timeout_seconds, cmd, *args,
                   **kwargs):
        """ Rename a file

            Parameters
            ----------
                source : `str`
                    The URL of the file to be renamed.

                destination : `str`
                    The URL of the new file name.

                timeout_seconds : `int`
                    Maximum allowed amount of time for the operation.

            Returns
            -------
                None

            Raises
            ------
            Exception
                When a device object is not present or device execution encountered
                an unexpected behavior.

            Examples
            --------
                # FileUtils
                >>> from pyats.utils.fileutils import FileUtils

                # Instanciate a filetransferutils instance for NXOS device
                >>> fu_device = FileUtils.from_device(device)

                # rename the file on the device 'flash:' directory
                >>> fu_device.renamefile(target='flash:memleak.tcl',
                ...     destination='memleak_backup.tcl'
                ...     timeout_seconds=300, device=device)

        """

        self.send_cli_to_device(cli=cmd,
                                timeout_seconds=timeout_seconds,
                                **kwargs)

    def chmod(self, target, mode, timeout_seconds, *args, **kwargs):
        """ Change file permissions

            Parameters
            ----------
                target : `str`
                    The URL of the file whose permissions are to be changed.

                mode : `int`
                    Same format as `os.chmod`.

                timeout_seconds : `int`
                    Maximum allowed amount of time for the operation.

            Returns
            -------
                `None` if operation succeeded.

        """

        # To be used when implemented
        # import stat as libstat
        # stat.filemode(output.st_mode)
        # libstat.filemode(mode)

        raise NotImplementedError("The fileutils module {} "
                                  "does not implement chmod.".format(
                                      self.__module__))

    def validateserver(self,
                       cmd,
                       target,
                       timeout_seconds=300,
                       *args,
                       **kwargs):
        """ Make sure that the given server information is valid

            Function that verifies if the server information given is valid, and if
            the device can connect to it. It does this by saving `show clock`
            output to a particular file using transfer protocol. Then deletes the
            file.

            Parameters
            ----------
                cmd (`str`):  Command to be executed on the device
                target (`str`):  File path including the protocol, server and
                    file location.
                timeout_seconds: `str`
                    The number of seconds to wait before aborting the operation.
                    Default is 300

            Returns
            -------
                `None`

            Raises
            ------
                Exception: If the command from the device to server is unreachable
                    or the protocol used doesn't support remote checks.

            Examples
            --------
                # FileUtils
                >>> from pyats.utils.fileutils import FileUtils

                # Instanciate a filetransferutils instance for NXOS device
                >>> fu_device = FileUtils.from_device(device)

                # Validate server connectivity
                >>> fu_device.validateserver(
                ...     target='ftp://10.1.7.250//auto/tftp-ssr/show_clock',
                ...     timeout_seconds=300, device=device)
        """

        logger.info(
            'Verifying if server can be reached and if a temp file can '
            'be created')

        # Send the command
        try:
            self.send_cli_to_device(cli=cmd,
                                    timeout_seconds=timeout_seconds,
                                    **kwargs)
        except Exception as e:
            raise type(e)('TFTP/FTP server is unreachable') from e

        # Instanciate a server
        futlinux = server(testbed=self.testbed)

        # Check server created file
        try:
            futlinux.checkfile(target)
        except Exception as e:
            raise type(e)("Server created file can't be checked") from e

        # Delete server created file
        try:
            futlinux.deletefile(target)
        except Exception as e:
            raise type(e)("Server created file can't be deleted") from e

        # Great success!
        logger.info("Server is ready to be used")

    def copyconfiguration(self,
                          source,
                          destination,
                          cmd,
                          used_server,
                          timeout_seconds=300,
                          *args,
                          **kwargs):
        """ Copy configuration to/from device

            Copy configuration on the device or between locations supported on the
            device and on the server.

            Parameters
            ----------
                source: `str`
                    Full path to the copy 'from' location
                destination: `str`
                    Full path to the copy 'to' location
                timeout_seconds: `str`
                    The number of seconds to wait before aborting the operation
                vrf: `str`
                    Vrf to be used during copy operation

            Returns
            -------
                `None`

            Raises
            ------
                Exception
                    When a device object is not present or device execution
                    encountered an unexpected behavior.

            Examples
            --------
                # FileUtils
                >>> from pyats.utils.fileutils import FileUtils

                # Instantiate a filetransferutils instance for NXOS device
                >>> from pyats.utils.fileutils import FileUtils
                >>> fu_device = FileUtils.from_device(device)

                # copy file from server to device running configuration
                >>> fu_device.copyconfiguration(
                ...     source='ftp://10.1.0.213//auto/tftp-ssr/config.py',
                ...     destination='running-config',
                ...     timeout_seconds='300', device=device)

                # copy running-configuration to device memory
                >>> fu_device.copyconfiguration(
                ...     from_file_url='running-config',
                ...     to_file_url='bootflash:filename',
                ...     timeout_seconds='300', device=device)

                # copy startup-configuration running-configuration
                >>> fu_device.copyconfiguration(
                ...     from_file_url='startup-config',
                ...     to_file_url='running-config',
                ...     timeout_seconds='300', device=device)
        """

        self.send_cli_to_device(cli=cmd,
                                timeout_seconds=timeout_seconds,
                                used_server=used_server,
                                **kwargs)

    def execute_in_subprocess(self, command, timeout_seconds, **kwargs):
        """ Executes a command in a subprocess.

        Parameters
        ----------
            command : `str`
                The command to run

            timeout_seconds : `int`
                The maximum number of seconds to wait before aborting the
                command execution.

            kwargs : `dict`
                Extra arguments to pass to Popen constructor


        Returns
        -------
            `None`

        Raises
        ------
            `subprocess.CalledProcessError` if error is encountered.

            `subprocess.TimeoutExpired` if the timeout expires before the
            command returns a result.
        """
        if command:
            logger.info("Executing command %s" % redact_url_credentials(command))
            args = shlex.split(command)
            subprocess.check_call(args, timeout=timeout_seconds, shell=False,
                **kwargs)

class HTTPFileUtilsBase(FileUtilsCommonDeviceBase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.url_mapping = {}
        self._certificate_addresses = {}

    @cache
    def get_certificate_details(self, device, hostname, port):
        """Retrieve SSL/TLS certificate details from a server.
        This method connects to a server at the specified hostname and port to retrieve
        its SSL/TLS certificate in PEM format and select a TLS identity. An exact,
        case-insensitive DNS SAN match preserves the requested hostname; otherwise
        the certificate Common Name (CN) is used for legacy IP/generated-server URLs.
        Recorded automation endpoints or legacy URL aliases select the fetch address,
        independently of the requested identity and device-facing route.

        Args:
            device: The device object that provides the API interface for certificate retrieval.
            hostname (str): The hostname or IP address of the server to connect to.
            port (int): The port number on which to establish the SSL/TLS connection.

        Returns:
            tuple: A tuple containing:
                - cert (str): The PEM-encoded certificate string.
                - identity (str): The matching requested DNS hostname or legacy CN.

        Raises:
            Exception: May raise exceptions related to network connectivity, certificate
                parsing, or if neither a matching DNS SAN nor a CN is available.
        """
        address = self._get_certificate_address(hostname)
        cert = device.api.get_server_certificate_pem(address, port).strip()

        x_509_cert = x509.load_pem_x509_certificate(cert.encode(), default_backend())
        try:
            dns_names = x_509_cert.extensions.get_extension_for_class(
                x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
        except x509.ExtensionNotFound:
            dns_names = ()
        if any(name.lower() == hostname.lower() for name in dns_names):
            return cert, hostname
        common_names = x_509_cert.subject.get_attributes_for_oid(x509.oid.NameOID.COMMON_NAME)
        if not common_names:
            raise ValueError('Certificate has no matching DNS SAN or Common Name for {}'.format(hostname))
        return cert, common_names[0].value

    @contextlib.contextmanager
    def file_transfer_config(self, server=None, interface=None, **kwargs):
        """
        Context manager to configure device for file transfer operations.
        This method configures the device with necessary settings to perform file transfers,
        particularly for HTTPS-based transfers. It sets up DNS host entries, trustpoints, and
        PKI authentication, then cleans up these configurations after the transfer completes.

        Args:
            server (str, optional): Server address for file transfer. Defaults to None.
            interface (str, optional): Interface to use for file transfer. Defaults to None.
            **kwargs: Additional keyword arguments including:
                - device: Device object to configure (required)
                - source (str): Source URL for file transfer
                - destination (str): Destination URL for file transfer

        Yields:
            None: Control is yielded back to caller to perform file transfer operations

        Raises:
            AttributeError: If device object is not provided or cannot be found

        Notes:
            - For HTTPS URLs, retrieves server certificates and configures trustpoints
            - Configures literal-IP host entries for selected certificate identities
            - Automatically cleans up only transfer-owned configurations
            - Uses unique temporary trustpoint names
            - Uses the explicit transfer VRF, falling back to device.management.vrf
        """
        
        # Get device object
        device = kwargs.get('device') or getattr(self, 'device', None)
        if not device:
            raise AttributeError("Device object is missing, can't proceed with"
                                " configuration")
    
        # device might be a connection, get actual device
        device = device.device

        with super().file_transfer_config(server, interface=interface, **kwargs), \
                contextlib.ExitStack() as cleanup:
            # Need the source URL to extract hostname and port
            source = kwargs.get('source')
            destination = kwargs.get('destination')
            for loc in (source, destination):
                parsed_url = urlparse(loc)
                if parsed_url.scheme.lower() != 'https':
                    continue
                hostname = parsed_url.hostname
                port = parsed_url.port if parsed_url.port else 443

                # Retrieve server certificate
                cert, cn = self.get_certificate_details(device, hostname, port)

                mgmt = getattr(device, 'management', {})
                address = self.url_mapping.get(cn, hostname)
                try:
                    address = ipaddress.ip_address(address)
                except ValueError:
                    try:
                        address = ipaddress.ip_address(socket.getaddrinfo(
                            address, port, type=socket.SOCK_STREAM)[0][4][0])
                    except (OSError, IndexError, ValueError) as exc:
                        raise ValueError('Could not resolve HTTPS server address {}'.format(
                            self.url_mapping.get(cn, hostname))) from exc

                host_config = dict(
                    hostname=cn,
                    ip_address=str(address),
                    vrf=kwargs.get('vrf', mgmt.get('vrf'))
                )
                vrf = host_config['vrf']
                ipv6 = address.version == 6
                host_type = 'ipv6 host' if ipv6 and device.os == 'iosxe' else 'ip host'
                host_prefix = ('{} vrf {} {}'.format(host_type, vrf, cn)
                               if vrf else '{} {}'.format(host_type, cn))
                host_query = 'show running-config | include ^{}'.format(host_type)
                output = device.execute(host_query)
                existing_hosts = [line.split() for line in output.splitlines()
                                  if line.split()[:len(host_prefix.split())]
                                  == host_prefix.split()]
                if existing_hosts:
                    for entry in existing_hosts:
                        if ipv6:
                            entry[-1] = str(ipaddress.IPv6Address(entry[-1]))
                    expected_host = host_prefix.split() + [host_config['ip_address']]
                    if any(entry != expected_host for entry in existing_hosts):
                        raise ValueError('Conflicting IP host configuration for {}'.format(cn))
                else:
                    # Register before applying, so partially applied config is unwound too.
                    if ipv6 and device.os == 'iosxe':
                        # The IPv4 APIs cannot express an IOS XE IPv6 host entry.
                        host_command = host_prefix + ' ' + host_config['ip_address']
                        cleanup.callback(device.configure, ['no ' + host_command])
                        device.configure([host_command])
                    else:
                        cleanup.callback(device.api.unconfigure_ip_host, **host_config)
                        device.api.configure_ip_host(**host_config)

                # Configure trustpoint and PKI authenticate
                trustpoint = 'pyats_' + uuid4().hex
                cleanup.callback(device.api.unconfigure_trustpoint, trustpoint)
                device.api.configure_trustpoint(
                    revoke_check="none",
                    tp_name=trustpoint,
                    enrollment_option="terminal")
                device.api.configure_pki_authenticate_certificate(cert, trustpoint)

            yield

    def validate_and_update_url(self, url, device=None, **kwargs):
        """
        Updates an HTTPS URL using the server certificate's selected TLS identity.
        This method parses the provided URL and, if it uses HTTPS, retrieves the SSL certificate
        from the server, preserving an exact DNS SAN match or using the legacy CN.
        When rewritten, the mapping between identity and original hostname is stored.

        Args:
            url (str): The URL to validate and potentially update.
            device: Optional device object used to retrieve certificate details. Defaults to None.
            **kwargs: Additional keyword arguments passed to certificate retrieval.

        Returns:
            str: The URL with its selected TLS identity (HTTPS), or the original URL.
            
        Note:
            - Only HTTPS URLs are modified; other schemes are returned unchanged.
            - Rewritten identities map to the original hostname in self.url_mapping.
            - If no port is specified in the URL, port 443 is used by default for certificate retrieval.
        """
        
        parsed_url = urlparse(url)
        if parsed_url.scheme.lower() != 'https':
            return url
        _cert, cn = self.get_certificate_details(
            device, 
            parsed_url.hostname, 
            parsed_url.port if parsed_url.port else 443)
        
        # Rebuild URL with CN instead of hostname
        netloc = cn
        if parsed_url.port:
            netloc += f":{parsed_url.port}"
        rebuilt_url = parsed_url._replace(netloc=netloc)

        if cn != parsed_url.hostname:
            self.url_mapping[cn] = parsed_url.hostname

        return rebuilt_url.geturl()
