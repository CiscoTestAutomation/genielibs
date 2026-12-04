'''IOSXE execute functions for platform'''

# Python
import re
import logging
import time

# pyATS
from pyats.async_ import pcall
from pyats.utils.fileutils import FileUtils

# Genie
from genie.harness.utils import connect_device
from genie.utils.timeout import Timeout
from genie.metaparser.util.exceptions import SchemaEmptyParserError
from genie.libs.sdk.apis.execute import (
    _get_directory_file_details,
    _get_disk_cleanup_operation_timeout,
    _get_entry_size,
    _get_entry_type,
    _is_directory_entry,
)
from genie.abstract import deprecated

# Unicon
from unicon.eal.dialogs import Statement, Dialog
from unicon.core.errors import StateMachineError,SubCommandFailure
from unicon.plugins.iosxe.service_statements import proceed_confirm_stmt
from unicon.plugins.utils import get_device_mode

# Logger
log = logging.getLogger(__name__)


def execute_terminal_no_editing(device):
    """Disable terminal line editing for the current CLI session.

    Args:
        device (obj): Connected device whose terminal session to update.

    Returns:
        str: Device response to the terminal command.

    Raises:
        SubCommandFailure: If command execution fails.
    """
    try:
        return device.execute("terminal no editing")
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not disable terminal line editing on {device.name}: {e}"
        )


def execute_show_platform_hardware_qfp_active_feature_cts_datapath_cache_data(
    device,
):
    """Execute the QFP CTS datapath cache-data show command.

    Args:
        device (obj): Connected IOS XE device.

    Returns:
        str: Raw device output for the CTS datapath cache-data command.

    Raises:
        SubCommandFailure: If command execution fails.
    """
    command = "show platform hardware qfp active feature cts datapath cache-data"
    try:
        return device.execute(command)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not execute '{command}' on {device.name}: {e}"
        )

# Console-speed bits in the IOS-XE config-register (bits 5, 11, 12).
CONSOLE_SPEED_MASK = 0x1820


def _get_child_directory(parent_directory, entry_name):
    """Return child dir path with one separator and trailing slash."""
    if parent_directory.endswith(':'):
        child_directory = f'{parent_directory}/{entry_name}'
    elif parent_directory.endswith('/'):
        child_directory = f'{parent_directory}{entry_name}'
    else:
        child_directory = f'{parent_directory}/{entry_name}'

    return f'{child_directory.rstrip("/")}/'


def execute_delete_boot_variable(device, boot_images=[], timeout=300):
    ''' Delete the boot variables
        Args:
            device ('obj'): Device object
            boot_images ('list', optional): List of strings of system images to delete as boot variable.default is an empty list
            timeout ('int'): Max time to delete boot vars in seconds
    '''

    if not boot_images:
        log.info("Removing boot variable on {device}".format(device=device))
        try:
            device.configure('no boot system')
        except SubCommandFailure as e:
            raise SubCommandFailure(
                "Could not removing boot variable on {device}. Error:\n{error}".format(device=device, error=e))
    else:
        for image in boot_images:
            try:
                device.configure("no boot system {}".format(image), timeout=timeout)
            except Exception as e:
                raise Exception("Failed to delete boot variables on '{}'\n{}".\
                            format(device.name, str(e)))
            else:
                log.info("Deleted '{}' from BOOT variable".format(image))


def execute_set_boot_variable(device, boot_images, timeout=300):
    ''' Set the boot variables
        Args:
            device ('obj'): Device object
            boot_images ('list'): List of strings of system images to set as boot variable
            timeout ('int'): Max time to set boot vars in seconds
    '''

    for image in boot_images:
        try:
            device.configure("boot system {}".format(image), timeout=timeout)
        except Exception as e:
            raise Exception("Failed to set boot variables on '{}'\n{}".\
                            format(device.name, str(e)))
        else:
            log.info("Added '{}' to BOOT variable".format(image))


def execute_set_config_register(device, config_register, timeout=300,
                                preserve_console_speed=False):
    '''Set config register to load image in boot variable

    At rommon, callers can request that ``0x0`` be replaced with
    each connection's ``current & 0x1820`` so console-speed bits survive.
    Preservation is explicitly requested by the caller and does not depend
    on connection transport metadata.

        Args:
            device ('obj'): Device object
            config_register ('str'): Hexadecimal value to set the config
                register to
            timeout ('int'): Max time to set config-register in seconds
            preserve_console_speed ('bool'): Preserve the console-speed bits
                when writing ``0x0`` in rommon. Defaults to ``False``.
    '''
    # Collect all connections to process
    conn_list = getattr(device, 'subconnections', None) or [device.default]

    # Iterate through each connection to apply the configuration.
    for conn in conn_list:
        target = config_register

        if conn.state_machine.current_state == 'rommon' \
                and _requested_zero(config_register) \
                and preserve_console_speed:
            preserved = _get_preserved_console_speed_register(device, conn)
            if preserved is not None:
                target = preserved

        log.info(f"Setting config-register to '{target}' on {conn}")

        try:
            # Use confreg command in rommon mode
            if conn.state_machine.current_state == 'rommon':
                cmd = f'confreg {target}'
                conn.execute(cmd, timeout=timeout)
                continue
            # If the device is in standby state, skip it.
            # Otherwise, the standby will fail if locked.
            elif conn.role == "standby":
                continue
            else:
                conn.configure("config-register {}".format(target),
                            timeout=timeout)
        except Exception as e:
            raise Exception("Failed to set config register for '{d}'\n{e}".\
                            format(d=device.name, e=str(e)))


def _requested_zero(config_register):
    try:
        return int(config_register, 16) == 0
    except (TypeError, ValueError):
        return False


def _get_preserved_console_speed_register(device, conn):
    current = device.api.get_config_register(device=conn)
    if not current:
        return None

    try:
        target = hex(int(current, 16) & CONSOLE_SPEED_MASK)
    except (TypeError, ValueError) as error:
        log.warning(
            f"Could not compute preserved config-register for {device.name}: "
            f"{error}")
        return None

    log.info(
        f"Preserving console-speed bits on {device.name} connection {conn}: "
        f"current {current} -> writing {target}")
    return target


def execute_rommon_reset(device, timeout=300):
    '''To execute the reset command in rommon mode
        Args:
            device ('obj'): Device object
            timeout ('int'): Max time to set config-register in seconds
    '''
    log.info("API is not implemented.")


def _execute_write_erase(device, timeout=300):
    '''
    internal function of execute_write_erase for pcall
    '''

    log.info("Executing 'write erase' on the device")

    # Unicon Statement/Dialog
    write_erase = Statement(
        pattern=r".*remove all configuration files\! Continue\? \[confirm\]",
        action='sendline()',
        loop_continue=True,
        continue_timer=False)

    # Add permisson denied to error pattern
    origin = list(device.execute.error_pattern)
    error_pattern = ['.*[Pp]ermission denied.*']
    error_pattern.extend(origin)

    try:
        output = device.execute("write erase",
                                reply=Dialog([write_erase]),
                                timeout=timeout,
                                error_pattern=error_pattern)
    except Exception as err:
        log.error("Failed to write erase: {err}".format(err=err))
        raise Exception(err) from err
    finally:
        # restore original error pattern
        device.execute.error_pattern = origin

    if "[OK]" in output:
        log.info("Successfully executed 'write erase'")
    else:
        raise Exception("Failed to execute 'write erase'")


def execute_write_erase(device, timeout=300, devices=None, exclude_devices=None):
    ''' Execute 'write erase' on the device
        Args:
            device ('obj'): Device object
            timeout ('int'): Max time to for write erase to complete in seconds
            devices ('list`): list of device names. default to None
            exclude_devices ('list'): Exclude device list
        Usage:
            device.api.execute_write_erase(devices=['ce1', 'ce2', 'pe1'])
    '''
    if exclude_devices is None:
        exclude_devices = []
    if devices:
        device_list = [{
            'device': device.testbed.devices[dev]
        } for dev in devices if dev not in exclude_devices]
        ikwargs = device_list
        ckwargs = {'timeout': timeout}
        pcall(_execute_write_erase, ckwargs=ckwargs, ikwargs=ikwargs)
    else:
        _execute_write_erase(device=device, timeout=timeout)


def _execute_config_transaction_commit(device, timeout=300):
    '''Commit the running configuration in Controller-Managed mode.'''
    log.info("Executing 'config-transaction commit' on the device")

    # Execute the transaction in one service call so Unicon handles the
    # Controller-Managed state changes and confirmation prompt.
    output = device.execute(
        ['config-transaction', 'commit', 'end'],
        allow_state_change=True,
        service_dialog=Dialog([proceed_confirm_stmt]),
        timeout=timeout)

    commit_output = output.get('commit', '') or ''
    # The dialog handles the confirmation, and the warning prompt may remain
    # as the only commit output.
    warning_prompt = 'Proceed? [yes,no]' in commit_output
    if ('Commit complete.' in commit_output or
            'No modifications to commit.' in commit_output or
            warning_prompt):
        log.info("Successfully executed 'config-transaction commit'")
    else:
        raise Exception(
            "Failed to execute 'commit': {output}".format(
                output=commit_output))


def execute_write_memory(device, timeout=300):
    ''' Save running configuration based on the IOS XE operating mode.

        Controller-Managed mode uses config-transaction; other modes use
        write memory.
        Args:
            device ('obj'): Device object
            timeout ('int', optional): Max time for save operation to
                complete in seconds. Default is 300

        Returns:
            None

        Raises:
            Exception: If mode detection or the save operation fails.
    '''

    if get_device_mode(device) == 'Controller-Managed':
        return _execute_config_transaction_commit(device, timeout=timeout)

    log.info("Executing 'write memory' on the device")

    dialog = Dialog([
        Statement(
            pattern=r'Continue\? \[no\]:\s*$',
            action='sendline(yes)',
            loop_continue=True)
    ])

    try:
        output = device.execute("write memory", reply=dialog, timeout=timeout)
    except Exception as err:
        log.error("Failed to execute 'write memory'\n{err}".format(err=err))
        raise Exception(err)

    if "[OK]" in output:
        log.info("Successfully executed 'write memory'")
    else:
        raise Exception("Failed to execute 'write memory'")


