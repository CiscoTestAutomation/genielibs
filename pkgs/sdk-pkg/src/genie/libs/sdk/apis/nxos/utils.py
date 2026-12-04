"""Utility type functions that do not fit into another category"""

# Python
import logging
import re
import yaml

# Genie
from genie.libs.sdk.apis.utils import get_config_dict
from genie.libs.sdk.apis.execute import (
    _DiskCleanupStrategy,
    _free_up_disk_space_for_roles,
    _get_entry_type,
)
from genie.libs.parser.nxos.ping import Ping
from genie.metaparser.util.exceptions import SchemaEmptyParserError
from genie.libs.sdk.apis.utils import copy_from_device as generic_copy_from_device
from genie.utils.timeout import Timeout
from genie.libs import clean
from genie.abstract import Lookup

# PyATS
from pyats.async_ import pcall
from pyats.log.utils import banner

# unicon
from unicon.eal.dialogs import Dialog, Statement
from unicon.core.errors import SubCommandFailure

log = logging.getLogger(__name__)


def _classify_nxos_disk_cleanup_entry(entry_name, file_details):
    """Return the NX-OS entry type, falling back to its name suffix."""
    return _get_entry_type(entry_name, file_details, use_name_fallback=True)


def _delete_nxos_disk_cleanup_batch(device, destination, protected_files,
                                    candidate_batch, directory_output,
                                    allow_deletion_failure, deadline,
                                    **_kwargs):
    """Delete an NX-OS batch of validated regular files."""
    return device.api.delete_unprotected_files(
        directory=destination,
        protected=protected_files,
        files_to_delete=[candidate.path for candidate in candidate_batch],
        dir_output=directory_output,
        allow_failure=allow_deletion_failure,
        destination=destination,
        deadline=deadline,
    )


def _get_nxos_disk_cleanup_space(device, destination):
    """Return available space through the NX-OS platform API."""
    return device.api.get_available_space_after_cleanup(directory=destination)


_NXOS_DISK_CLEANUP_STRATEGY = _DiskCleanupStrategy(
    classify_entry=_classify_nxos_disk_cleanup_entry,
    delete_batch=_delete_nxos_disk_cleanup_batch,
    get_available_space=_get_nxos_disk_cleanup_space,
)


def free_up_disk_space(device, destination, required_size, skip_deletion,
    protected_files, compact=False, min_free_space_percent=None,
    dir_output=None, allow_deletion_failure=False, recursive=False):
    """Delete safe NX-OS regular files until enough space is available.

    Args:
        device ('obj'): Device object.
        destination ('str'): Destination directory, such as bootflash:/.
        required_size ('int'): Required free space in bytes.
        skip_deletion ('bool'): Only perform the space check when True.
        protected_files ('list'): File names or patterns that must not be
            deleted.
        compact ('bool'): Apply compact-image size estimation.
        min_free_space_percent ('int'): Minimum acceptable free-space percent.
        dir_output ('str'): Optional captured output of the 'dir' command.
        allow_deletion_failure ('bool'): Ignore individual deletion failures.
        recursive ('bool'): Retained for generic API compatibility. NX-OS
            directories are not cleanup candidates.

    Returns:
        bool: True when enough space is verified, otherwise False.
    """
    return _free_up_disk_space_for_roles(
        device=device,
        destination=destination,
        required_size=required_size,
        skip_deletion=skip_deletion,
        protected_files=protected_files,
        compact=compact,
        min_free_space_percent=min_free_space_percent,
        dir_output=dir_output,
        allow_deletion_failure=allow_deletion_failure,
        recursive=recursive,
        cleanup_strategy=_NXOS_DISK_CLEANUP_STRATEGY,
    )


