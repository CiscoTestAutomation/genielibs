import os
import re
import logging

from unicon.eal.dialogs import Dialog
from genie.libs.filetransferutils import FileUtils


log = logging.getLogger(__name__)


def get_show_tech(device,
                  prefix='',
                  show_tech_command='show tech-support',
                  remote_server=None,
                  remote_path=None,
                  protocol='scp',
                  timeout=600,
                  return_filename=False):
    """ Collect show tech-support from the device.

    Args:
        device (obj): Device object (optional)
        prefix (str): filename prefix (optional)
        show_tech_command (str): command to execute (default: show tech-support)
        device_dir (str): Device directory to save show tech to (default: bootflash:)
        remote_server (str): server name in testbed file
        remote_path (str): path to save the file to on the server
        protocol (str): protocol to use to copy (default: scp)
        timeout (int): timeout to copy file (default: 600s)
        return_filename (bool): Return the copied filename instead of True
            on success (default: False)

    Returns
        True on success by default, copied filename when return_filename is
        True, or False on failure

    The filename is based the prefix + show_tech + timestamp.

    The default prefix is the device name.

    The show tech data will be redirected to a file on the bootflash,
    compressed with tar and uploaded to the target_host via scp.
    The created show tech files will be deleted from the bootflash.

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

    prefix = f"{prefix.rstrip('_')}_" if prefix else f'{device.name}_'

    # Capture show tech to flash
    try:
        output = device.execute(show_tech_command, timeout=timeout)
    except Exception:
        log.exception('Failed to collect show tech')
        return False

    m = re.search(r'Show tech output available at .*?: +/?(\S+)', output)
    if m:
        filename = m.group(1)
    else:
        log.error('Could not find archive filename')
        return False

    delete_dialog = Dialog([
        [r'Delete .*\[confirm\]\s*$', 'sendline()', None, True, False]
    ])

    if remote_server is not None:
        assert remote_path is not None, 'remote_path should be specified'

        try:
            fu_device = FileUtils.from_device(device)

            fu_device.copyfile(source=filename,
                               destination='{proto}://{host}{path}/{fname}'.format(
                                   proto=protocol,
                                   host=remote_server,
                                   path=remote_path,
                                   fname=os.path.basename(filename)
                               ),
                               timeout_seconds=timeout, device=device)
            device.execute('delete {}'.format(filename), reply=delete_dialog)
        except Exception:
            log.error('Failed to copy show tech, keeping file on filesystem')
            return False

    else:

        copied_filename = device.api.copy_from_device(
            local_path=filename, remote_path=remote_path,
            protocol=protocol, timeout=timeout,
            return_filename=return_filename)
        if copied_filename:
            device.execute('delete {}'.format(filename), reply=delete_dialog)
        else:
            log.error('Failed to copy show tech, keeping file on filesystem')
            return False

    if not return_filename:
        return True
    return (copied_filename if remote_server is None
            else os.path.basename(filename))


def get_snapshot(device,
                 prefix='',
                 snapshot_command='snapshot collect',
                 remote_server=None,
                 remote_path=None,
                 protocol='scp',
                 timeout=600):
    """ Collect snapshot from the device.

    Args:
        device (obj): Device object (optional)
        prefix (str): filename prefix (optional)
        snapshot_command (str): command to execute (default: run snapshot collect)'
        remote_server (str): server name in testbed file
        remote_path (str): path to save the file to on the server
        protocol (str): protocol to use to copy (default: scp)
        timeout (int): timeout to copy file (default: 600s)

    Returns
        True on success, False on failure
    """

    log.info('Getting snapshot')

    # Validate arguments before collecting so we do not run the snapshot
    # command on the device when it cannot be uploaded.
    if remote_server is not None and remote_path is None:
        log.error('remote_path should be specified when remote_server is set')
        return False

    prefix = f"{prefix.rstrip('_')}_" if prefix else f'{device.name}_'

    # Capture snapshot
    try:
        output = device.execute(snapshot_command, timeout=timeout)
    except Exception:
        log.exception('Failed to collect snapshot')
        return False

    m = re.search(r'Output: +/?(\S+)', output)
    if m:
        filename = m.group(1)
    else:
        log.error('Could not find archive filename')
        return False

    delete_dialog = Dialog([
        [r'Delete .*\[confirm\]\s*$', 'sendline()', None, True, False]
    ])

    prefixed_basename = f'{prefix}{os.path.basename(filename)}'

    if remote_server is not None:
        try:
            fu_device = FileUtils.from_device(device)

            fu_device.copyfile(source=filename,
                               destination='{proto}://{host}{path}/{fname}'.format(
                                   proto=protocol,
                                   host=remote_server,
                                   path=remote_path,
                                   fname=prefixed_basename
                               ),
                               timeout_seconds=timeout, device=device)
            device.execute('delete {}'.format(filename), reply=delete_dialog)
        except Exception:
            log.error('Failed to copy snapshot, keeping file on filesystem')
            return False

    else:
        local_destination = (os.path.join(remote_path, prefixed_basename)
                             if remote_path is not None else prefixed_basename)
        try:
            copied_filename = device.api.copy_from_device(
                local_path=filename,
                remote_path=local_destination,
                protocol=protocol,
                timeout=timeout)
            if not copied_filename:
                log.error('Failed to copy snapshot, keeping file on filesystem')
                return False
            device.execute('delete {}'.format(filename), reply=delete_dialog)
        except Exception:
            log.exception('Failed to copy snapshot, keeping file on filesystem')
            return False

    return True