def execute_install_package(device, image_dir, image, save_system_config=True,
                            install_timeout=660, reconnect_max_time=120,
                            reconnect_interval=30, _install=True, install_commit_sleep_time=None):
    """ Installs package
        Args:
            device ("obj"): Device object
            image_dir ("str"): Directory image is located in
            image ("str"): Image name
            save_system_config ("bool"): If config changed do we save it?
            install_timeout ("int"): Maximum time for install. Default 660
            reconnect_max_time ("int"): Maximum time for reconnect. Default 120
            reconnect_interval ("int"): Time between reconnect attempts. Default 30
            install_commit_sleep_time ("int"): Sleep time before install commit command
            _install ("bool"): True to install, False to uninstall.
                Not meant to be changed manually.

        Raises:
            Exception

        Returns:
            True if install succeeded else False
    """
    dialog = Dialog([
        Statement(pattern=r".*Press Quit\(q\) to exit, you may save "
                          r"configuration and re-enter the command\. "
                          r"\[y\/n\/q\]",
                  action='sendline(y)' if save_system_config else 'sendline(n)',
                  loop_continue=True,
                  continue_timer=False),
        Statement(pattern=r".*This operation may require a reload of the "
                          r"system\. Do you want to proceed\? \[y\/n\]",
                  action='sendline(y)',
                  loop_continue=True,
                  continue_timer=False),
        Statement(pattern=r"^.*RETURN to get started",
                  action='sendline()',
                  loop_continue=False,
                  continue_timer=False)
    ])

    if _install:
        cmd = """install add file {dir}{image}
        install activate file {dir}{image}""".format(
            dir=image_dir, image=image
        )
    else:
        cmd = "install deactivate file {dir}{image}".format(
            dir=image_dir, image=image
        )

    try:
        device.execute(cmd, reply=dialog, timeout=install_timeout)
        device.enable()
    except StateMachineError:
        # this will be raised after 'Return to get started' is seen
        timeout = Timeout(reconnect_max_time, reconnect_interval)
        while timeout.iterate():
            device.destroy()
            try:
                connect_device(device)
            except Exception as e:
                connection_error = str(e)
                timeout.sleep()
                continue
            break
        else:
            raise Exception("Couldn't reconnect to the device. Error: {}"\
                            .format(connection_error))

    if _install:
        cmd = "install commit"
    else:
        cmd = """install commit
        install remove file {dir}{image}""".format(
            dir=image_dir, image=image
        )
    if install_commit_sleep_time:
        time.sleep(install_commit_sleep_time)
    device.execute(cmd, timeout=install_timeout)

    try:
        out = device.parse("show install summary")
    except SchemaEmptyParserError:
        out = {}

    for location in out.get("location"):
        for pkg in out['location'][location]['pkg_state']:
            pkg = out['location'][location]['pkg_state'][pkg]
            if (_install and
                    image in pkg['filename_version'] and
                    'C' == pkg['state']):
                # the image should exist; it was just installed
                return True
            elif (not _install and
                    image in pkg['filename_version']):
                # the image should not exist; it was just uninstalled.
                return False

    return False if _install else True


def execute_uninstall_package(device, image_dir, image, save_system_config=True,
                              timeout=660, install_commit_sleep_time=None):
    """ Uninstalls package
        Args:
            device ("obj"): Device object
            image_dir ("str"): Directory image is located in
            image ("str"): Image name
            save_system_config ("bool"): If config changed do we save it?
            timeout ("int"): maximum time for install
            install_commit_sleep_time ("int"): Sleep time before install commit command

        Raises:
            Exception

        Returns:
            True if install succeeded else False
    """
    return execute_install_package(
        device,
        image_dir,
        image,
        save_system_config,
        timeout,
        _install=False,
        install_commit_sleep_time=install_commit_sleep_time)


def delete_unprotected_files(device,
                             directory,
                             protected,
                             files_to_delete=None,
                             dir_output=None,
                             allow_failure=False,
                             destination=None,
                             recursive=False,
                             stop_check=None,
                             timeout=300,
                             deadline=None):
    """Delete files that do not match the supplied protection rules.

    Args:
        device ('obj'): Device object.
        directory ('str'): Directory in which to delete files.
        protected ('list'): File names or parenthesized regular expressions
            that must not be deleted.
        files_to_delete ('list'): Optional subset of files to delete.
        dir_output ('str'): Optional captured output of the 'dir' command.
        allow_failure ('bool'): Ignore individual deletion failures.
        destination ('str'): Destination directory, such as bootflash:/.
        recursive ('bool'): Traverse unprotected subdirectories and delete
            their regular files.
        stop_check ('callable'): Called after each recursive file deletion;
            returning True stops traversal.
        timeout ('int'): Timeout for recursive directory listings and file
            deletions.
        deadline ('float'): Optional monotonic cleanup deadline.

    Returns:
        bool or None: True when traversal stops at a safety limit; otherwise
            None.
    """

    if deadline is not None and time.monotonic() >= deadline:
        return True

    protected_set = set()
    fu_device = FileUtils.from_device(device)
    directory_path = directory
    if ' ' in directory_path and not (directory_path.startswith('"') and directory_path.endswith('"')):
        directory_path = f'"{directory_path}"'
    dir_command = f'dir {directory_path}'
    # Parser lookup cannot match spaced path arguments; use captured output.
    parse_command = 'dir' if ' ' in directory else dir_command
    try:
        if (recursive or ' ' in directory) and dir_output is None:
            # Large recursive listings such as bootflash:/core/ can exceed the
            # parser-led execution timeout. Execute with the supplied timeout
            # first, then parse the collected output.
            log.debug('Listing directory "%s" with timeout %s seconds', directory, timeout)
            listing_timeout = timeout
            if deadline is not None:
                listing_timeout = _get_disk_cleanup_operation_timeout(deadline, timeout)
            dir_output = device.execute(dir_command, timeout=listing_timeout)
        parsed_dir_output = device.parse(parse_command, output=dir_output)
    except SchemaEmptyParserError:
        # A directory can disappear between reading its parent and listing it.
        # IOS-XE returns an error instead of a directory listing in that case;
        # skip only this confirmed race and continue with other entries.
        if recursive and re.search(r'No such file or directory', str(dir_output or ''), re.I):
            log.info('Directory "%s" no longer exists; skipping it', directory)
            return
        raise
    file_details = _get_directory_file_details(parsed_dir_output)

    file_details = file_details or {}
    file_set = set(file_details)

    # An unknown permission cannot establish whether an entry is a regular
    # file or directory. Protect it instead of passing it to deletefile().
    unknown_type_entries = {file_name for file_name in file_details if _get_entry_type(file_name, file_details) is None}
    if unknown_type_entries:
        log.warning('Skipping entries with unknown parsed file type: %s', ', '.join(sorted(unknown_type_entries)))
        protected_set.update(unknown_type_entries)

    if isinstance(protected, str):
        protected = [protected]
    elif not isinstance(protected, (list, set)):
        raise TypeError("'{p}' must be a list")

    for pattern in protected:
        # Preserve the existing parenthesized-regex convention.
        if pattern.startswith('(') and pattern.endswith(')'):
            regexp = re.compile(pattern)
            protected_set.update(set(filter(regexp.match, file_set)))

        # Plain file names use exact matching.
        elif pattern in file_set:
            protected_set.add(pattern)

    # Restrict deletion to the explicitly requested subset when supplied.
    if files_to_delete:
        protected_set.update(file_set - set(files_to_delete))

    unprotected_files = file_set - protected_set
    error_messages = []

    if unprotected_files:
        if files_to_delete:
            # Preserve the shared orchestrator's deterministic batch order.
            unprotected_files = [file_name for file_name in files_to_delete if file_name in unprotected_files]
        else:
            # Prefer regular files before recursive directory traversal, then
            # use size and name as deterministic tie breakers.
            unprotected_files = sorted(
                unprotected_files,
                key=lambda file_name: (
                    _is_directory_entry(file_name, file_details),
                    -_get_entry_size(file_name, file_details),
                    file_name,
                ),
            )

        log.info('The following files will be deleted:\n%s', '\n'.join(unprotected_files))
        protected_requested_files = protected_set.intersection(files_to_delete or [])
        if protected_requested_files:
            log.info(
                'The following files will not be deleted because they are '
                'protected:\n%s',
                '\n'.join(sorted(protected_requested_files)),
            )
        for file_name in unprotected_files:
            if deadline is not None and time.monotonic() >= deadline:
                return True
            if _is_directory_entry(file_name, file_details):
                if recursive:
                    # Nested directories recurse the same way, e.g.
                    # `dir bootflash:/core/`:
                    #   489707  drwx  4096  Jul 13 2026 14:07:07 +00:00  modules
                    parent_directory = destination or directory
                    child_directory = _get_child_directory(parent_directory, file_name)
                    log.info('Traversing the unprotected directory "%s"', child_directory)
                    if delete_unprotected_files(
                            device=device,
                            directory=child_directory,
                            protected=protected,
                            allow_failure=allow_failure,
                            destination=child_directory,
                            recursive=True,
                            stop_check=stop_check,
                            timeout=timeout,
                            deadline=deadline):
                        return True
                # Recursive cleanup removes directory contents but leaves the
                # directory itself intact.
                continue
            log.info('Deleting the unprotected file "%s"', file_name)
            try:
                delete_timeout = _get_disk_cleanup_operation_timeout(deadline, timeout)
                if destination:
                    fu_device.deletefile(
                        f'{destination}{file_name}',
                        timeout_seconds=delete_timeout,
                        force=True,
                        device=device,
                    )
                else:
                    fu_device.deletefile(file_name, timeout_seconds=delete_timeout, force=True, device=device)
            except Exception as error:
                if allow_failure:
                    log.info(
                        'Failed to delete file "%s" but ignoring the failure '
                        'because allow_failure=True.',
                        file_name,
                    )
                    continue

                error_messages.append(f'Failed to delete file "{file_name}" due to: {error}')
                continue
            if stop_check and stop_check():
                return True
        if error_messages:
            raise Exception('\n'.join(error_messages))
    else:
        log.info('No files will be deleted; the following files are protected:\n%s', '\n'.join(sorted(protected_set)))


def execute_card_OIR(device, card_number, switch_id = None, timeout=60):
    ''' Execute 'hw-module subslot <slot> oir power-cycle' on the device
        Args:
            device ('obj'): Device object
            card_number ('str'): Card number on which OIR has to be performed
            switch_id ('str', optional): Switch number(In case of SVL/Stack) on which OIR has to be performed. Default is None.
            timeout ('int',optional): Max time for card oir execution to complete in seconds.Defaults to 60
        Returns:
            None
        Raises:
            SubCommandFailure
    '''

    log.info("Executing 'hw-module [switch <switch_id>] subslot <slot> oir power-cycle' on the device")

    # Unicon Statement/Dialog
    dialog = Dialog([
             Statement(
             pattern=r".*Proceed with power cycle of module? [confirm]",
             action='sendline()',
             loop_continue=True,
             continue_timer=False)
             ])
    command = f'hw-module subslot {card_number} oir power-cycle'
    if switch_id:
        command = f'hw-module switch {switch_id} subslot {card_number} oir power-cycle'

    try:
        output = device.execute(
                 command,
                 reply=dialog,
                 timeout=timeout,
                 append_error_pattern=['.*Command cannot be executed.*'])
    except SubCommandFailure as err:
        log.error(f"Failed to execute {command}': {err}".format(err=err))
        raise