def scp(device,
        local_path,
        remote_path,
        remote_device,
        remote_user=None,
        remote_pass=None,
        remote_via=None,
        vrf=None,
        return_filename=False):
    """ copy files from local device to remote device via scp
        Args:
            device (`obj`) : Device object (local device)
            local_path (`str`): path with file on local device
            remote_device (`str`): remote device name
            remote_path (`str`): path with/without file on remote device
            remote_user (`str`): use given username to scp
                                 Default to None
            remote_pass (`str`): use given password to scp
                                 Default to None
            remote_via (`str`) : specify connection to get ip
                                 Default to None
            vrf (`str`): use vrf where scp find route to remote device
                                 Default to None
            return_filename (`bool`): if True, will return list of copied files
        Returns:
            result (`bool` or `tuple`): True if scp successfully done 
                                        if return_filename is True, return list of copied filename

    """
    return_filenames = []

    # convert from device name to device object
    remote_device = device.testbed.devices[remote_device]
    # set credential for remote device
    username, password = remote_device.api.get_username_password()
    if remote_user:
        username = remote_user
    if remote_pass:
        password = remote_pass

    # find ip for remote server from testbed yaml
    if remote_via:
        if remote_via in remote_device.connections:
            remote_device_ip = str(remote_device.connections[remote_via]['ip'])
        else:
            log.warn(
                'remote_via {rv} for device {d} is not defined in testbed.yaml.'
                .format(rv=remote_via, d=remote_device.name))
            return return_filenames if return_filename else False
    else:
        remote_device_ip = str(
            remote_device.connections[remote_device.via]['ip'])

    # complete remote_path with credential and ip
    if remote_path[-1] != '/':
        remote_path += '/'
    remote_path = "scp://{id}@{ip}/{rp}".format(id=username,
                                                ip=remote_device_ip,
                                                rp=remote_path)

    s1 = Statement(pattern=r".*Are you sure you want to continue connecting",
                   action="sendline(yes)",
                   args=None,
                   loop_continue=True,
                   continue_timer=False)
    s2 = Statement(pattern=r".*password:",
                   action="sendline({pw})".format(pw=password),
                   args=None,
                   loop_continue=True,
                   continue_timer=False)
    dialog = Dialog([s1, s2])

    try:
        if vrf:
            out = device.execute("copy {lp} {rp} vrf {vrf}".format(
                lp=local_path, rp=remote_path, vrf=vrf),
                                 reply=dialog)

            # 1612443652_0x1b01_bgp_log.4609.tar.gz
            p = re.compile(
                r'^(?P<fn>(?!{username})\S+\.\S+)'.format(username=username))
            for line in out.splitlines():
                m = p.match(line)
                if m:
                    fn = m.groupdict()['fn']
                    if fn not in return_filenames:
                        return_filenames.append(fn)

        else:
            out = device.execute("copy {lp} {rp}".format(lp=local_path,
                                                         rp=remote_path),
                                 reply=dialog)
    except Exception as e:
        log.warn("Failed to copy from {lp} to {rp} via scp: {e}".format(
            lp=local_path, rp=remote_path, e=e))
        return False

    if return_filename:
        return return_filenames
    else:
        # return True/False depending on result
        return 'Copy complete.' in out

def get_md5_hash_of_file(device, file, timeout=60):
    """ Return the MD5 hash of a given file.

    Args:
        device (obj): Device to execute on
        file (str): File to calculate the MD5 on
        timeout (int, optional): Max time in seconds allowed for calculation.
            Defaults to 60.

    Returns:
        MD5 hash (str), or None if something went wrong
    """
    # show file test_file.bin md5sum
    # f9e90a6ca1a911a5e89a1bbac088bfec
    try:
        return device.execute('show file {} md5sum'.format(file),
                              timeout=timeout)
    except Exception as e:
        log.warning(e)
        return None

def ping(device,
         address,
         ttl=None,
         timeout=None,
         tos=None,
         dscp=None,
         size=None,
         count=None,
         source=None,
         rapid=False,
         do_not_fragment=False,
         validate=False,
         vrf=None,
         command=None,
         output=None):
    """ execute ping and parse ping result and return structure data

    Args:
        device ('obj'): Device object
        address ('str'): Address value
        tos ('int'): Not supported. type of service value
        dscp (`str`): Not supported. DSCP value
        size ('str'): data bytes expected
        ttl ('int'): Not supported
        timeout ('int'): timeout interval
        count ('int'): repeat count
        source ('str'): source address or interface, default: None
        rapid ('bool'): Not supported
        do_not_fragment ('bool'): enable do not fragment bit in IP header, default: False
        validate (`bool`): Not supported. validate reply data, default: False
        vrf ('str'): VRF name
        command (`str`): ping command. This will ignore all other arguments
        output (`str`): ping command output. no parser call involved
    Returns:
        Boolean
    Raises:
        None

    """
    try:
        obj = Ping(device=device)
        return obj.parse(addr=address,
                         vrf=vrf,
                         tos=tos,
                         dscp=dscp,
                         size=size,
                         ttl=ttl,
                         timeout=timeout,
                         count=count,
                         source=source,
                         rapid=rapid,
                         do_not_fragment=do_not_fragment,
                         validate=validate,
                         command=command,
                         output=output)
    except SchemaEmptyParserError:
        log.info('parsed_output was empty')
        return {}
    except Exception as e:
        log.warning(e)
        return {}

