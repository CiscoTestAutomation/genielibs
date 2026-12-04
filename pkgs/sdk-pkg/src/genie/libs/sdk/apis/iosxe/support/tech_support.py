import re
import psutil
import logging
from datetime import datetime, timezone

from pyats.easypy import runtime
from unicon.eal.dialogs import Dialog
from genie.libs.filetransferutils import FileServer, FileUtils
from genie.libs.sdk.libs.abstracted_libs.iosxe.subsection import get_default_dir
from genie.libs.sdk.apis.iosxe.utils import recover_device_to_enable_state

from unicon.core.errors import SubCommandFailure

log = logging.getLogger(__name__)


def get_show_tech(device,
                  prefix='',
                  show_tech_command='show tech-support',
                  device_dir=None,
                  remote_server=None,
                  remote_path=None,
                  protocol='scp',
                  timeout=600,
                  return_filename=False,
                  **kwargs):
    """ Collect show tech-support from the device.

    Args:
        device (obj): Device object (optional)
        prefix (str): filename prefix (optional)
        show_tech_command (str): command to execute (default: show tech-support)
        device_dir (str): Device directory to save show tech to (default: flash:)
        remote_server (str): server name in testbed file
        remote_path (str): path to save the file to on the server
        protocol (str): protocol to use to copy (default: scp)
        timeout (int): timeout to copy file (default: 600s)
        return_filename (bool): Return the copied filename instead of True
            on success (default: False)
        **kwargs: additional file transfer options

    Returns
        True on success by default, copied filename when return_filename is
        True, or False on failure

    The filename is based the prefix + show_tech + timestamp.

    The default prefix is the device name.

    The show tech data will be redirected to a file on the flash filesystem,
    and uploaded to the remote_server via scp. The created show tech
    files will be deleted from the flash filesystem.

    The remote server is assumed to be defined in the testbed file
    including credentials if needed.

    Example server config:

    testbed:
        servers:
            scp1:
                server: 1.2.3.4
                type: scp
                address: 1.2.3.4
                credentials:
                    default:
                        username: test
                        password: 1234

    If no remote server is specified and the connection is done via
    SSH or telnet a temporary http server will be created and the
    show tech file will be sent to the host where the script is running.

    If the device is connected via proxy (unix jump host) and the proxy has
    'socat' installed, the upload will be done via the proxy automatically.
    """
    log.info('Getting show tech-support')

    device_dir = device_dir or 'flash:'

    prefix = f"{prefix.rstrip('_')}_" if prefix else f'{device.name}_'

    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')[:-3]
    filename = '{}show_tech_{}.txt'.format(prefix, timestamp)
    filepath = '{}{}'.format(device_dir, filename)
    # Capture show tech to flash
    try:
        device.execute('{} | redirect {}'.format(show_tech_command, filepath), timeout=timeout)
    except Exception:
        log.exception('Failed to collect show tech')
        return False

    delete_dialog = Dialog([
        [r'Delete filename .*\?\s*$', 'sendline()', None, True, False],
        [r'Delete .*\[confirm\]\s*$', 'sendline()', None, True, False]
    ])

    if remote_server is not None:
        assert remote_path is not None, 'remote_path should be specified'

        try:
            fu_device = FileUtils.from_device(device)

            fu_device.copyfile(source=filepath,
                               destination='{proto}://{host}{path}/{fname}'.format(
                                   proto=protocol,
                                   host=remote_server,
                                   path=remote_path,
                                   fname=filename
                               ),
                               timeout_seconds=timeout, device=device, **kwargs)
            device.execute('delete {}'.format(filepath), service_dialog=delete_dialog)
        except Exception:
            log.error('Failed to copy show tech, keeping file on bootflash')
            return False

    else:
        copy_result = device.api.copy_from_device(
            local_path=filepath, remote_path=remote_path,
            protocol=protocol, timeout=timeout,
            return_filename=return_filename,
            **kwargs)
        if copy_result:
            device.execute('delete {}'.format(filepath), service_dialog=delete_dialog)
            if return_filename:
                filename = copy_result
        else:
            log.error('Failed to copy show tech, keeping file on {}'.format(device_dir))
            return False

    return filename if return_filename else True

def show_tech_support_firewall(device, timeout=300):
    """Execute show tech-support firewall command

        Args:
            device  (`obj`): Device object
            timeout (`int`): timeout for the command execution
        Returns:
            True on success, False on failure
    """
    log.info(f"Getting show tech-support firewall")
    cmd = "show tech-support firewall"
    try:
        device.execute(cmd, timeout=timeout)
    except SubCommandFailure as e:
        log.error(f"Failed to execute command: {cmd}\nError: {e}")
        return False
    return True


def collect_install_log(device, timeout=600, reconnect=False,
                         reconnect_timeout=None):
    """ Collect install failure logs from the device.
    Args:
        device (obj): Device object (required)
        timeout (int): timeout for show tech-support command (default: 600s)
        reconnect (bool): recover the connection and ensure enable mode
            before collecting logs. Use this after an install timeout when
            the device state is uncertain (default: False)
        reconnect_timeout (int): timeout for the connection recovery.
            Defaults to `timeout` when not provided, so callers (e.g. the
            install timeout) can pass their own timeout independently of
            the diagnostic commands' timeout.
    Returns
        None
    """

    archive_filename = None

    if reconnect:
        recover_device_to_enable_state(
            device, timeout=reconnect_timeout or timeout)

    log.info("Logging the below to get the install failure logs from device")

    # Add timestamp to the show tech support filename
    timestamp = datetime.utcnow().strftime('%Y%m%dT%H%M%S%f')[:-3]
    file_name = f"show_tech_support_{timestamp}.txt"

    commands = [
        "show platform software install-manager r0 operation current detail",
        "show platform software install-manager r0 operation history detail",
    ]

    for command in commands:
        device.execute(command)

    show_tech_commands = [
        f"show tech-support install | append {file_name}"
    ]

    for command in show_tech_commands:
        device.execute(command, timeout=timeout)

    output = device.execute("request platform software trace archive")
    match = re.search(r'Done with creation of the archive file:\s*\[(.*?)\]', output)
    if match:
        archive_filename = match.group(1)

    try:
        # Get default directory to copy the files
        log.info("Getting default directory to copy the files")
        default_dir = get_default_dir(device)

        log.info(f"Copying file {file_name} to runinfo directory: {runtime.directory}")
        device.api.copy_from_device(local_path=f"{default_dir}{file_name}", remote_path=runtime.directory)
        if archive_filename:
            log.info(f"Copying archive file {archive_filename} to runinfo directory: {runtime.directory}")
            device.api.copy_from_device(local_path=f"{archive_filename}", remote_path=runtime.directory)

    except Exception as e:
        log.error(f"Failed to copy the install failure logs to runinfo directory: {e}", exc_info=True)