def execute_card_OIR_remove(device, card_number, switch_id = None, timeout=60):
    ''' Execute 'hw-module subslot <slot> oir remove' on the device
        Args:
            device ('obj'): Device object
            card_number ('str'): Card number on which OIR remove has to be performed
            switch_id ('str', optional): Switch number(In case of SVL/Stack) on which OIR remove has to be performed. Default is None.
            timeout ('int',optional): Max time for card oir removal to complete in seconds.Defaults to 60
        Returns:
            None
        Raises:
            SubCommandFailure
    '''

    log.info("Executing 'hw-module [switch <switch_id>] subslot <slot> oir remove' on the device")

    # Unicon Statement/Dialog
    dialog = Dialog([
             Statement(
             pattern=r".*Proceed with removal of module? [confirm]",
             action='sendline()',
             loop_continue=True,
             continue_timer=False)
             ])
    command = f'hw-module subslot {card_number} oir remove'
    if switch_id:
        command = f'hw-module switch {switch_id} subslot {card_number} oir remove'

    try:
        output = device.execute(
                 command,
                 reply=dialog,
                 timeout=timeout,
                 append_error_pattern=['.*Command cannot be executed.*'])
    except SubCommandFailure as err:
        log.error(f"Failed to execute {command}': {err}".format(err=err))
        raise



def execute_card_OIR_insert(device, card_number, switch_id = None, timeout=60):
    ''' Execute 'hw-module subslot <slot> oir insert' on the device
        Args:
            device ('obj'): Device object
            card_number ('str'): Card number on which OIR insert has to be performed
            switch_id ('str', optional): Switch number(In case of SVL/Stack) on which OIR insert has to be performed. Default is None.
            timeout ('int',optional): Max time for card oir insertion to complete in seconds.Defaults to 60
        Returns:
            None
        Raises:
            SubCommandFailure
    '''

    log.info("Executing 'hw-module [switch <switch_id>] subslot <slot> oir insert' on the device")

    # Unicon Statement/Dialog
    dialog = Dialog([
             Statement(
             pattern=r".*Proceed with insertion of module? [confirm]",
             action='sendline()',
             loop_continue=True,
             continue_timer=False)
             ])
    command = f'hw-module subslot {card_number} oir insert'
    if switch_id:
        command = f'hw-module switch {switch_id} subslot {card_number} oir insert'

    try:
        output = device.execute(
                 command,
                 reply=dialog,
                 timeout=timeout,
                 append_error_pattern=['.*Command cannot be executed.*'])
    except SubCommandFailure as err:
        log.error(f"Failed to execute {command}': {err}".format(err=err))
        raise


def execute_clear_platform_software_fed_active_acl_counters_hardware(device):
    """ clear platform software fed active acl counters hardware
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:
        device.execute("clear platform software fed active acl counters hardware")
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not clear counters on {device}. Error:\n{e}")


def execute_clear_platform_software_fed_switch_acl_counters_hardware(device,switch_num):
    """ clear platform software fed switch acl counters hardware
        Args:
            device ('obj'): Device object
            switch_num ('int'): Switch number to clear acl counters
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:
        device.execute("clear platform software fed switch {switch_num} acl counters hardware".format(switch_num=switch_num))
    except SubCommandFailure as e:
        raise SubCommandFailure("Could not clear counters on {device}. Error:\n{e}")

def execute_issu_install_package(device, image_dir, image, save_system_config=True,
                            install_timeout=660, reconnect_max_time=600,
                            reconnect_interval=60, append_error_pattern = ['.*FAILED.*']):
    """ Installs issu package
        Args:
            device ("obj"): Device object
            image_dir ("str"): Directory image is located in
            image ("str"): Image name
            save_system_config ("bool"): If config changed do we save it?
            install_timeout ("int"): Maximum time for install. Default 660
            reconnect_max_time ("int"): Maximum time for reconnect. Default 600
            reconnect_interval ("int"): Time between reconnect attempts. Default 60

        Raises:
            Exception

        Returns:
            True if install succeeded else False
    """

    dialog = Dialog([
        Statement(pattern=r'Press Quit\(q\) to exit, you may save configuration and re-enter the command.*\[y\/n\/q\]',
                  action='sendline(y)' if save_system_config else 'sendline(n)',
                  loop_continue=True,
                  continue_timer=False),
        Statement(pattern=r'^.*RETURN to get started.*',
                  action='sendline()',
                  loop_continue=True,
                  continue_timer=False)
        ])

    cmd = """install add file {dir}:{image} act issu commit""".format(dir=image_dir, image=image)

    try:
        device.execute(cmd, reply=dialog, timeout=install_timeout,append_error_pattern=append_error_pattern)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not execute on {device}. Error:\n{error}".format(device=device, error=e))

    time.sleep(100)
    log.info(f"Waiting for {device.hostname} to reload")

    timeout = Timeout(reconnect_max_time,reconnect_interval)
    while timeout.iterate():
        timeout.sleep()
        device.destroy()

        try:
            device.connect(learn_hostname=True)
        except Exception as e:
            connect_exception = e
            log.info("The device is not ready")
        else:
            return True

    log.info("Failed to reload", from_exception=connect_exception)
    return False

def execute_clear_platform_software_fed_switch_active_cpu_interface(device):
    """ clear platform software fed switch active cpu-interface
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:
        device.execute("clear platform software fed switch active cpu-interface")
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure("Could not clear active cpu-interface on device")

def execute_clear_platform_software_fed_switch_mode_acl_stats(device,switch_mode):
    """ clear platform software fed {switch_mode} acl stats
        Args:
            device ('obj'): Device object
            switch_mode ('str'): active|standby|switch active|switch standby
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:

        device.execute(f'clear platform software fed {switch_mode} acl stats')
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not clear counters on {device}. Error:\n{e}")

def execute_clear_ipdhcp_snooping_database_statistics(device):

    """ clear ip dhcp  snooping database statistics
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:
        device.execute('clear ip dhcp  snooping database statistics')

    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure('Could not clear ip dhcp  snooping database statistics')

def execute_switch_card_OIR(device, switch_number, slot, timeout=60):
    ''' Execute 'hw-module switch <switch_number> subslot <slot> oir power-cycle' on the device
        Args:
            device ('obj'): Device object
            switch_number('str'): Switch number on which OIR has to be performed
            slot ('str'): Slot on which OIR has to be performed
            timeout ('int',optional): Max time for card oir execution to complete in seconds.Defaults to 60
    '''

    log.debug("Executing 'hw-module switch <switch_number> subslot <slot> oir power-cycle' on the device")

    # Unicon Statement/Dialog
    dialog = Dialog([
             Statement(
             pattern=r"Proceed with power cycle of module? [confirm]",
             action='sendline()',
             loop_continue=True,
             continue_timer=False)
             ])
    command = ["hw-module switch {} subslot {} oir power-cycle".format(switch_number,slot)]

    try:
        output = device.execute(
                 command,
                 reply=dialog,
                 timeout=timeout,
                 append_error_pattern=['.*Command cannot be executed.*'])
    except Exception as err:
        log.error("Failed to execute 'hw-module switch <switch_number> subslot <slot> oir power-cycle': {err}".format(err=err))
        raise Exception(err)

    if output:
        log.debug("Successfully executed 'hw-module switch <switch_number> subslot <slot> oir power-cycle'")
    else:
        raise Exception("Failed to execute 'hw-module switch <switch_number> subslot <slot> oir power-cycle'")

def execute_clear_platform_software_fed_active_cpu_interface(device):
    """ clear platform software fed active cpu-interface
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:
        device.execute("clear platform software fed active cpu-interface")
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure("Could not clear active cpu-interface on device")

def execute_clear_platform_hardware_fed_active_qos_statistics_interface(device,intf):
    """ clear platform hardware fed active qos statistics interface
        Args:
            device ('obj'): Device object
            inft ('str'): interface name
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:
        device.execute("clear platform hardware fed active qos statistics interface {intf}".format(intf=intf))
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure("Could not clear active cpu-interface on device")


def execute_diagnostic_start_switch_module_test(device,switch_num,mod_num,include):
    """ execute diagnostic start switch 1 module 1 test all
        Args:
            device ('obj'): Device object
            switch_num ('int'): Switch number(In case of SVL/Stack) on which diagnostic has to be performed
            mod_num ('int'): Module number on which diagnostic has to be performed
            include ('str'): test name(all) on which diagnostic has to be performed
        Returns:
            None
        Raises:
            SubCommandFailure
    """


    cmd = f"diagnostic start switch {switch_num} module {mod_num} test {include}"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure(f"Could not execute diagnostic start switch {switch_num} module {mod_num} test {include} on device")


def execute_diagnostic_start_module_test(device,mod_num,include):
    """ execute diagnostic start module 1 test all
        Args:
            device ('obj'): Device object
            mod_num ('int'): Module number on which diagnostic has to be performed
            include ('str'): test name(all) on which diagnostic has to be performed
        Returns:
            None
        Raises:
            SubCommandFailure
    """


    cmd = f"diagnostic start module {mod_num} test {include}"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure(f"Could not execute diagnostic start module {mod_num} test {include} on device")

def hardware_qfp_active_statistics_drop_clear(device):
    """ execute clear harware qfp stats drop clear command
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    cmd = "show platform hardware qfp active statistics drop clear"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure(f"Could not execute cler qfp stats drop command")

def hardware_qfp_active_feature_alg_statistics_sip_clear(device):
    """ execute clear harware qfp active feature alg stats sip clear command
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    cmd = "show platform hardware qfp active feature alg statistics sip clear"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure(f"Could not execute cler qfp stats sip command")


def execute_show_platform_hardware_qfp_active_feature_alg_statistics_clear(device):
    """Clear all ALG statistics on an IOS-XE QFP.

    Executes the generic ALG clear command, which is distinct from the
    SIP-specific clear command.

    Args:
        device (obj): Connected IOS-XE device.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the device rejects or cannot execute the command.
    """
    command = "show platform hardware qfp active feature alg statistics clear"
    try:
        device.execute(command)
    except SubCommandFailure as error:
        raise SubCommandFailure(
            f"Failed to clear QFP ALG statistics on {device.name}. Error: {error}"
        ) from error

def hardware_qfp_active_ipsec_data_drop_clear(device):
    """ execute clear harware active ipsec data drop clear command
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    cmd = "show platform hardware qfp active feature ipsec data drop clear"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure(f"Could not execute active ipsec data drop clear command")