def verify_ping(device,
                address,
                ttl=None,
                timeout=None,
                tos=None,
                dscp=None,
                size=None,
                count=None,
                source=None,
                rapid=False,
                do_not_fragment=False,
                validate=False,
                vrf=None,
                command=None,
                output=None,
                expected_max_success_rate=100,
                expected_min_success_rate=1,
                max_time=60,
                check_interval=10):
    """ execute ping and return True if ping is successful

    Args:
        device ('obj'): Device object
        address ('str'): Address value
        ttl ('int'): Not supported
        timeout ('int'): timeout interval
        tos ('int'): Not supported. type of service value
        dscp (`str`): Not supported. DSCP value
        size ('str'): data bytes expected
        count ('int'): repeat count
        source ('str'): source address or interface, default: None
        rapid ('bool'): Not supported
        do_not_fragment ('bool'): enable do not fragment bit in IP header, default: False
        validate (`bool`): Not supported. validate reply data, default: False
        vrf ('str'): VRF name
        command (`str`): ping command. This will ignore all other arguments
        output (`str`): ping command output. no parser call involved
        expected_max_success_rate (int): Expected maximum success rate (default: 100)
        expected_min_success_rate (int): Expected minimum success rate (default: 1)
        max_time (`int`): Max time, default: 30
        check_interval (`int`): Check interval, default: 10
    """

    _timeout = Timeout(max_time, check_interval)
    while _timeout.iterate():
        res = ping(
            device, address, ttl, timeout, tos, dscp, size, count, source,
            rapid, do_not_fragment, validate, vrf, command, output
        )
        if res == {}:
            log.info('Ping failed')
            _timeout.sleep()
            continue
        rate = res['ping']['statistics']['success_rate_percent']
        if rate >= expected_min_success_rate and rate <= expected_max_success_rate:
            return True
        else:
            log.info('Ping success rate is not in the expected range. Expected min: {em}, max: {ex}, actual: {a}'.format(
                em=expected_min_success_rate,
                ex=expected_max_success_rate,
                a=rate
            ))
            _timeout.sleep()
    return False

def get_mgmt_src_ip_addresses(device):
    """ Get the source IP addresses connected via SSH to the device.

    Returns:
        List of IP addresses or []
    """
    # tcp      ESTABLISHED  0         5.25.25.5(23)
    #          management   0         5.25.24.1(54062)
    show_sockets_output = device.execute('show sockets connection tcp')
    mgmt_src_ip_addresses = set(re.findall(
        r'tcp\s+ESTABLISHED\s+\d+\s+\S+\((?:22|23)\).+management +\d+ +(\S+)\(\d+\)',
        show_sockets_output, re.S))
    if not mgmt_src_ip_addresses:
        log.error('Unable to find management session, cannot determine management IP addresses')
        return []

    log.info('Device management source IP addresses: {}'.format(mgmt_src_ip_addresses))

    return mgmt_src_ip_addresses