def execute_clear_parser_statistics(device):
    """ clear parser statistics
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    try:
        device.execute("clear parser statistics")
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure("Could not clear parser statistics on device")

def execute_format(device, file_sys, timeout=300, file_sys_type=None):
    """ Execute 'format <file-system>' on the device
        Args:
            device ('obj'): Device object
            timeout ('int'): Max time to for format to complete in seconds
            file_sys ('str'): File system should be formatted
            file_sys_type ('str', optinal): File system type. Ex: FAT32, ext2. Default is None
        Returns:
            None
        Raises:
            SubCommandFailure : Failed to format the file system on device
    """

    log.info("Executing 'format file-system' on the device")

    dialog = Dialog([
        Statement(pattern=r".*Format operation may take a while\. Continue\? \[confirm\]",
                  action='sendline(\r)',
                  loop_continue=True,
                  continue_timer=False),
        Statement(pattern=r".*Format operation will destroy all data in \"usbflash.*\:\"\.  Continue\? \[confirm\]",
                  action='sendline(\r)',
                  loop_continue=True,
                  continue_timer=False),
        Statement(pattern=r".*Format of usbflash.*\: complete",
                  action='sendline()',
                  loop_continue=True,
                  continue_timer=False)
    ])


    cmd = f"format {file_sys}{f' {file_sys_type}' if file_sys_type else ''}"

    try:
        device.execute(cmd, reply=dialog, timeout=timeout)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not format the file system Error:\n{error}".format(error=e

        ))

def create_dir_file_system(device, file_sys, dir_name, timeout=300):
    """ create directory in  '<file_system>' on the device
        Args:
            device ('obj'): Device object
            timeout ('int'): Max time to for format to complete in seconds
            file_sys ("str"): File system
            dir_name("str"): directory name should be created
        Returns:
            None
        Raises:
            SubCommandFailure : Failed to create directory on file system
    """

    log.info("Executing 'mkdir file-system:dir_name' on the device")

    dialog = Dialog([
        Statement(pattern=r".*Create directory filename \[.*\]\?",
                  action='sendline()',
                  loop_continue=False,
                  continue_timer=False),

    ])

    cmd = "mkdir {dir}{dr_name}".format(dir=file_sys,dr_name=dir_name)

    try:
        output = device.execute(cmd, reply=dialog, timeout=timeout)
        log.info('created directory on file system')
    except Exception as err:
        log.error("Failed to execute the command: {err}".format(err=err))
        raise Exception(err)

def rename_dir_file_system(device, file_sys, file_name, des_file_sys, des_file_name, timeout=300):
    """ Rename directory in  '<file_system>' on the device
        Args:
            device ('obj'): Device object
            timeout ('int'): Max time to for format to complete in seconds
            file_sys ("str"): File system
            file_name("str"): directory name or file name
            des_file_name("str"): directory name or file name should be renamed
        Returns:
            None
        Raises:
            SubCommandFailure : Failed to Rename directory on file system
    """

    log.info("Executing 'rename file-system:file_name file-system:des_file_name' on the device")

    dialog = Dialog([
        Statement(pattern=r".*Destination filename \[.*\]\?",
                  action='sendline()',
                  loop_continue=False,
                  continue_timer=False),

    ])
    cmd = "rename {dir}{f_name} {des_dir}{d_name}".format(dir=file_sys,f_name=file_name,des_dir=des_file_sys,d_name=des_file_name)

    try:
        output = device.execute(cmd, reply=dialog, timeout=timeout)
        log.info('Successfully renamed the file')
    except Exception as err:
        log.error("Failed to execute the command: {err}".format(err=err))
        raise Exception(err)

def show_switch_redirect(device, storage_type, file_name):
    """ storing output in a file format
        Example: show switch | redirect flash:test.txt

        Args:
            device ('obj'): Device object
            storage_type ('str'): the storage type (e.g. flash, bootflash, nvram)
            file_name ('str'): file to store the output in

        Returns:
            None

        Raises:
            SubCommandFailure

    """
    config = f"show switch | redirect {storage_type}:{file_name}"
    try:
        device.execute(config)

    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to redirect to {file_name} on the device {device.name}. Error:\n{e}")

def license_smart_sync_all(device):
    """ license smart sync all

        Args:
            device ('obj'): device to use
        Returns:
            None

        Raises:
            SubCommandFailure
    """
    try:
        device.execute("license smart sync all")
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute license smart sync all  on the device {device.name}. Error:\n{e}")

def terminal_no_monitor(device):
    """ terminal no monitor
    Args:
        device (`obj`): Device object

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd = f"terminal no monitor"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not run terminal no monitor. Error:\n{error}".format(error=e)
        )


def request_platform_software_cflow_copy(device):
    """ request platform software cflow copy
    Args:
        device (`obj`): Device object

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd = f"request platform software cflow copy"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not request platform software cflow copy. Error:\n{error}".format(error=e)
        )

def execute_install_three_step_issu_package(device, image_dir, image, save_system_config=True,
                            install_timeout=660, reconnect_max_time=200,
                            reconnect_interval=30, _install=True, install_commit_sleep_time=None,
                            append_error_pattern = ['.*FAILED.*']):
    """ Installs package
        Args:
            device ("obj"): Device object
            image_dir ("str"): Directory image is located in
            image ("str"): Image name
            save_system_config ("bool"): If config changed do we save it?
            install_timeout ("int"): Maximum time for install. Default 660
            reconnect_max_time ("int"): Maximum time for reconnect. Default 120
            reconnect_interval ("int"): Time between reconnect attempts. Default 30
            install_commit_sleep_time ("int"): Sleep time before install commit command
            _install ("bool"): True to install, False to uninstall.
                Not meant to be changed manually.
        Raises:
            Exception
        Returns:
            True if install succeeded else False
    """
    dialog = Dialog([
        Statement(pattern=r".*Press Quit\(q\) to exit, you may save "
                          r"configuration and re-enter the command\. "
                          r"\[y\/n\/q\]",
                  action='sendline(y)' if save_system_config else 'sendline(n)',
                  loop_continue=True,
                  continue_timer=False),
        Statement(pattern=r".*This operation may require a reload of the "
                          r"system\. Do you want to proceed\? \[y\/n\]",
                  action='sendline(y)',
                  loop_continue=True,
                  continue_timer=False),
        Statement(pattern=r"^.*RETURN to get started",
                  action='sendline()',
                  loop_continue=False,
                  continue_timer=False)
    ])

    if _install:
        cmd = """install add file {dir}{image}
        install activate issu""".format(
            dir=image_dir, image=image
        )

    try:
        device.execute('write mem')
        device.execute(cmd, reply=dialog, timeout=install_timeout,append_error_pattern=append_error_pattern)
        device.api.reconnect_device(max_time=600,interval=60)
        device.enable()
    except StateMachineError:
        timeout = Timeout(reconnect_max_time, reconnect_interval)
        while timeout.iterate():
            timeout.sleep()
            device.destroy()
            try:
                device.api.reconnect_device(max_time=600,interval=60)
            except Exception as e:
                connection_error = str(e)
                continue
            break
        else:
            raise Exception("Couldn't reconnect to the device. Error: {}"\
                            .format(connection_error))

    if _install:
        cmd = "install commit"

    try:
        output = device.execute(cmd, timeout=install_timeout)
    except Exception as e:
        log.error(f"Error while executing {cmd} on {device.name}: {e}")

    match = re.search(r"FAILED:*", output)
    result = 'failed' if match else 'successful'
    log.info(f"install three shot operation {result} on {device.name}")
    return output if not match else match

def execute_stack_power(device, switch_number, port_number, mode ):
    """ Enable stack-power stack
        Example : stack-power switch 1 port 1 enable

        Args:
            device ('obj'): device to use
			switch_number('int') : Switch number range <1-16>
            port_number	('int') : port number range <1-2>
            mode ('str') : enable/disable option
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    log.info(f"enable stack-power stack on {device.name}")
    config = f'stack-power switch {switch_number} port {port_number} {mode}'
    try:
        device.execute(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to enable stack-power on device {device.name}. Error:\n{e}")

def execute_diagnostic_start_switch_test(device, switch_number, test_id=None, test_name=None):
    """ execute diagnostic start switch 1 test
        Args:
            device ('obj'): Device object
            test_id ('str'): Test ID list (e.g. 1,3-6) or Test Name or minimal  or complete
              Interface port number WORD    Port number list (e.g. 2,4-7)
            switch_number ('int'): Switch number on which diagnostic has to be performed
            test_name ('str'): Word , test name

        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f"diagnostic start switch {switch_number} test "

    if test_name in ("non-disruptive", "per-port", "basic"):
        cmd += f"{test_name} port {test_id} "
    else:
        cmd += f"{test_id}"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        log.error(e)
        raise SubCommandFailure(
            f"Could not execute diagnostic start switch {switch_number} test {test_name} on device. Error:\n{e}")

def execute_install_label(device, id = None ,label_name = None, description_name = None, word = ""):
    """
    Performs install state on device
    Args:
            device ('obj'): device to use
            id('int' optional) : id range <1-4294967295>
            label_name  ('str' optional) : Add a label name to specified install point
            description_name ('str', optional) : Add a description to specified install point
            word ('str') : any name can give <Max character 32>
    Returns:
        None
    Raises:
        SubCommandFailure
    """
    log.info(f'install label {id} {label_name} {word} on {device.name}')
    if label_name:
       config = f'install label {id} label-name {label_name} {word}'
    else:
        config = f'install label {id} description {description_name} {word}'
    try:
        device.execute(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to install label {id} {label_name} {word} on {device.name}. Error:\n{e}")

def execute_config_confirm(device):
    """ execute config confirm
        Args:
            device ('obj'): device to use
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    try:
        device.execute("config confirm")

    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not execute config confirm. Error:\n{e}"
        )

def execute_device_dir_path(device, path):
    """ Execute device total bytes for local file
        Example: dir flash: | include bytes total | include
        Args:
            device ('obj'): Device object
            path ('str'): specifying path for flash:, flash-1:, flash2:/crashinfo:, crashinfo-1: , crashinfo2:
        Returns:
            output
        Raises:
            SubCommandFailure
    """
    try:
        output = device.execute(
            "dir {path} | include bytes total | include".format(path=path)
            )
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not execute dir {path} on device. Error:\n{e}"
            )

def execute_archive_config(device):
    """ execute archive config in switch
        Args:
            device ('obj'): Device object
        Returns:
            Execution output
        Raises:
            SubCommandFailure
    """
    cmd = f'archive config'
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to do archive config on device {device}. Error:\n{e}"
            )

def execute_switch_clear_stack_mode(device):
    """ Execute clear stack-mode for a switch
        Example: switch clear stack-mode
        Args:
            device ('obj'): device to use
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    log.info("Executing 'switch clear stack-mode' on the device")
    dialog = Dialog(
        [
            Statement(
                pattern=r".*Do you wish to continue\?\s*\[y\/n\]\? \[yes\]:",
                action='sendline(y)',
                loop_continue=False,
                continue_timer=False
            )
        ]
    )
    cmd = f'switch clear stack-mode'
    try:
        device.execute(cmd, reply=dialog)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to clear the stack-mode on device {device.name}. Error:\n{e}'
        )

def execute_switch_role(device, switch_number, mode):
    """ Execute switch <switch_number> role <mode> for a switch
        Example: switch 2 role active
        Args:
            device ('obj'): device to use
            switch_number ('int'): switch number (Range: 1-16)
            mode ('str'): set the new switch to Active or Standby mode
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    log.info(f"Executing 'switch {switch_number} role {mode}' on the device")
    dialog = Dialog(
        [
            Statement(
                pattern=r".*Do you want to continue\?\s*\[y\/n\]\? \[yes\]:.*",
                action='sendline(y)',
                loop_continue=True,
                continue_timer=False
            )
        ]
    )
    cmd = f'switch {switch_number} role {mode}'
    try:
        device.execute(cmd, reply=dialog)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to change the switch {switch_number} mode to {mode} on {device.name}. Error:\n{e}'
        )

def uninstall_appliance_package(device, name):
    """ uninstall appliance package

        Args:
            device (`obj`): Device object
            name(`str`): appliance package name
        Return:
            None
        Raise:
            SubCommandFailure: Failed to uninstall appliance package
    """

    try:
        device.execute("virtual-service uninstall name {name}".format(name=name))
    except SubCommandFailure as e:
        raise SubCommandFailure(
            'Could not uninstall appliance package, Error: {error}'.format(error=e)
        )


def execute_request_platform_software_package_install_switch_rollback_auto_copy(device, switch='all'):
    """ Execute request platform software package install switch rollback on-reboot auto-copy
        Args:
            device ('obj'): Device object
            switch('str', optional): Switch id, or 'all' for all switches
        Returns:
            Execution output
        Raises:
            SubCommandFailure
    """
    cmd = f'request platform software package install switch {switch} rollback on-reboot auto-copy'
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to request platform software package install switch rollback on-reboot auto-copy on device {device}. Error:\n{e}"
            )


def request_platform_software_process_core(device, process_type, processor_slot, switch_type=None, chassis_type=None):
    """ Perform request platform software process core
        Args:
            device ('obj'): Device object
            process_type ('str'): Proess type. ex: ios, host-manager.
            processor_slot ('str'): Processor slot.
            switch_type ('str'): Switch type or number. ex: active, standby, 0.
            chassis_type ('str'): Chassis type or number. ex: active, standby, 0.
        Returns:
            Command output
        Raises:
            SubCommandFailure
    """

    cmd = f'request platform software process core {process_type} '
    if switch_type:
        cmd += f'switch {switch_type} '

    if chassis_type:
        cmd += f'chassis {chassis_type} '

    cmd += f'{processor_slot}'

    try:

        output = device.execute(cmd)
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to perform request platform software process core on the device. Error:\n{e}")

def execute_clear_redundancy_history(device):
    """ clear redundancy history
    Args:
        device ('obj'): Device object
    Returns:
        None
    Raises:
        SubCommandFailure
    """
    try:
        device.execute('clear redundancy history')
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not execute clear redundancy history on {device}. Error:\n{error}"
                .format(device=device, error=e)
        )

def execute_set_platform_hardware_fed_qos(device, mode, qos_type, interface, switch=None, oq_id=None, counter_set=None):
    """ Execute Fed qos interface on device
        Args:
            device ('obj'): Device object
            mode('str'): Switch mode. Ex: active, standby, 3
            qos_type('str'): multicast or port-mirror
            interface('str'): interface number
            switch('str', optional): Configure when switch is stack. Default is None
            oq_id('str', optional): multicast oq id. Default is None
            counter_set('str', optional): attach or detach counter set. Default is None
        Return:
            None
        Raise:
            SubCommandFailure: Failed to execute Fed qos interface on device
    """

    cmd = f'set platform hardware fed'
    if switch:
        cmd += f' switch {mode} qos {qos_type} interface {interface}'
    else:
        cmd += f' {mode} qos {qos_type} interface {interface}'
    if oq_id:
        cmd += f' oq_id {oq_id}{f" {counter_set}" if counter_set else ""}'

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not execute Fed qos interface on device, Error: {e}')


def execute_reload_fast(device, fast_type=None, username=None, password=None, prompt_wait_time=10, timeout=600):
    """ Execute Halt and perform a cold restart for XFSU device

    Args:
        device ('obj'): device to use
        fast_type ('fast_type', Optional): type can be "enhanced" or none based on version
        username ('username', Optional): Console username
        password ('password', Optional): Console Password
        timeout ('int, optional'): Timeout value (Default value - 600s)
        prompt_wait_time ('int, optional'): Time to wait before sending the prompt(Default value - 10s)
    Returns:
        True if reload fast is successful
    Raises:
        SubCommandFailure: Failed to execute Halt and perform a cold restart for XFSU device
    """
    log.debug(f"Performing Reload Fast on {device.name}")

    def slow_sendline(spawn):
        time.sleep(prompt_wait_time)
        spawn.sendline('')

    def send_password(spawn):
        time.sleep(prompt_wait_time)
        spawn.sendline(password)

    def send_username(spawn):
        time.sleep(prompt_wait_time)
        spawn.sendline(username)

    dialog = Dialog([
        Statement(pattern=r'.*\[y\/n\/q\]',
                  action='sendline(y)', loop_continue=True, continue_timer=True),
        Statement(pattern=r'Press RETURN to get started',
                  action=slow_sendline,
                  loop_continue=True, continue_timer=True),
        Statement(pattern=r'Username\:',
                  action=send_username,
                  loop_continue=True, continue_timer=True),
        Statement(pattern=r'Password\:',
                  action=send_password,
                  loop_continue=True, continue_timer=False),
        Statement(pattern=r'%s\>' % device.name,
                  action="sendline(enable)",
                  loop_continue=True, continue_timer=True)])

    cmd = "reload fast"
    if fast_type:
        cmd += f" {fast_type}"

    try:
        device.execute(cmd, reply=dialog, timeout=timeout, append_error_pattern=[r'.*FAILED\:.*'])
        log.debug(f"Reload Fast successfully executed")
        return True

    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute and perform a reload fast for XFSU device {device}. Error:\n{e}")

def config_smart_save_license_usage(device, day, file_name):
    """ configure smart save license usage
        Args:
            device (`obj`): Device object
            day ('str'): Last days of usage
            file_name ('str'): Save usage reports to file
        Returns:
            None
        Raise:
            SubCommandFailure: Failed to configure smart save license usage
    """
    log.debug("configure smart save license usage")

    cmd = f"license smart save usage day {day} file {file_name}"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure smart save license usage. Error:\n{e}")

def config_smart_authorisation_request(device, feature_name, parameter):
    """ configure smart authorisation request
        Args:
            device ('obj'): Device object
            feature_name ('str'): Feature name
            parameter ('str'): all{Get auth code for all device in HA config} or
                local {Get auth code for all device in local device}

        Returns:
            None
        Raise:
            SubCommandFailure: Failed to configure smart authorisation request
    """
    log.debug("configure smart authorisation request")

    cmd = f"license smart authorization request add {feature_name} {parameter}"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure smart authorisation request. Error:\n{e}")


def execute_dir_file_system(device, file_system, sub_directory=None, timeout=120):
    """ Execute dir file_system
        Example: dir flash:
        Args:
            device ('obj'): Device object
            file_system ('str'): specifying filesystems such as bootflash:,usb:, flash:, flash-1:, flash2:/crashinfo:, crashinfo-1: , crashinfo2:
            sub_directory('str'): specifying the subdirectory inside the filesystem
            timeout ('int'): Max time to print dir output
        Returns:
            output
        Raises:
            SubCommandFailure
    """
    try:
        if sub_directory :
            output = device.execute(f"dir {file_system}/{sub_directory}",timeout=timeout)
        else:
            output = device.execute(f"dir {file_system}",timeout=timeout)

        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not execute dir {file_system} on device. Error:\n{e}"
            )


def execute_archive_tar(device, tar_filename, operation_type, src_filesystem, src_filepath=None, dest_filesystem=None, dest_filepath=None, timeout=120):
    """ Execute archive tar
        Example: archive tar /create usb0:usb_files.tar bootflash:/tracelogs
                 archive tar /xtract usb0:usb_files.tar usb0:new-tar-files
        Args:
            device ('obj'): Device object
            dest_filesystem ('str'): specifying filesystems such as bootflash:,usb:, tftp:
            tar_filename('str'): tar filename
            operation_type('str'): Option can be xtract, table, create
            src_filesystem ('str'): specifying filesystems such as bootflash:,usb:, tftp:
            src_filepath ('str',optional): specifying files path which need to be archived,Default is None
            dest_filepath ('str',optional): specifying destination path of tar file,Default is None
            timeout ('int',optional): Max time for completion of cli execution,Default is 120 seconds
        Returns:
            output
        Raises:
            SubCommandFailure
    """
    if operation_type not in ('create', 'xtract', 'table') :
        raise ValueError('Operation type must be "xtract", "table" or "create"')

    cmd = f"archive tar /{operation_type} "
    dest = f" {dest_filesystem}"
    if dest_filepath:
        dest += f"{dest_filepath}/"
    src = f" {src_filesystem}"
    if src_filepath:
        src += f"{src_filepath}/"
    if operation_type == 'create':
        cmd +=  f"{dest}{tar_filename} {src}"
    elif operation_type == 'xtract':
        cmd += f"{src}{tar_filename} {dest}"
    elif operation_type == 'table':
        cmd += f"{src}{tar_filename}"

    try:
        output = device.execute(cmd, timeout=timeout)
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not execute archive tar on device. Error:\n{e}"
            )


def clear_ip_mfib_counters(device):
    """ clear ip mfib counters
        Args:
            device (`obj`): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    log.debug(f"Clear ip mfib counters on {device}")

    try:
        device.execute('clear ip mfib counters')
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not clear ip mfib counters on {device}. Error:\n{e}"
        )


def execute_switch_card_OIR_power_force(device, card_slot, subslot):
    """ execute oir power force
    Args:
        device ('obj'): Device object
        card_slot('str'): card slot number
        subslot('str'): subslot number
    Return:
        None
    Raise:
        SubCommandFailure
    """
    log.info(f"Executing hw-module subslot {card_slot}/{subslot} oir power force")

    cmd=f"hw-module subslot {card_slot}/{subslot} oir power force"

    try:
        device.execute(cmd)

    except SubCommandFailure as e:

        raise SubCommandFailure(f"Could not execute hw-module subslot {card_slot}/{subslot} oir power force. Error:\n{e}")


def request_platform_software_package_expand(device, file_system, test_image, sub_directory=None,timeout=240):
    """ Perform request platform software package expand file {file_system}/{sub_directory}/{test_image}
        Perform request platform software package expand file {file_system}/{test_image}
        Args:
            device ('obj'): Device object
            file_system ('str'): bootflash: , harddisk: , usb0:
            test_image ('str'): image_name
            sub_directory ('str',optional):  subdirectory inside the filesystem where the test image is present,Default is None
            timeout ('int'): Max time
        Returns:
                None
        Raises:
                SubCommandFailure
    """

    try:
        if sub_directory:
            cmd = f'request platform software package expand file {file_system}/{sub_directory}/{test_image}'

        else :
            cmd = f'request platform software package expand file {file_system}/{test_image}'

        device.execute(cmd,timeout=timeout)

    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to perform request platform software package expand on the device. Error:\n{e}")


def execute_clear_ipv6_mld_group(device, interface=None):
    """ clear ipv6 mld group
        Args:
            device (`obj`)           : Device object
            interface('str',optional): Interface name
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    log.debug(f"Clear ipv6 mld group on {device}")

    cmd = "clear ipv6 mld group"
    if interface:
        cmd += f" {interface}"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not clear ipv6 mld group on {device}. Error:\n{e}")