def get_mgmt_ip_and_mgmt_src_ip_addresses(device, mgmt_src_ip=None):
    """ Get the management IP and source IP addresses connected via SSH to the device.

    if the mgmt_src_ip is provided, will use that for the lookup. If not, will
    select the 1st matching IP.
    Args:
        mgmt_src_ip: (str) local IP address (optional)
    Returns:
        List of IP addresses or []
    """
    # tcp      ESTABLISHED  0         5.25.25.5(23)
    #          management   0         5.25.24.1(54062)
    show_sockets_output = device.execute('show sockets connection tcp')
    mgmt_addresses = re.findall(
        r'tcp\s+ESTABLISHED\s+\d+\s+(\S+)\((?:22|23)\).+management +\d+ +(\S+)\(\d+\)',
        show_sockets_output, re.S)

    mgmt_src_ip_addresses = set([ip[1] for ip in mgmt_addresses if ip[1]])
    mgmt_ip_addresses = list(set([ip[0] for ip in mgmt_addresses if ip[0]]))

    for ip_pair in mgmt_addresses:
        if mgmt_src_ip == ip_pair[1]:
            mgmt_ip = ip_pair[0]
            break
    else:
        mgmt_ip = mgmt_ip_addresses[0] if mgmt_ip_addresses else None

    if not mgmt_ip:
        log.error('Unable to find management session, cannot determine IP address')
        mgmt_ip = None

    if not mgmt_ip or not mgmt_src_ip_addresses:
        return None

    log.info('Device management IP: {}'.format(mgmt_ip))
    log.info('Device management source IP addresses: {}'.format(mgmt_src_ip_addresses))

    return (mgmt_ip, mgmt_src_ip_addresses)


def get_mgmt_interface(device, mgmt_ip=None):
    """ Get the management interface name.
    """
    return 'mgmt0'


def check_if_device_in_testbed_yaml(device_name, yaml_file):
    """ Check if the given device name is part of the devices yaml file

        Args:
            device_name ('str'): Name of the device to be found as a string
            yaml_file ('str'): Name(path) of the yaml file where the device
                       is to be found as a string
        Return value:
            Boolean. True, if found. False, if error/not found

    """
    try:
        with open(yaml_file, 'r') as myYamlFile:
            data = yaml.load(myYamlFile, Loader=yaml.FullLoader)
        for devices in data:
            if device_name in data[devices]:
                return True
    except Exception as e:
        log.warning("Failed to open/read {f}. Error: {e}".format(f=yaml_file, e=e))
    return False


def add_device_to_testbed_yaml_file(device_name, device_ip, yaml_file):
    """ Add device details to the devices yaml file

        Args:
            device_name ('str'): Name of the device to be added as a string
            device_ip ('str'): IP address of the device to be added as a string
            yaml_file ('str'): Name(path) of the yaml file where the device
                       is to be added as a string
        Return value:
            None

    """
    try:
        with open(yaml_file, 'r') as myYamlFile:
            data = yaml.safe_load(myYamlFile)
    except Exception as e:
        log.warning("Failed to open/read {f}. Error: {e}".format(f=yaml_file, e=e))
        return

    if "devices" in data:
        dict_contents = {'type': 'router', 'os': 'nxos', 'platform': 'n9k', 'alias': device_name, 'credentials': {'default': {'username': 'admin', 'password': 'insieme'}},
            'connections': {'cli': {'protocol': 'telnet', 'ip': device_ip}}}
        data['devices'][device_name] = dict_contents

    try:
        with open(yaml_file, 'w+') as write_file:
            yaml.safe_dump(data, write_file)
    except Exception as e:
        log.warning("Failed to open/write {f}. Error: {e}".format(f=yaml_file, e=e))
    return

def clear_logging(device):
    """ clear logging
        Args:
            device ('obj'): Device object
        Returns:
            output ('str'): Output of execution
        Raises:
            SubCommandFailure
    """

    try:
        output = device.execute("clear logging logfile")
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not clear logging on {device}. Error:\n{error}".format(device=device, error=e)
        )

    return output