def execute_clear_ip_igmp_group(device, interface=None):
    """ clear ipv6 mld group
        Args:
            device (`obj`)           : Device object
            interface('str',optional): Interface name
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    log.debug(f"clear ip igmp group on {device}")
    cmd = "clear ip igmp group"
    if interface:
        cmd += f" {interface}"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not clear ip igmp group on {device}. Error:\n{e}")

def execute_more_file(device, filepath, regex):
    """ Executes more file <filepath> | inc <regex>
        Example : more bootflash:test.txt | inc ucode
        Args:
            device ('obj'): device to use
            filepath ('str'): path to the file, including the filename (eg. bootflash:test.txt)
            regex ('str',optional): regular expression for the inc (eg. ucode)
        Returns:
            output
        Raises:
            SubCommandFailure
    """
    log.debug(f'Executing more {filepath} | i {regex} on {device.name}')
    cmd = f'more {filepath}'
    if regex:
        cmd += f' | i {regex}'
    try:
        output = device.execute(cmd)
        return output

    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to execute more {filepath} | count {regex} on device {device.name}. Error:\n{e}'
        )

def execute_platform_virtualization(device, slot_type, slot_status):
    """ Executes set platform hardware rom-monitor virtualization <slot_type> <slot_status>
        Example : set platform hardware rom-monitor virtualization rp active
        Args:
            device ('obj'): device to use
            slot_type ('str'): slot type options F0,F1,FP,R0,R1,RP
            slot_status ('str', optional): options can be active,standby. Applicable only for slot types RP and FP.
        Returns:
            output
        Raises:
            SubCommandFailure
    """
    log.debug(f'Executing set platform hardware rom-monitor virtualization {slot_type} {slot_status} on {device.name}')
    cmd = f'set platform hardware rom-monitor virtualization {slot_type}'

    if slot_status:
        cmd += f' {slot_status}'

    try:
        output = device.execute(cmd)
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to execute set platform hardware rom-monitor virtualization {slot_type} {slot_status} on device {device.name}. Error:\n{e}'
        )

def clear_ip_pim_rp_mapping(device):
    """ clear ip pim rp-mapping
        Args:
            device (`obj`): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    log.debug(f"Clear ip pim rp-mapping on {device}")

    try:
        device.execute('clear ip pim rp-mapping')

    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not clear ip pim rp-mapping on {device}. Error:\n{e}")


def execute_event_manager_run_with_reload(device,username,password,
                                            embedded_event_name="RELOAD",sleep_time=10):
    """ Execute event manager with Embedded Event Manager policy name
        Args:
            device ('obj'): device to use
            embedded_event_name ('str'): Embedded Event Manager policy name
            username ('str'): username
            password ('str'): password
            sleep_time : sleep time
        Returns:
            True if reload successful else False
        Raises:
            SubCommandFailure
    """
    def slow_sendline(spawn):
        time.sleep(sleep_time)
        spawn.sendline()

    def send_password(spawn):
        time.sleep(sleep_time)
        spawn.sendline(password)

    def send_username(spawn):
        time.sleep(sleep_time)
        spawn.sendline(username)

    dialog = Dialog ([
             Statement(pattern=r'.*\[y\/n\/q\]',
                               action='sendline(y)', loop_continue=True, continue_timer=True),

             Statement(pattern=r'.*Press RETURN to get started.*',
                               action= slow_sendline,
                               loop_continue=True, continue_timer=True),
             Statement(pattern=r'Username\:',
                               action= send_username,
                               loop_continue=True, continue_timer=True),
             Statement(pattern=r'Password\:',
                               action= send_password,
                               loop_continue=True, continue_timer=False),
             Statement(pattern=r'%s\>' % device.name,
                               action= "sendline(enable)",
                               loop_continue=True, continue_timer=True),
             Statement(pattern=r'Password\:',
                               action= send_password,
                               loop_continue=True, continue_timer=False),
             Statement(pattern=r'%s\#' % device.name,
                               action= None,
                               loop_continue=False, continue_timer=False)])

    cmd = f'event manager run {embedded_event_name}'
    try:
        output = device.execute(cmd, reply=dialog)
    except Exception as err:
        log.error("Failed to execute the command: {err}".format(err=err))

    if 'FAILED:' in output:
        log.debug(f"Reload is failed on {device.name}")
        return False
    log.debug(f"Reload is successful on {device.name}")
    return True

def request_platform_software_trace_rotate_all(device):
    """ Request platform software trace rotate all
    Args:
        device (`obj`): Device object

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd = f"request platform software trace rotate all"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not perform request platform software rotate all {device}. Error:\n{e}")

def platform_software_fed_switch_phy_options(device, mode, lpn, phy_info, read_mode, phy_mode, phy_side, phy_device_id, phy_page_number, phy_register_address):
    """
    Execute 'test platform software fed switch' command with the specified parameters.

    Args:
        device (obj): Device object
        mode(str) : 'active'
        lpn (int): Local Port Number value (1-96)
        phy_info (int): Phy mode (0-1)
        read_mode (str): read,write,dump
        phy_mode(int) : <0-1> 0/1 - Mode - Mdio clause 22/45
        phy_side (int): Phy line/system side (0-1)
        phy_device_id (int): Phy device_id (0-255)
        phy_page_number (int): Phy page number (0-65535)
        phy_register_address (int): Phy register address (0-65535)

    Returns:
        str: Output of the command
    Raises:
        SubCommandFailure: Failed executing the command
    """

    cmd = f"test platform software fed switch {mode} xcvr lpn {lpn} {phy_info} {read_mode} {phy_mode} {phy_side} {phy_device_id} {phy_page_number} {phy_register_address}"

    try:
        return device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute command. Error:\n{e}")

def test_platform_software_usb_fake_insert_remove(device, switch_num, usbflash, action):
    """
    Execute 'test platform software usb slot <switch_num> <usbflash> <action>' command on the device.

    Args:
        device (obj): Device object
        switch_num (int): Slot or switch number
        usbflash (str): USB flash identifier ('usbflash1' or 'usbflash2')
        action (str): Action to perform ('fake-insert' or 'fake-remove')

    Returns:
        str: Output of the command
    """
    command = f"test platform software usb slot {switch_num} {usbflash} {action}"

    try:
        device.execute(command)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to perform fake insert/remove. Error:\n{e}")

def test_platform_software_fru_fake_insert_remove(device, switch_num, action):
    """
    Execute 'test platform software fed switch {switch_num} fru {action}' command on the device.

    Args:
        device (obj): Device object
        switch_num (int): Slot or switch number
        action (str): Action to perform ('fake-insert' or 'fake-remove')

    Returns:
        str: Output of the command
    """
    log.debug(f"Perform fake insert/remove for fru on {device}")

    command = f"test platform software fed switch {switch_num} fru {action}"

    try:
        device.execute(command)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to perform fake insert/remove for fru. Error:\n{e}")


def platform_hardware_fed_switch_phy_debug(device, mode, port_num, debug_command_options):
    """Execute a PHY debug command on the specified switch and port
    Args:
        device ('obj'): Device to use
        mode ('str'): Mode identifier (e.g., 'active')
        port_num ('int'): Port number
        debug_command_options ('str'): Debug command to execute
    Returns:
        None
    Raises:
        SubCommandFailure
    """

    cmd = f"test platform hardware fed switch {mode} port {port_num} phy phy-debug Debug_Command {debug_command_options}"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute PHY debug command. Error:\n{e}")

def execute_diagnostic_start_switch_port(device, switch_number, test_id, port_num):
    """ execute diagnostic start switch 1 test
        Args:
            device ('obj'): Device object
            test_id ('str'): Test ID list (e.g. 1,3-6) or Test Name or minimal  or complete
              Interface port number WORD    Port number list (e.g. 2,4-7)
            switch_number ('int'): Switch number on which diagnostic has to be performed
            port ('str'): word (e.g. 1-8 or all)
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    if test_id and port_num:
        cmd = f"diagnostic start switch {switch_number} test {test_id} port {port_num}"
    else:
        raise ValueError("Both test_id and port_num must be provided.")
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(

        f"Could not execute diagnostic start switch {switch_number} test {test_id} on device. Error:\n{e}")

def request_platform_hardware_pfu(device, mode, route_processor, slot, action):
    """ request  platform  hardware  pfu  switch  1  R0 set-power-slot 0 on
        Args:
            device (obj): Device object
            mode (str): The switch number or mode. Specify as a number (e.g., '1', '2') or as a mode such as 'active' or 'standby' to identify the target switch.
            route_processor (str): The route processor unit for the switch, such as 'R0' or 'RP'. This typically identifies the control processor for the specified switch.
            slot (int): The slot number for the hardware component or module where the power will be set. Use '0' or a relevant slot number, depending on the switch type or configuration.
            action ('str'): off/on
        Returns:
            Command output
        Raises:
            SubCommandFailure
    """

    cmd = f'request platform hardware pfu switch {mode} {route_processor} set-power-slot {slot} {action}'

    try:
        output = device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to perform powerslot  off/on Error:\n{e}")

def request_platform_software_trace_archive(device, timeout=300):
    ''' Request platform software trace archive

        Args:
            device ('obj'): Device object
            timeout ('int'): Max time to wait for command to complete (in seconds)

        Returns:
            None

        Raises:
            Exception: If command fails
    '''
    cmd = "request platform software trace archive"

    try:
        device.execute(cmd, timeout=timeout)
    except Exception as e:
        raise Exception(f"Failed to execute '{cmd}' on '{device.name}'\n{str(e)}")
    else:
        log.info(f"Successfully executed '{cmd}' on device {device.name}")


def execute_issu_set_rollback_timer(device, timer=0):
    """
    Performs issu set rollback-timer on device
    Args:
        device ('obj'): Device object
		timer:	<0-7200>  Rollback timer in <seconds> format or hh:mm:ss  Rollback timer in hh:mm:ss format
    Returns:
        None
    Raises:
        SubCommandFailure
    """

    try:
        output = device.configure(f"issu set rollback-timer {timer}")
    except SubCommandFailure:
        raise SubCommandFailure("Rollback timer should be in <seconds> format (0-7200) or hh:mm:ss format")

def execute_diagnostic_start_module_port(device, module_number, test_id, port_num):
    """ execute diagnostic start module test
        Args:
            device ('obj'): Device object
            module_number ('int'): Module number on which diagnostic has to be performed 
            test_id ('str'): Test ID list (e.g. 1,3-6) or Test Name or minimal or complete
            port_num ('str'): word (e.g. 1-8 or all)
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    cmd = f"diagnostic start module {module_number} test {test_id} port {port_num}"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not execute diagnostic start module {module_number} test {test_id} port {port_num} on device. Error:\n{e}")

def execute_show_clear_sip_l7_alg_statistics(device):
    """execute 'show platform hardware qfp active feature alg statistics sip l7data clear*' on device
       Args:
            device('obj'): device object
       Returns:
            None
       Raises:
            SubCommandFailure
    """
    try:
        device.execute("show platform hardware qfp active feature alg statistics sip l7data clear")
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to execute show platform hardware qfp active feature alg statistics sip l7data clear\n{e}'
        )

def execute_hardware_qfp_active_feature_nat_datapath_pap_laddrpergaddr(device):
    """execute 'show platform hardware qfp active feature nat datapath pap laddrpergaddr' on device
       Args:
            device('obj'): device object
       Returns:
            None
       Raises:
            SubCommandFailure
    """
    try:
        device.execute("show platform hardware qfp active feature nat datapath pap laddrpergaddr")
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to execute show platform hardware qfp active feature nat datapath pap laddrpergaddr on device. Error: {e}'
        )

def execute_test_platform_software_process_exit_forwarding_manager(device, processor, state):
    """
    Execute 'test platform software process exit forwarding-manager <RP/FP> <active/standby>' command on the device.

    Args:
        device (obj): Device object
        processor (str): Route processor/Embedded-Service-Processor identifier,  (e.g., 'RP' or 'FP')
        state (str): processor state instance ('active' or 'standby')

    Returns:
        None
        
    Raises:
        SubCommandFailure: Failed to execute the command
    """
    log.info(f"Executing test platform software process exit forwarding-manager {processor} {state} on {device}")

    command = f"test platform software process exit forwarding-manager {processor} {state}"

    try:
        device.execute(command)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute test platform software process exit forwarding-manager. Error:\n{e}")

def execute_platform_hardware_chassis_fantray_oir(device, fantray_number, action, timeout=60):
    """ Execute 'test platform hardware chassis fantray <fantray_number> oir <action>' on the device

    Args:
        device ('obj'): Device object
        fantray_number ('int', optional): Fantray number (default: 1)
        action ('str', optional): OIR action, e.g. 'remove', 'insert' (default: 'remove')
        timeout ('int', optional): Max time for command execution (default: 60)

    Returns:
        None

    Raises:
        SubCommandFailure
    """
    cmd = f"test platform hardware chassis fantray {fantray_number} oir {action}"
    try:
        device.execute(cmd, timeout=timeout)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute '{cmd}' on device {device.name}. Error:\n{e}"
        )

def execute_show_policy_firewall_config_platform(device, filter_option=None):
    """Execute 'show policy-firewall config platform' on device
       Args:
            device('obj'): device object
            filter_option('str', optional): Filter option to append to the command.
                                          Examples: 'include <pattern>', 'exclude <pattern>', 
                                          'begin <pattern>', 'section <pattern>'
       Returns:
            str: Command output
       Raises:
            SubCommandFailure
    """
    cmd = "show policy-firewall config platform"

    # Add filter option if provided
    if filter_option:
        cmd = f"{cmd} | {filter_option}"

    try:
        output = device.execute(cmd)
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to execute {cmd} on device. Error: {e}'
        )

def execute_test_voice_port_detector_ring_trip(device, port, action):
    """execute 'test voice port {port} detector ring-trip {action}' on device
       Args:
            device('obj'): device object
            port ('str'): port number Ex: 1/0/0
            action ('str'): on/off/disable
       Returns:
            None
       Raises:
            SubCommandFailure
    """
    cmd = f"test voice port {port} detector ring-trip {action}"
    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute {cmd} on device. Error:\n{e}"
        )

def execute_show_platform_hardware_qfp_active_feature_td_datapath_statistics_clear(device):
    """Execute 'show platform hardware qfp active feature td datapath statistics clear' on device
       Args:
            device('obj'): device object
       Returns:
            None
       Raises:
            SubCommandFailure
    """
    cmd = "show platform hardware qfp active feature td datapath statistics clear"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Failed to execute {cmd} on device. Error: {e}'
        )

def execute_show_platform_hardware_qfp_active_feature_nat_datapath_bind(device):
    """Execute 'show platform hardware qfp active feature nat datapath bind' on device
       Args:
            device ('obj'): Device object
       Returns:
            str: Command output
       Raises:
            SubCommandFailure
    """
    cmd = "show platform hardware qfp active feature nat datapath bind"
    try:
        output = device.execute(cmd)
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute {cmd} on device. Error:\n{e}"
        )


def execute_test_platform_hardware_led_switch(device, switch_type, switch_num, led_state):
    """ execute test platform hardware led switch <switch_num> mode <mode>
        Args:
            device ('obj'): Device object
            switch_type ('int/str'): Switch type(e.g., 'active', 'standby', or switch number)
            switch_num ('int'): Switch number
            led_state ('int'): led state (1: GREEN, 2: FLASH_GREEN, 3: AMBER, 4: FLASH_AMBER, 5: RED, 
            6: FLASH_RED, 7: ALT_GREEN_RED, 8: BLACK)
        Returns:
            None
        Raises:
            SubCommandFailure: Failed to execute the command
    """

    cmd = f'test platform hardware led switch {switch_type} {switch_num} {led_state}'

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute command '{cmd}' on device. Error:\n{e}")

def execute_test_pppoe(device, initiator_sessions, responder_sessions, interface, timeout=60):
    """ Execute test pppoe command
        Args:
            device (`obj`): Device object
            initiator_sessions (`str`): Number of initiator sessions
            responder_sessions (`str`): Number of responder sessions
            interface (`str`): Interface name (e.g., GigabitEthernet0/0/3)
            timeout (`int`, optional): Max time in seconds allowed for command execution.
                Defaults to 60.
        Returns:
            Command output
        Raises:
            SubCommandFailure
    """
    log.debug(f"Executing test pppoe {initiator_sessions} {responder_sessions} {interface} on {device}")

    cmd = f"test pppoe {initiator_sessions} {responder_sessions} {interface}"

    try:
        return device.execute(cmd, timeout=timeout)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not execute test pppoe command on {device}. Error:\n{e}')

def hardware_sublot_module_interface_statistics(device, subslot, interface):
    """ execute harware subslot module interface statistics command
        Args:
            device ('obj'): Device object
            subslot('str'): subslot
            interface('str'): interface
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    cmd = f"show platform hardware subslot {subslot} module interface {interface} statistics"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute '{cmd}' on device {device}. Error:\n{e}")


def hardware_qfp_active_datapath_infrastructure_sw_cio(device):
    """ execute harware qfp active datapath infrastructure sw cio command
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    cmd = "show platform hardware qfp active datapath infrastructure sw-cio"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute '{cmd}' on device {device}. Error:\n{e}")


def hardware_qfp_active_datapath_utilization(device):
    """ execute harware qfp active datapath utilization command
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    cmd = "show platform hardware qfp active datapath utilization"

    try:
        device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute '{cmd}' on device {device}. Error:\n{e}")


def execute_setup(device, enable_secret, enable_password, 
                  vty_password, custom_dialog=None, timeout=600):
    """ execute setup command
        Args:
            device ('obj'): Device object
            enable_secret('str'): Enable secret
            enable_password('str'): Enable password
            vty_password('str'): Vty password
            custom_dialog('Dialog', Optional): dialog overrides the execute service dialog, default: None
            timeout(`int`, Optional): timeout value for setup command execution, default: 600 seconds
        Returns:
            None
        Raises:
            SubCommandFailure
    """

    dialog_pattern_list = [
            Statement(pattern=r'Continue with configuration dialog.*\[yes/no\]:',
                      action='sendline(yes)', loop_continue=True),
            Statement(pattern=r'Would you like to enter basic management setup.*\[yes/no\]:',
                      action='sendline(no)', loop_continue=True),
            Statement(pattern=r'First, would you like to see the current interface summary.*\[yes\]:',
                      action='sendline(no)', loop_continue=True),
            Statement(pattern=r'.*Enter host name.*:',
                      action='sendline()', loop_continue=True),
            Statement(pattern=r'.*Enter enable secret.*:',
                      action=f'sendline({enable_secret})', loop_continue=True),
            Statement(pattern=r'.*Confirm enable secret.*:',
                      action=f'sendline({enable_secret})', loop_continue=True),
            Statement(pattern=r'Enter enable password.*:',
                      action=f'sendline({enable_password})', loop_continue=True),
            Statement(pattern=r'Enter virtual terminal password.*:',
                      action=f'sendline({vty_password})', loop_continue=True),
            Statement(pattern=r'Setup account for accessing HTTP server\?',
                      action='sendline(no)', loop_continue=True),
            Statement(pattern=r'Username|Password',
                      action='sendline()', loop_continue=True),
            Statement(pattern=r'Configure .*\?',
                      action='sendline(no)', loop_continue=True),
            Statement(pattern=r'Enter your selection.*',
                      action='sendline(2)', loop_continue=False),
            Statement(pattern=r'Would you like to go through AutoSecure configuration.*',
                      action='sendline(no)', loop_continue=True),
            Statement(pattern=r'Do you want to configure .*',
                      action='sendline(no)', loop_continue=True)
        ]

    dialog = Dialog(dialog_pattern_list)

    service_dialog = dialog if custom_dialog is None else custom_dialog

    try:
        device.execute("setup", service_dialog=service_dialog, prompt_recovery=True, timeout=timeout)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to execute setup on device {device}. Error:\n{e}")

def execute_ingress_ping_sweep(
    device,
    destination_ip,
    ingress_interface,
    sweep_min,
    sweep_max,
    sweep_interval,
    repeat_count,
    datagram_size,
    dscp,
    timeout,
    ping_timeout_secs,
    type_of_service,
    validate_reply=False,
    set_df_bit=False,
    data_pattern=None
):
    """
    Execute extended ping with ingress interface and packet size sweep
    Args:
        device (obj): Device object (required)
        destination_ip (str): Target IP address to ping (required)
        ingress_interface (str): Ingress interface name (required)
        sweep_min (int): Minimum sweep size in bytes (required)
        sweep_max (int): Maximum sweep size in bytes (required)
        sweep_interval (int): Sweep interval in bytes (required)
        repeat_count (int): Number of pings per size (required)
        datagram_size (int): Datagram size (required)
        dscp (int): DSCP value (required)
        timeout (int): Command timeout in seconds (required)
        ping_timeout_secs (int): Timeout in seconds per ping (required)
        type_of_service (int): Type of service value (required)
        validate_reply (bool): Validate reply data (optional, default: False)
        set_df_bit (bool): Set DF bit in IP header (optional, default: False)
        data_pattern (str): Hex data pattern 0x0000-0xFFFF (optional, default: None)
    Returns:
        str: Raw ping command output from router
    
    Raises:
        Exception: If ping execution fails or times out
    """
    dialog = Dialog([
        Statement(
            pattern=r'.*Protocol \[ip\]:.*',
            action='sendline(ip)',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Target IP address:.*',
            action=f'sendline({destination_ip})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Repeat count \[5\]:.*',
            action=f'sendline({repeat_count})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Datagram size \[100\]:.*',
            action=f'sendline({datagram_size})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Timeout in seconds \[2\]:.*',
            action=f'sendline({ping_timeout_secs})' if ping_timeout_secs != 2 else 'sendline()',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Extended commands \[n\]:.*',
            action='sendline(y)',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Ingress ping \[n\]:.*',
            action='sendline(y)',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Ingress interface:.*',
            action=f'sendline({ingress_interface})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*DSCP Value \[0\]:.*',
            action=f'sendline({dscp})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Type of service \[0\]:.*',
            action=f'sendline({type_of_service})' if type_of_service != 0 else 'sendline()',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Set DF bit in IP header\? \[no\]:.*',
            action=f'sendline({"yes" if set_df_bit else ""})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Validate reply data\? \[no\]:.*',
            action=f'sendline({"yes" if validate_reply else ""})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Data pattern \[0x.*\]:.*',
            action=f'sendline({data_pattern})' if data_pattern else 'sendline()',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Loose, Strict, Record, Timestamp, Verbose\[none\]:.*',
            action='sendline()',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Sweep range of sizes \[n\]:.*',
            action='sendline(y)',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Sweep min size \[36\]:.*',
            action=f'sendline({sweep_min})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Sweep max size \[18024\]:.*',
            action=f'sendline({sweep_max})',
            loop_continue=True,
            continue_timer=False
        ),
        Statement(
            pattern=r'.*Sweep interval \[1\]:.*',
            action=f'sendline({sweep_interval})',
            loop_continue=True,
            continue_timer=False
        ),
    ])
    try:
        log.info(f"Starting extended ping with sweep (timeout: {timeout} seconds)...")
        output = device.execute('ping', reply=dialog, timeout=timeout)
        log.info("Ping sweep command completed successfully")
        return output
    except Exception as e:
        error_msg = f"Ping sweep execution failed: {e}"
        log.error(error_msg)
        raise Exception(error_msg) from e
    