def copy_from_device(device,
                     local_path,
                     remote_path=None,
                     server=None,
                     protocol=None,
                     vrf=None,
                     timeout=300,
                     timestamp=False,
                     http_auth=True,
                     use_kstack=True,
                     return_filename=False,
                     **kwargs):
    """
    Copy a file from the device to the server or local system (where the script is running).
    Local system copy uses HTTP and is only supported via telnet or SSH sessions.

    Args:
        device (Device): device object
        local_path (str): local path from the device (path including filename)
        remote_path (str): Path on the server (default: .) (optionally include filename)
        server (str): Server to copy file to (optional)
        protocol (str): Protocol to use to copy (default: http)
        vrf (str): VRF to use for copying (default: None)
        timeout('int'): timeout value in seconds, default 300
        timestamp (bool): include timestamp in filename (default: False)
        http_auth (bool): Use http authentication (default: True)
        use_kstack (bool): Use faster version of copy, defaults True
                           Not supported with a file transfer protocol
                           prompting for a username and password
        return_filename (bool): Return the copied filename for a local copy
            instead of the transfer output (default: False).

    Returns:
        (str, None): console output if successful, None if not

    If the server is not specified, below logic applies.

    If no filename is specified, the filename will be based on the device hostname
    and slugified name of the file determined from the local_path.

    The local IP adddress will be determined from the spawned telnet or ssh session.
    A temporary http server will be created and the show tech file will be sent
    to the host where the script is running.

    If the device is connected via proxy (unix jump host) and the proxy has
    'socat' installed, the upload will be done via the proxy automatically.

    Note: if the file already exists, it will be overwritten.
    """
    return generic_copy_from_device(
        device=device,
        local_path=local_path,
        remote_path=remote_path,
        server=server,
        protocol=protocol,
        vrf=vrf,
        timeout=timeout,
        timestamp=timestamp,
        http_auth=http_auth,
        use_kstack=use_kstack,
        return_filename=return_filename,
        **kwargs)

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
        Return:
            None
        Raise:
            Exception
            '''
    log.info(f'Get the recovery details from clean for device {device.name}')
    try:
        recovery_info = device.clean.get('device_recovery')
    except AttributeError:
        log.info(f'There is no recovery info for device {device.name}')
        recovery_info = {}

    console_activity_pattern = console_activity_pattern or recovery_info.get('console_activity_pattern') or "\\.\\.\\.\\."
    console_breakboot_char = console_breakboot_char or recovery_info.get('console_breakboot_char') or '\x03'
    console_breakboot_telnet_break =  console_breakboot_telnet_break or recovery_info.get('console_breakboot_telnet_break') or False
    grub_breakboot_char = grub_breakboot_char or recovery_info.get('grub_breakboot_char') or 'c'
    break_count = break_count or recovery_info.get('break_count') or 15
    timeout = timeout or recovery_info.get('timeout') or 750

    log.info('Destroy device connection.')
    try:
        device.destroy()
    except Exception:
        log.warning("Failed to destroy the device connection but "
                    "attempting to continue", exc_info=True)

    if golden_image or recovery_info.get('golden_image'):
        log.info(banner("Booting device '{}' with the Golden images".\
                        format(device.name)))
        log.info("Golden image information found:\n{}".format(golden_image))

    elif tftp_boot or recovery_info.get('tftp_boot'):
        log.info(banner("Booting device '{}' with the Tftp images".\
                        format(device.name)))
        log.info("Tftp boot information found:\n{}".format(tftp_boot))

    else:
        raise Exception('Global recovery only support golden image and tftp '
                         'boot recovery and neither was provided')

    # Need to instantiate to get the device.start
    # The device.start only works because of a|b
    device.instantiate(connection_timeout=timeout)

    # For each default connection, start a fork to try to recover the device
    try:
        abstract = Lookup.from_device(device, packages={'clean': clean})
        # Item is needed to be able to know in which parallel child
        # we are

        if device.is_ha and hasattr(device, 'subconnections'):
            start = [i.start[0] for i in device.subconnections]
        else:
            start = device.start

        pcall(
            abstract.clean.recovery.recovery.recovery_worker,
            start=start,
            ikwargs = [{'item': i} for i, _ in enumerate(start)],
            ckwargs = {
                'device': device,
                'console_activity_pattern': console_activity_pattern,
                'console_breakboot_char': console_breakboot_char,
                'console_breakboot_telnet_break': console_breakboot_telnet_break,
                'grub_activity_pattern': grub_activity_pattern or recovery_info.get('grub_activity_pattern'),
                'grub_breakboot_char': grub_breakboot_char,
                'break_count': break_count,
                'timeout': timeout,
                'golden_image': golden_image or recovery_info.get('golden_image'),
                'tftp_boot': tftp_boot or recovery_info.get('tftp_boot'),
                'recovery_password': recovery_password or recovery_info.get('recovery_password')}
        )
    except Exception as e:
        log.error(str(e))
        raise Exception(f"Failed to boot the device {device.name}", from_exception=e)
    else:
        log.info(f"Successfully boot the device {device.name}")