def execute_test_platform_software_command(device,bp,redundancy_mode,mode_type,action,node_id):
    """
    Executes a test platform software CLI command with flexible parameters.

    Args:
        device: The device object to execute the command on.
        bp (str): Subcommand after 'test platform software' (default: 'bp').
        redundancy_mode (str): Redundancy mode subcommand (default: 'redundancy-mode').
        mode_type (str): Mode type (e.g., 'combined', 'n+1', 'n+n').
        action (str): Action to perform (e.g., 'provision', 'unprovision').
        node_id (int): Node ID (default: 1).

    Returns:
        str: Output from the device after executing the command.
    """
    cmd = (
        f"test platform software {bp} crimson node {node_id} power {redundancy_mode} {mode_type} {action}"
    )

    try:
        output = device.execute(cmd)
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not execute test platform software command on {device}. Error:\n{error}"
                .format(device=device, error=e)
        )

        
def create_empty_file(device, directory, file_name, overwrite=False):
    """
    Create an empty file at the specified path on the device with ``copy null:``.

    Args:
        device (obj): Device object
        directory (str): The directory where the file will be created (e.g., 'bootflash:', 'flash:')
        file_name (str): The name of the file to be created on the device (e.g., 'testfile.txt')
        overwrite (bool): Whether to overwrite an existing file. Defaults to False.

    Returns:
        None

    Raises:
        SubCommandFailure: If the command execution fails
    """
    if not directory.endswith('/'):
        directory = f'{directory}/'
    destination = f'{directory}{file_name}'
    copy_cmd = f'copy null: {destination}'

    try:
        if not overwrite:
            dir_output = device.execute('dir {}'.format(directory))
            if device.api.verify_file_exists(
                    file=destination,
                    dir_output=dir_output):
                log.info(
                    "File '{}' already exists on device '{}'. Skipping creation."
                    .format(destination, device.name))
                return

        log.info("Creating empty file '{}' on device '{}'".format(
            destination, device.name))

        dialog = Dialog([
            Statement(
                pattern=r'Destination filename \[.*\]\?',
                action='sendline()',
                loop_continue=True,
                continue_timer=True,
            ),
        ])
        if overwrite:
            dialog.append(Statement(
                pattern=r'%Warning:.*existing with this name\s+Do you want to over write\? \[confirm\]',
                action='sendline()',
                loop_continue=True,
                continue_timer=True,
            ))
        device.execute(copy_cmd, reply=dialog)
    except Exception as e:
        raise SubCommandFailure(
            f"Failed to create file '{destination}' on device {device.name}. "
            f"Error:\n{e}"
        ) from e


@deprecated("please use create_empty_file()")
def touch_file(device, directory, file_name, overwrite=False):
    """
    Deprecated compatibility wrapper for create_empty_file().
    Args:
        device (obj): Device object
        directory (str): The directory where the file will be created.
        file_name (str): The name of the file to be created on the device.
        overwrite (bool): Whether to overwrite an existing file. Defaults to False.
    Returns:
        None
    """
    return create_empty_file(
        device=device,
        directory=directory,
        file_name=file_name,
        overwrite=overwrite)


def execute_show_policy_firewall_stats_platform(device, filter_option=None):
    """Execute 'show policy-firewall stats platform' on device
       Args:
            device('obj'): device object
            filter_option('str', optional): Filter option to append to the command.
                                          Examples: 'include <pattern>', 'exclude <pattern>',
                                          'begin <pattern>', 'section <pattern>'
       Returns:
            str: Command output
       Raises:
            Exception
    """
    cmd = "show policy-firewall stats platform"

    if filter_option:
        cmd = f"{cmd} | {filter_option}"

    try:
        output = device.execute(cmd)
        return output
    except Exception as e:
        raise Exception(
            f'Failed to execute {cmd} on device. Error: {e}'
        )


def execute_print_working_directory(device):
    """ Execute 'pwd' command on device
        Args:
            device (`obj`): Device object
        Returns:
            str: Output of pwd command
        Raises:
            SubCommandFailure
    """
    try:
        return device.execute('pwd')
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute pwd on device {device.name}. Error:\n{e}"
        )


def execute_change_directory(device, directory=''):
    """ Execute 'cd' command on device to change current directory
        Args:
            device (`obj`): Device object
            directory (`str`, optional): Target directory path.
                Examples: '', 'bootflash:', 'bootflash:dir1'
                Default is '' (change to root directory)
        Returns:
            str: Output of cd command
        Raises:
            SubCommandFailure
    """
    cmd = f'cd {directory}'.strip()
    try:
        return device.execute(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute {cmd} on device {device.name}. Error:\n{e}"
        )


def execute_fsck(device, file_system, timeout=120):
    """ Execute 'fsck' command on device to check file system integrity
        Args:
            device (`obj`): Device object
            file_system (`str`): File system to check (e.g., 'harddisk:')
            timeout (`int`, optional): Command timeout in seconds. Default 120
        Returns:
            str: Output of fsck command
        Raises:
            SubCommandFailure
    """
    cmd = f'fsck {file_system}'
    try:
        return device.execute(cmd, timeout=timeout)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute {cmd} on device {device.name}. Error:\n{e}"
        )


def execute_erase_nvram(device, timeout=300):
    """Execute 'erase nvram:' on the device.

    Args:
        device (`obj`): Device object
        timeout (`int`, optional): Max time in seconds. Default is 300.

    Returns:
        str: Command output

    Raises:
        SubCommandFailure: If command execution fails or output indicates failure
    """

    log.info("Executing 'erase nvram:' on the device")

    erase_confirm = Statement(
        pattern=r".*Continue\? \[confirm\]|.*\[confirm\]|.*confirm.*",
        action='sendline()',
        loop_continue=True,
        continue_timer=False,
    )

    origin = list(device.execute.error_pattern)
    error_pattern = ['.*[Pp]ermission denied.*']
    error_pattern.extend(origin)

    try:
        output = device.execute(
            "erase nvram:",
            reply=Dialog([erase_confirm]),
            timeout=timeout,
            error_pattern=error_pattern,
        )
    except Exception as err:
        raise SubCommandFailure(
            "Failed to execute 'erase nvram:' on '{}'. Error: {}".format(device.name, err)
        )
    finally:
        device.execute.error_pattern = origin

    output_l = output.lower()
    if "erase of nvram" in output_l or "[ok]" in output_l or "ok" in output_l:
        log.info("Successfully executed 'erase nvram:'")
        return output

    raise SubCommandFailure(
        "Failed to execute 'erase nvram:' on '{}'. Output:\n{}".format(device.name, output)
    )


def execute_erase_nvram_all(device, timeout=300):
    """Execute 'erase /all nvram:' on the device.

    Args:
        device (`obj`): Device object
        timeout (`int`, optional): Max time in seconds. Default is 300.

    Returns:
        str: Command output

    Raises:
        SubCommandFailure: If command execution fails or output indicates failure
    """

    log.info("Executing 'erase /all nvram:' on the device")

    erase_confirm = Statement(
        pattern=r".*Continue\? \[confirm\]|.*\[confirm\]|.*confirm.*",
        action='sendline()',
        loop_continue=True,
        continue_timer=False,
    )

    origin = list(device.execute.error_pattern)
    error_pattern = ['.*[Pp]ermission denied.*']
    error_pattern.extend(origin)

    try:
        output = device.execute(
            "erase /all nvram:",
            reply=Dialog([erase_confirm]),
            timeout=timeout,
            error_pattern=error_pattern,
        )
    except Exception as err:
        raise SubCommandFailure(
            "Failed to execute 'erase /all nvram:' on '{}'. Error: {}".format(device.name, err)
        )
    finally:
        device.execute.error_pattern = origin

    output_l = output.lower()
    if "erase of nvram" in output_l or "[ok]" in output_l or "ok" in output_l:
        log.info("Successfully executed 'erase /all nvram:'")
        return output

    raise SubCommandFailure(
        "Failed to execute 'erase /all nvram:' on '{}'. Output:\n{}".format(device.name, output)
    )

def execute_hw_module_beacon_slot_port_status(device, line_card, port_number, status, timeout=60):
    """Execute 'hw-module beacon slot <line_card> port <port_number> <status>' on device.

    Args:
        device ('obj'): Device object
        line_card ('int'): Line card slot/port value
        port_number ('int'): Port number value
        status ('str'): Beacon status value (for example: 'on' or 'off')
        timeout ('int', optional): Max time for command execution (default: 60)

    Returns:
        str: Command output

    Raises:
        SubCommandFailure
    """

    cmd = f"hw-module beacon slot {line_card} port {port_number} {status}"
    try:
        output = device.execute(cmd, timeout=timeout)
        return output
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute '{cmd}' on device {device.name}. Error:\n{e}"
        )


def execute_redundancy_force_switchover_fp(device, timeout=180):
    """Execute 'redundancy force-switchover fp' on device.

    Issues the forwarding-processor (FP) switchover command and handles the
    confirmation prompt. The caller is responsible for verifying the FP role
    change afterwards (for example by polling 'show platform').

    Args:
        device ('obj'): Device object
        timeout ('int', optional): Max time for command execution
            (default: 180)

    Returns:
        str: Command output

    Raises:
        SubCommandFailure
    """

    dialog = Dialog([
        Statement(
            pattern=r".*\[confirm\].*",
            action='sendline()',
            loop_continue=True,
            continue_timer=False)
    ])
    cmd = "redundancy force-switchover fp"
    try:
        return device.execute(cmd, reply=dialog, timeout=timeout)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to execute '{cmd}' on device {device.name}. Error:\n{e}"
        )
