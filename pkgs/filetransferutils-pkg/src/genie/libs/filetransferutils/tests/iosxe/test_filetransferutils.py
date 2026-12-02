#!/usr/bin/env python

# import python
import os
import ipaddress
import re
import socket
import unittest
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from unittest.mock import call, MagicMock, patch
from unittest.mock import Mock, ANY

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from unicon.core.errors import SubCommandFailure, TimeoutError as UniconTimeoutError

# ATS
from pyats.topology import Device, loader
from pyats.datastructures import AttrDict

# filetransferutils
from pyats.utils.fileutils import FileUtils
from genie.libs.filetransferutils.exceptions import TimeLimitExceededOnFileTransfer
from genie.libs.filetransferutils.plugins.iosxe.fileutils import FileUtils as IOSXEFileUtils
from genie.libs.filetransferutils.plugins.fileutils import (
    FileTransferConfigurationError,
)
from genie.libs.filetransferutils.plugins.iosxe.scp.fileutils import (
    FileUtils as ScpFileUtils,
)


class test_filetransferutils(unittest.TestCase):

    testbed = """
    devices:
        csr1000v-1:
            alias: helper
            type: router
            os: iosxe
            platform: asr1k
            connections:
                ssh:
                    command: mock_device_cli --os iosxe --mock_data_dir mock_data --state execute
                    protocol: unknown
    """

    # Instantiate tesbed and device objects
    tb = loader.load(testbed)
    device = Device(testbed=tb, name='aDevice', os='iosxe')
    device1 = tb.devices["helper"]

    # Instantiate a filetransferutils instance for IOSXE device
    fu_device = FileUtils.from_device(device)
    fu_device1 = FileUtils.from_device(device1)
    # Add testbed servers for authentication
    device.testbed.servers = AttrDict(
        server_name = dict(
            username="myuser", password="mypw", address='1.1.1.1'),
    )

    dir_output = ['flash:/nvram_config', 'flash:/.rollback_timer',
        'flash:/memleak.tcl', 'flash:/bootloader_evt_handle.log',
        'flash:/ISSUCleanGolden', 'flash:/gs_script', 'flash:/.prst_sync',
        'flash:/nvram_config_bkup', 'flash:/tech_support',
        'flash:/dc_profile_dir',
        'flash:/RestoreTue_Mar_20_12_19_11_2018-Mar-20-11-20-09.900-0',
        'flash:/vlan.dat', 'flash:/core', 'flash:/tools', 'flash:/CRDU',
        'flash:/.dbpersist',
        'flash:/RestoreTue_Mar_20_12_13_39_2018-Mar-20-11-14-38.106-0',
        'flash:/iox', 'flash:/onep', 'flash:/boothelper.log',
        'flash:/stby-vlan.dat', 'flash:/.installer']

    # Mock device output
    raw1 = '''
        copy flash:/memleak.tcl ftp://1.1.1.1//auto/tftp-ssr/memleak.tcl
        Address or name of remote host [1.1.1.1]?
        Destination filename [/auto/tftp-ssr/memleak.tcl]?
        !!
        104260 bytes copied in 0.396 secs (263283 bytes/sec)
    '''

    raw2 = '''
        Directory of flash:/

        69698  drwx             4096  Mar 20 2018 10:25:11 +00:00  .installer
        69720  -rw-          2097152  Mar 20 2018 13:09:24 +00:00  nvram_config
        69700  -rw-            90761  Mar 20 2018 10:25:27 +00:00  bootloader_evt_handle.log
        69701  drwx             4096   Feb 1 2018 13:44:32 +00:00  core
        15489  drwx             4096  Mar 20 2018 10:31:08 +00:00  .prst_sync
        30977  drwx             4096   May 2 2016 07:58:53 +00:00  .rollback_timer
        38722  drwx             4096  Mar 20 2018 10:25:43 +00:00  dc_profile_dir
        69699  -rw-               76  Mar 20 2018 10:25:46 +00:00  boothelper.log
        69705  -rw-           104260  Mar 20 2018 10:26:01 +00:00  memleak.tcl
        69706  drwx             4096   May 2 2016 08:11:23 +00:00  onep
        69714  drwx             4096  Aug 13 2016 08:55:12 +00:00  iox
        69734  -rw-             3496  Mar 11 2018 17:40:26 +00:00  vlan.dat
        69708  -rw-        617329255  Sep 27 2017 09:11:39 +00:00  ISSUCleanGolden
        69709  drwx             4096   Aug 3 2016 08:07:47 +00:00  gs_script
        69712  drwx             4096  Mar 19 2017 09:26:23 +00:00  tools
        69719  drwx             4096  Feb 12 2018 11:20:01 +00:00  .dbpersist
        69703  -rw-          2097152  Mar 20 2018 13:09:25 +00:00  nvram_config_bkup
        69729  -rw-             3496  Feb 12 2018 12:51:01 +00:00  stby-vlan.dat
        69735  -rw-            27145  Mar 20 2018 11:14:45 +00:00  RestoreTue_Mar_20_12_13_39_2018-Mar-20-11-14-38.106-0
        69721  drwx             4096  Sep 25 2017 07:59:54 +00:00  CRDU
        69727  drwx             4096  Oct 23 2017 13:40:11 +00:00  tech_support
        69736  -rw-            27145  Mar 20 2018 11:20:16 +00:00  RestoreTue_Mar_20_12_19_11_2018-Mar-20-11-20-09.900-0

        1621966848 bytes total (906104832 bytes free)
    '''

    raw3 ='''
        delete flash:memleak.tcl
        Delete filename [memleak.tcl]?
        Delete flash:/memleak.tcl? [confirm]
    '''

    raw3_1 ='''
        delete /force flash:memleak.tcl
        Delete filename [memleak.tcl]?
        Delete flash:/memleak.tcl? [confirm]
    '''

    raw4 = '''
        rename flash:memleak.tcl new_file.tcl
        Destination filename [new_file.tcl]?
    '''

    raw5 = '''
        show clock | redirect ftp://1.1.1.1//auto/tftp-ssr/show_clock
        Writing /auto/tftp-ssr/show_clock
    '''

    raw6 = {'futlinux.check_file.return_value': '',
      'futlinux.deletefile.return_value': ''}

    raw7 = '''
         copy running-config tftp://10.1.7.250//auto/tftp-ssr/test_config.py
        Address or name of remote host [10.1.7.250]?
        Destination filename [/auto/tftp-ssr/test_config.py]?
        !!
        27092 bytes copied in 6.764 secs (4005 bytes/sec)
    '''
    raw8 = r'''
        copy tftp://172.19.1.250//auto/tftp-kmukku/9300m-tb2/meraki.bin flash:/meraki.bin
        Loading /auto/tftp-kmukku/9300m-tb2/meraki.bin from 172.19.1.250 (via GigabitEthernet0/0): !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        %Error opening tftp://255.255.255.255/network-confg (Timed out)!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        %Error opening tftp://255.255.255.255/cisconet.cfg (Timed out)!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        %Error opening tftp://255.255.255.255/switch-confg (Timed out)!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        [OK - 1269880464 bytes]

        1269880464 bytes copied in 103.256 secs (12298370 bytes/sec)
    '''
    raw9 = r'''
        copy tftp://172.19.1.250//auto/tftp-kmukku/9300m-tb2/meraki1.bin flash:/meraki1.bin
        Loading /auto/tftp-kmukku/9300m-tb2/meraki1.bin from 172.19.1.250 (via GigabitEthernet0/0): !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        %Error
        [OK - 1269880464 bytes]

        1269880464 bytes copied in 103.256 secs (12298370 bytes/sec)
    '''

    raw10 = '''
        copy flash:/memleak.tcl ftp://foo@bar//auto/tftp-ssr/memleak.tcl
        Address or name of remote host [bar]?
        Destination filename [/auto/tftp-ssr/memleak.tcl]?
        !!
        104260 bytes copied in 0.396 secs (263283 bytes/sec)
    '''

    raw11 = '''
        copy http://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl flash:/memleak.tcl
        Address or name of remote host [1.1.1.1]?
        Destination filename [/memleak.tcl]?
        !!
        104260 bytes copied in 0.396 secs (263283 bytes/sec)
    '''

    raw12 = '''
        copy https://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl flash:/memleak.tcl
        Address or name of remote host [1.1.1.1]?
        Destination filename [/memleak.tcl]?
        !!
        104260 bytes copied in 0.396 secs (263283 bytes/sec)
    '''

    outputs = {}
    outputs['copy flash:/memleak.tcl '
            'ftp://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl']\
            = raw1
    outputs['dir'] = raw2
    outputs['delete flash:memleak.tcl'] = raw3
    outputs['delete /force flash:memleak.tcl'] = raw3_1
    outputs['rename flash:memleak.tcl new_file.tcl'] = raw4
    outputs['show clock | redirect ftp://1.1.1.1//auto/tftp-ssr/show_clock'] = \
      raw5
    outputs['copy running-config tftp://10.1.7.250//auto/tftp-ssr/test_config.py'] = \
      raw7
    outputs['copy tftp://172.19.1.250//auto/tftp-kmukku/9300m-tb2/meraki.bin flash:/meraki.bin'] = \
      raw8
    outputs['copy tftp://172.19.1.250//auto/tftp-kmukku/9300m-tb2/meraki1.bin flash:/meraki1.bin'] = \
      raw9
    outputs['copy flash:/memleak.tcl ftp://foo@bar//auto/tftp-ssr/memleak.tcl'] = \
      raw10
    outputs['copy http://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl flash:/memleak.tcl'] = \
      raw11
    outputs['copy https://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl flash:/memleak.tcl'] = \
      raw12

    def mapper(self, key, timeout=None, reply= None, prompt_recovery=False, error_pattern=None):
        return self.outputs[key]

    def test_copyfile(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        # Call copyfiles
        self.fu_device.copyfile(source='flash:/memleak.tcl',
            destination='ftp://1.1.1.1//auto/tftp-ssr/memleak.tcl',
            timeout_seconds='300', device=self.device)

        self.device.execute.assert_called_once_with(
            'copy flash:/memleak.tcl ftp://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl',
            prompt_recovery=True, timeout='300', reply=ANY, error_pattern=ANY)
        
    def test_copyfile_http(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        # Call copyfiles
        self.fu_device.copyfile(source='http://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl',
            destination='flash:/memleak.tcl', protocol='http',
            timeout_seconds='300', device=self.device)

        self.device.execute.assert_called_once_with(
            'copy http://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl flash:/memleak.tcl',
            prompt_recovery=True, timeout='300', reply=ANY, error_pattern=ANY)
        
    def test_copyfile_https(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        # Call copyfiles
        self.fu_device.copyfile(source='https://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl',
            destination='flash:/memleak.tcl', protocol='https',
            timeout_seconds='300', device=self.device)

        self.device.execute.assert_called_once_with(
            'copy https://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl flash:/memleak.tcl',
            prompt_recovery=True, timeout='300', reply=ANY, error_pattern=ANY)

    def test_copyfile_https_failure_does_not_downgrade(self):

        self.device.execute = Mock(side_effect=[Exception("HTTPS failed"), self.raw11])

        with self.assertRaisesRegex(Exception, 'HTTPS failed'):
            self.fu_device.copyfile(source='https://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl',
                destination='flash:/memleak.tcl', protocol='https',
                timeout_seconds='300', device=self.device)

        self.device.execute.assert_called_once_with(
            'copy https://myuser:mypw@1.1.1.1//auto/tftp-ssr/memleak.tcl flash:/memleak.tcl',
            prompt_recovery=True, timeout='300', reply=ANY, error_pattern=ANY)

    def test_copyfile_https_upload_failure_does_not_downgrade(self):
        self.device.execute = Mock(side_effect=[Exception("HTTPS failed"),
                                                self.raw1])

        with self.assertRaisesRegex(Exception, 'HTTPS failed'):
            self.fu_device.copyfile(
                source='flash:/memleak.tcl',
                destination='https://https-archive.example//auto/https-artifact.tcl',
                protocol='https', timeout_seconds='300', device=self.device,
                return_result=True)

        self.device.execute.assert_called_once()
        self.assertEqual(
            self.device.execute.call_args.args[0],
            'copy flash:/memleak.tcl '
            'https://https-archive.example//auto/https-artifact.tcl')

    def test_file_transfer_config_replaces_and_restores_source_interface(self):
        device = Mock()
        device.os = 'iosxe'
        device.testbed = None
        device.device = device
        device.state_machine.current_state = 'enable'
        device.execute.return_value = (
            'ip http client source-interface Vlan1\n')
        fu = FileUtils.from_device(device, protocol='http')

        with fu.file_transfer_config(
                interface='GigabitEthernet1', device=device):
            pass

        self.assertEqual(device.configure.call_args_list, [
            call(['ip http client source-interface GigabitEthernet1']),
            call([
                'no ip http client source-interface GigabitEthernet1',
                'ip http client source-interface Vlan1',
            ]),
        ])

    def test_file_transfer_config_keeps_matching_source_interface(self):
        device = Mock()
        device.os = 'iosxe'
        device.testbed = None
        device.device = device
        device.execute.return_value = (
            'ip http client source-interface GigabitEthernet1\n')
        fu = FileUtils.from_device(device, protocol='http')

        with fu.file_transfer_config(
                interface='GigabitEthernet1', device=device):
            pass

        device.configure.assert_not_called()

    def test_file_transfer_config_restores_stricthostkeycheck_options(self):
        device = Mock()
        connection = Mock()
        connection.device = device
        device.state_machine.current_state = 'enable'
        strict_host_command = (
            'show running-config | include ip ssh stricthostkeycheck')

        def execute(command, *args, **kwargs):
            if command == strict_host_command:
                return 'ip ssh stricthostkeycheck accept-new\n'
            return ''

        device.execute.side_effect = execute
        file_utils = object.__new__(ScpFileUtils)

        with file_utils.file_transfer_config(
                interface='GigabitEthernet1', device=connection):
            pass

        device.execute.assert_any_call(strict_host_command)
        self.assertEqual(device.configure.call_args_list, [
            call([
                'ip ssh source-interface GigabitEthernet1',
                'no ip ssh stricthostkeycheck',
            ]),
            call([
                'no ip ssh source-interface GigabitEthernet1',
                'ip ssh stricthostkeycheck accept-new',
            ]),
        ])

    def test_file_transfer_config_keeps_negative_stricthostkeycheck(self):
        device = Mock()
        connection = Mock()
        connection.device = device
        device.state_machine.current_state = 'enable'
        strict_host_command = (
            'show running-config | include ip ssh stricthostkeycheck')

        def execute(command, *args, **kwargs):
            if command == strict_host_command:
                return 'no ip ssh stricthostkeycheck\n'
            return ''

        device.execute.side_effect = execute
        file_utils = object.__new__(ScpFileUtils)

        with file_utils.file_transfer_config(
                interface='GigabitEthernet1', device=connection):
            pass

        self.assertEqual(device.configure.call_args_list, [
            call(['ip ssh source-interface GigabitEthernet1']),
            call(['no ip ssh source-interface GigabitEthernet1']),
        ])

    def test_file_transfer_config_keeps_missing_stricthostkeycheck(self):
        device = Mock()
        connection = Mock()
        connection.device = device
        device.state_machine.current_state = 'enable'
        strict_host_command = (
            'show running-config | include ip ssh stricthostkeycheck')

        def execute(command, *args, **kwargs):
            if command == strict_host_command:
                return ''
            return ''

        device.execute.side_effect = execute
        file_utils = object.__new__(ScpFileUtils)

        with file_utils.file_transfer_config(
                interface='GigabitEthernet1', device=connection):
            pass

        self.assertEqual(device.configure.call_args_list, [
            call(['ip ssh source-interface GigabitEthernet1']),
            call(['no ip ssh source-interface GigabitEthernet1']),
        ])

    def test_configuration_failure_restores_stricthostkeycheck_options(self):
        connection = Mock()
        device = Mock()
        connection.device = device
        device.state_machine.current_state = 'enable'
        strict_host_command = (
            'show running-config | include ip ssh stricthostkeycheck')

        def execute(command, *args, **kwargs):
            if command == 'end':
                # The command reaches the enable prompt, but the cached
                # state remains stale until state detection is performed.
                return 'Router#'
            if command == strict_host_command:
                return 'ip ssh stricthostkeycheck accept-new\n'
            return ''

        device.execute.side_effect = execute

        def detect_state(spawn, context=None):
            device.state_machine.current_state = 'enable'

        device.state_machine.detect_state.side_effect = detect_state
        configure_calls = []

        def configure(config):
            configure_calls.append(config)
            if len(configure_calls) == 1:
                device.state_machine.current_state = 'config'
                raise TimeoutError('configure timed out after commit')

        device.configure.side_effect = configure
        file_utils = object.__new__(ScpFileUtils)

        with self.assertRaises(FileTransferConfigurationError):
            with file_utils.file_transfer_config(
                    interface='GigabitEthernet1', device=connection):
                self.fail('transfer body must not run')

        self.assertEqual(configure_calls, [
            [
                'ip ssh source-interface GigabitEthernet1',
                'no ip ssh stricthostkeycheck',
            ],
            [
                'no ip ssh source-interface GigabitEthernet1',
                'ip ssh stricthostkeycheck accept-new',
            ],
        ])
        device.execute.assert_any_call('end', allow_state_change=True)
        device.state_machine.detect_state.assert_called_once_with(
            device.spawn, context=device.context)

    def test_copyfile_with_hostname(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        # Call copyfiles
        self.fu_device.copyfile(source='flash:/memleak.tcl',
            destination='ftp://foo@bar//auto/tftp-ssr/memleak.tcl',
            timeout_seconds='300', device=self.device)

        self.device.execute.assert_called_once_with(
            'copy flash:/memleak.tcl ftp://foo@bar//auto/tftp-ssr/memleak.tcl',
            prompt_recovery=True, timeout='300', reply=ANY, error_pattern=ANY)

    def test_dir(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        directory_output = self.fu_device.dir(target='flash:',
            timeout_seconds=300, device=self.device)

        self.assertEqual(sorted(directory_output), sorted(self.dir_output))

    def test_stat(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        file_details = self.fu_device.stat(target='flash:memleak.tcl',
          timeout_seconds=300, device=self.device)

        self.assertEqual(file_details['last_modified_date'],
          'Mar 20 2018 10:26:01 +00:00')
        self.assertEqual(file_details['permissions'], '-rw-')
        self.assertEqual(file_details['index'], '69705')
        self.assertEqual(file_details['size'], '104260')

    def test_deletefile(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        self.fu_device.deletefile(target='flash:memleak.tcl',
          timeout_seconds=300, device=self.device)
        
        self.device.execute.assert_called_once_with(
            'delete flash:memleak.tcl', 
            prompt_recovery=True, timeout=300, reply=ANY, error_pattern=ANY)
        
    def test_deletefile_force(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        self.fu_device.deletefile(target='flash:memleak.tcl',
          timeout_seconds=300, force=True, device=self.device)

        self.device.execute.assert_called_once_with(
            'delete /force flash:memleak.tcl', 
            prompt_recovery=True, timeout=300, reply=ANY, error_pattern=ANY)

    def test_deletefile_quotes_paths_with_spaces(self):
        for target in ('flash:/work files/old image.bin',
                       '"flash:/work files/old image.bin"'):
            for force in (False, True):
                with self.subTest(target=target, force=force):
                    self.device.execute = Mock(return_value='')
                    self.fu_device.deletefile(
                        target=target, timeout_seconds=300,
                        force=force, device=self.device)
                    command = 'delete /force' if force else 'delete'
                    self.device.execute.assert_called_once_with(
                        command + ' "flash:/work files/old image.bin"',
                        prompt_recovery=True, timeout=300,
                        reply=ANY, error_pattern=ANY)

    def test_renamefile(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        self.fu_device.renamefile(source='flash:memleak.tcl',
          destination='new_file.tcl',
          timeout_seconds=300, device=self.device)

    @patch('genie.libs.filetransferutils.plugins.fileutils.FileUtils.validateserver',
        return_value=raw6)
    def test_validateserver(self, raw6):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        self.fu_device.validateserver(
            target='ftp://1.1.1.1//auto/tftp-ssr/show_clock',
            timeout_seconds=300, device=self.device)

    def test_copyconfiguration(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.mapper

        self.fu_device.copyconfiguration(source='running-config',
          destination='tftp://10.1.7.250//auto/tftp-ssr/test_config.py',
          timeout_seconds=300, device=self.device)

    def test_errorpattern(self):

        self.device1.connect(mit=True)
        self.fu_device1.copyfile(
            source='tftp://172.19.1.250//auto/tftp-kmukku/9300m-tb2/meraki.bin',
            destination='flash:/meraki.bin',
            timeout_seconds=300, device=self.device1)
        with self.assertRaises(Exception):
            self.fu_device1.copyfile(
                source='tftp://172.19.1.250//auto/tftp-kmukku/9300m-tb2/meraki1.bin',
                destination='flash:/meraki1.bin',
                timeout_seconds=300, device=self.device1)

    def test_invalid_iosxe_copy_command_fails_immediately(self):
        self.device1.connect(mit=True)
        command = ('copy https://transfer-test.example.invalid:8444/index.html '
                   'flash:/file-transfer-regression-22be4db076784826b5553d9c86fd955f-index.html vrf Mgmt-vrf')
        with patch.object(self.device1, 'execute', wraps=self.device1.execute) as execute:
            with self.assertRaises(SubCommandFailure):
                self.fu_device1.send_cli_to_device(cli=command, device=self.device1)
        execute.assert_called_once()
        patterns = execute.call_args.kwargs['error_pattern']
        captured_error = "\n                       ^\r\n% Invalid input detected at '^' marker.\r\n"
        self.assertTrue(any(re.search(pattern, captured_error) for pattern in patterns))

    def test_normal_copy_with_invalid_in_filename_is_not_failure(self):
        self.device1.connect(mit=True)
        command = ('copy https://transfer-test.example.invalid:8444/Invalid-input-example.html '
                   'flash:/index.html')
        with patch.object(self.device1, 'execute', wraps=self.device1.execute) as execute:
            output = self.fu_device1.send_cli_to_device(cli=command, device=self.device1)
        execute.assert_called_once()
        self.assertIn('1012 bytes copied', output)
        self.assertFalse(any(re.search(pattern, output)
                             for pattern in execute.call_args.kwargs['error_pattern']))

    def test_abort_copy_n(self):
        self.device1.connect(mit=True)
        output = self.fu_device1.copyfile(
            source='tftp://127.0.0.1/somefile.bin',
            destination='flash:',
            timeout_seconds=300, device=self.device1)
        self.assertEqual(output.replace('\r',''), '''\
%Warning: File not a valid executable for this system
Abort Copy? [confirm]n
Loading somefile.bin from 127.0.0.1 (via GigabitEthernet0/0): !!
[OK - 5581609 bytes]''')

    def copy_to_dir_exec(self, cli, timeout=None, reply=None, prompt_recovery=False, error_pattern=None):
        self.assertEqual(cli, 'copy flash:/gs_script ftp://myuser:mypw@1.1.1.1//auto/tftp-ssr/')
        stmts = reply.extract_statements()
        for stmt in stmts:
            if stmt.pattern == r'Destination filename.*':
                self.assertEqual(stmt.args['key'], '')
        raw = r'''
            copy flash:/gs_script ftp://1.1.1.1//auto/tftp-ssr/
            Address or name of remote host [1.1.1.1]?
            Destination filename [/auto/tftp-ssr/gs_script]?
            !!
            27092 bytes copied in 6.764 secs (4005 bytes/sec)
        '''
        return raw

    def test_copyfile_to_dir(self):

        self.device.execute = Mock()
        self.device.execute.side_effect = self.copy_to_dir_exec

        # Call copyfiles
        self.fu_device.copyfile(source='flash:/gs_script',
            destination='ftp://1.1.1.1//auto/tftp-ssr/',
            timeout_seconds='300', device=self.device)

    def test_scp_copy_config_template_stricthostkeycheck(self):
        """Test that SCP COPY_CONFIG_TEMPLATE includes 'no ip ssh stricthostkeycheck'"""
        from genie.libs.filetransferutils.plugins.iosxe.scp.fileutils import FileUtils as SCPFileUtils
        
        # Verify COPY_CONFIG_TEMPLATE contains stricthostkeycheck
        self.assertIn('no ip ssh stricthostkeycheck', SCPFileUtils.COPY_CONFIG_TEMPLATE)
        
        # Verify COPY_CONFIG_VRF_TEMPLATE contains stricthostkeycheck
        self.assertIn('no ip ssh stricthostkeycheck', SCPFileUtils.COPY_CONFIG_VRF_TEMPLATE)

    def test_copy_does_not_run_after_configuration_failure(self):
        """Do not issue a transfer when prerequisite configuration
        times out."""
        connection = Mock()
        device = Mock()
        connection.device = device
        device.state_machine.current_state = 'config'

        def execute(command, *args, **kwargs):
            if command == 'end':
                device.state_machine.current_state = 'enable'
                if not kwargs.get('allow_state_change'):
                    raise RuntimeError(
                        "Expected device to reach 'config' state, but "
                        "landed on 'enable' state")
            return ''

        device.execute.side_effect = execute
        device.configure.side_effect = [
            TimeoutError('configure timed out'),
            None,
        ]
        file_utils = object.__new__(ScpFileUtils)
        file_utils.send_cli_to_device = Mock()

        with self.assertRaises(FileTransferConfigurationError):
            with file_utils.file_transfer_config(
                    server='server', interface='GigabitEthernet1',
                    device=connection):
                file_utils.send_cli_to_device()

        file_utils.send_cli_to_device.assert_not_called()
        device.execute.assert_any_call('end', allow_state_change=True)
        self.assertEqual(device.configure.call_count, 2)

    def test_structured_copy_result_redacts_destination_credentials(self):
        """Do not expose credentials in structured copy destinations."""
        file_utils = object.__new__(ScpFileUtils)
        file_utils.send_cli_to_device = Mock(
            return_value='1 bytes copied in 1.0 secs')
        file_utils.file_transfer_config = MagicMock()
        file_utils.file_transfer_config.return_value.__enter__.return_value = (
            None)

        result = file_utils.copyfile(
            source='flash:/test.txt',
            destination='ftp://user:password@server//tmp/test.txt',
            timeout_seconds=300,
            device=Mock(),
            return_result=True,
        )

        self.assertEqual(
            result['requested_destination'],
            'ftp://****:****@server//tmp/test.txt')
        self.assertEqual(
            result['resolved_destination'],
            'ftp://****:****@server//tmp/test.txt')

    def test_multiple_scp_copy_operations(self):
        """Test multiple consecutive SCP copy operations"""
        from genie.libs.filetransferutils.plugins.iosxe.scp.fileutils import FileUtils as SCPFileUtils
        
        self.device.execute = Mock()
        self.device.execute.return_value = '''
            copy flash:/test.txt scp://myuser@1.1.1.1//tmp/test.txt
            !!
            100 bytes copied in 1.0 secs (100 bytes/sec)
        '''
        
        # Perform first copy operation
        self.fu_device.copyfile(destination='flash:/test1.txt',
            source='scp://1.1.1.1//tmp/test1.txt',
            timeout_seconds='300', device=self.device)
        
        # Perform second copy operation  
        self.fu_device.copyfile(destination='flash:/test2.txt',
            source='scp://1.1.1.1//tmp/test2.txt',
            timeout_seconds='300', device=self.device)
        
        # Verify execute was called for both copy operations
        self.assertEqual(self.device.execute.call_count, 2)
        
        # Verify COPY_CONFIG_TEMPLATE has stricthostkeycheck disabled
        self.assertIn('no ip ssh stricthostkeycheck', SCPFileUtils.COPY_CONFIG_TEMPLATE)

class TestCopyfileCliLength(unittest.TestCase):

    def setUp(self):
        self.device = Mock()
        self.device.os = 'iosxe'
        self.device.testbed = None
        self.device.device = self.device
        self.device.management = {'interface': 'GigabitEthernet1'}
        self.device.api.get_interface_interfaces_under_vrf.return_value = ['Gi1']
        self.device.execute.return_value = ''
        # Exercise the bundled CLI implementation, not optional entry-point overrides.
        self.fu = IOSXEFileUtils(os='iosxe', device=self.device, _parent=True)
        self.fu.get_auth = Mock(return_value=('abcdefghij', 'klmnopqrst'))
        self.fu.file_transfer_config = Mock(side_effect=lambda *a, **kw: nullcontext())

    def assert_copy(self, source, destination, expected_command, filename, vrf=None):
        self.fu.copyfile(source=source, destination=destination, device=self.device,
                         interface='GigabitEthernet1', vrf=vrf)
        self.device.execute.assert_called_once_with(
            expected_command, prompt_recovery=True, timeout=300,
            reply=ANY, error_pattern=ANY)
        dialog = self.device.execute.call_args.kwargs['reply']
        statement = next(stmt for stmt in dialog
                         if stmt.pattern == r'Destination filename.*$')
        self.assertEqual(statement.args['key'], filename)
        self.fu.file_transfer_config.assert_called_once_with(
            ANY, interface='GigabitEthernet1', device=self.device, vrf=vrf,
            source=source, destination=destination)
        replies = [stmt.args.get('key') for stmt in dialog]
        self.assertIn('abcdefghij', replies)
        self.assertIn('klmnopqrst', replies)

    def test_generated_https_url_with_80_character_basename(self):
        basename = 'x' * 76 + '.txt'
        source = 'flash:/' + basename
        authority = ('https://abcdefghij:klmnopqrst@'
                     'pyats-0123456789abcdef0123456789abcdef.local:54321/')
        destination = authority + basename
        self.assertEqual(len('copy {} {}'.format(source, destination)), 254)
        self.assert_copy(source, destination, 'copy {} {}'.format(source, authority),
                         '/' + basename)

    def test_short_remote_urls_are_unchanged(self):
        for authority in ('https://abcdefghij:klmnopqrst@example.com:8443/',
                          'scp://abcdefghij@example.com:2222/'):
            with self.subTest(authority=authority):
                self.setUp()
                destination = authority + 'image.bin'
                self.assert_copy('flash:/image.bin', destination,
                                 'copy flash:/image.bin ' + destination, '/image.bin')

    def test_long_remote_urls_preserve_authority(self):
        for authority in ('https://abcdefghij:klmnopqrst@[2001:db8::10]:8443/',
                          'scp://abcdefghij@[2001:db8::10]:2222/',
                          'ftp://abcdefghij:klmnopqrst@example.com:2121/'):
            with self.subTest(authority=authority):
                self.setUp()
                path = 'directory/' * 20 + 'image.bin'
                destination = authority + '/' + path
                self.assertGreater(len('copy flash:/image.bin ' + destination), 253)
                self.assert_copy('flash:/image.bin', destination,
                                 'copy flash:/image.bin ' + authority, '/' + path)

    def test_vrf_suffix_counts_towards_cli_limit(self):
        authority = 'scp://abcdefghij@example.com:2222/'
        path = 'x' * (253 - len('copy flash:/image.bin ' + authority))
        destination = authority + path
        self.assertEqual(len('copy flash:/image.bin ' + destination), 253)
        self.assert_copy('flash:/image.bin', destination,
                         'copy flash:/image.bin ' + authority + ' vrf Mgmt-vrf',
                          '/' + path, vrf='Mgmt-vrf')

    def test_http_vrf_does_not_add_a_suffix_or_prematurely_shorten_url(self):
        for protocol in ('http', 'https'):
            with self.subTest(protocol=protocol):
                self.setUp()
                authority = protocol + '://abcdefghij:klmnopqrst@[2001:db8::10]:8443/'
                path = 'x' * (253 - len('copy flash:/image.bin ' + authority))
                destination = authority + path
                self.assert_copy('flash:/image.bin', destination,
                                 'copy flash:/image.bin ' + destination, '/' + path,
                                 vrf='Mgmt-vrf')

    def test_http_vrf_long_url_fallback_preserves_authority_without_suffix(self):
        for protocol in ('http', 'https'):
            with self.subTest(protocol=protocol):
                self.setUp()
                authority = protocol + '://abcdefghij:klmnopqrst@[2001:db8::10]:8443/'
                path = 'directory/' * 20 + 'image.bin'
                self.assert_copy('flash:/image.bin', authority + path,
                                 'copy flash:/image.bin ' + authority, '/' + path,
                                 vrf='Mgmt-vrf')

    def test_non_http_vrf_suffix_is_retained(self):
        for source in ('scp://abcdefghij@192.0.2.10/image.bin',
                       'ftp://abcdefghij:klmnopqrst@192.0.2.10/image.bin',
                       'tftp://192.0.2.10/image.bin'):
            with self.subTest(source=source):
                self.setUp()
                self.assert_copy(source, 'flash:/image.bin',
                                 'copy ' + source + ' flash:/image.bin vrf Mgmt-vrf',
                                 '/image.bin', vrf='Mgmt-vrf')
                self.device.api.get_interface_interfaces_under_vrf.assert_not_called()

    def test_long_local_destination_still_uses_filesystem(self):
        source = 'scp://abcdefghij@example.com:2222/' + 'x' * 180
        destination = 'bootflash:/directory/' + 'y' * 80
        self.assert_copy(source, destination, 'copy ' + source + ' bootflash:',
                         '/directory/' + 'y' * 80)

    def test_source_still_too_long_logs_warning(self):
        source = 'scp://abcdefghij@example.com:2222/' + 'x' * 254
        destination = 'flash:/image.bin'
        command = 'copy ' + source + ' flash:'
        with self.assertLogs('genie.libs.filetransferutils.plugins.iosxe.fileutils',
                             level='WARNING') as logs:
            self.assert_copy(source, destination, command, '/image.bin')
        self.assertIn('Command line might be too long ({} chars)'.format(len(command)),
                      logs.output[0])


class TestHttpsFileTransferConfig(unittest.TestCase):

    def setUp(self):
        self.device = Mock()
        self.device.os = 'iosxe'
        self.device.testbed = None
        self.device.device = self.device
        self.device.state_machine.current_state = 'enable'
        self.device.management = {'vrf': 'Mgmt-vrf'}
        self.device.execute.return_value = ''
        self.fu = FileUtils.from_device(self.device, protocol='https')
        self.fu.get_certificate_details = Mock(return_value=('PUBLIC PEM', 'unique.example'))
        self.fu.url_mapping['unique.example'] = '192.0.2.10'
        self.fu._ensure_temporary_transfer_route = Mock(return_value={'route': 'owned'})
        self.fu._remove_temporary_transfer_route = Mock()
        self.kwargs = dict(device=self.device, source='https://unique.example:8443/image.bin',
                           destination='flash:/image.bin', interface='GigabitEthernet1',
                           wait_after_restore=0)

    def assert_cleanup(self, host_owned=True, trustpoint_owned=True, vrf='Mgmt-vrf'):
        if trustpoint_owned:
            trustpoint = self.device.api.configure_trustpoint.call_args.kwargs['tp_name']
            self.assertRegex(trustpoint, r'^pyats_[0-9a-f]{32}$')
            self.device.api.unconfigure_trustpoint.assert_called_once_with(trustpoint)
        else:
            self.device.api.unconfigure_trustpoint.assert_not_called()
        if host_owned:
            self.device.api.unconfigure_ip_host.assert_called_once_with(
                hostname='unique.example', ip_address='192.0.2.10', vrf=vrf)
        else:
            self.device.api.unconfigure_ip_host.assert_not_called()
        self.fu._ensure_temporary_transfer_route.assert_called_once()
        self.fu._remove_temporary_transfer_route.assert_called_once_with(
            self.device, {'route': 'owned'})
        self.assertFalse(any(c.args[0].startswith('clock set')
                             for c in self.device.execute.call_args_list))
        self.assertEqual(self.device.configure.call_args_list, [
            call(['ip http client source-interface GigabitEthernet1']),
            call(['no ip http client source-interface GigabitEthernet1']),
        ])

    def test_copyfile_https(self):
        self.fu.get_server = Mock(return_value=None)
        self.fu.get_auth = Mock(return_value=('testbed-user', 'testbed-password'))
        result = self.fu.copyfile(**self.kwargs, username='generated-user',
                                  password='generated-password')
        self.assertEqual(result, '')
        copy_calls = [c for c in self.device.execute.call_args_list
                      if c.args[0].startswith('copy ')]
        self.assertEqual(len(copy_calls), 1)
        self.assertEqual(copy_calls[0].args[0],
                         'copy https://unique.example:8443/image.bin flash:/image.bin')
        dialog = copy_calls[0].kwargs['reply']
        replies = [stmt.args.get('key') for stmt in dialog]
        self.assertIn('generated-user', replies)
        self.assertIn('generated-password', replies)
        self.fu.get_auth.assert_not_called()
        self.device.api.configure_ip_host.assert_called_once_with(
            hostname='unique.example', ip_address='192.0.2.10', vrf=None)
        trustpoint = self.device.api.configure_trustpoint.call_args.kwargs['tp_name']
        self.device.api.configure_pki_authenticate_certificate.assert_called_once_with(
            'PUBLIC PEM', trustpoint)
        self.assertEqual(self.fu.url_mapping['unique.example'], '192.0.2.10')
        self.assert_cleanup(vrf=None)

    def test_configured_server_credentials_keep_precedence(self):
        self.fu.get_server = Mock(return_value='configured.example')
        self.fu.get_auth = Mock(return_value=('testbed-user', 'testbed-password'))
        self.fu.copyfile(**self.kwargs, username='generated-user',
                         password='generated-password')
        copy_call = next(c for c in self.device.execute.call_args_list
                         if c.args[0].startswith('copy '))
        replies = [stmt.args.get('key') for stmt in copy_call.kwargs['reply']]
        self.assertIn('testbed-user', replies)
        self.assertIn('testbed-password', replies)
        self.assertNotIn('generated-user', replies)
        self.assertNotIn('generated-password', replies)
        self.fu.get_auth.assert_called_once_with('configured.example', protocol=None)
        self.assert_cleanup(vrf=None)

    def test_copyfile_https_does_not_retry_http(self):
        def execute(command, **kwargs):
            if command.startswith('copy '):
                raise RuntimeError('HTTPS failed')
            return ''
        self.device.execute.side_effect = execute
        with self.assertRaisesRegex(RuntimeError, 'HTTPS failed'):
            self.fu.copyfile(**self.kwargs)
        self.assertEqual([c.args[0] for c in self.device.execute.call_args_list
                          if c.args[0].startswith('copy ')], [
            'copy https://unique.example:8443/image.bin flash:/image.bin'])
        self.assert_cleanup(vrf=None)

    def test_https_timeout_restores_vrf_config_without_http_retry(self):
        for wrapped in (False, True):
            for return_result in (False, True):
                with self.subTest(wrapped=wrapped, return_result=return_result):
                    self.setUp()
                    self.kwargs['vrf'] = 'Transfer-vrf'
                    self.device.api.get_interface_interfaces_under_vrf.return_value = ['GigabitEthernet1']
                    error = UniconTimeoutError('HTTPS timeout')
                    if wrapped:
                        error = SubCommandFailure('Command execution failed', error)

                    def execute(command, **kwargs):
                        if command.startswith('copy '):
                            raise error
                        return ''

                    self.device.execute.side_effect = execute
                    with self.assertRaises(TimeLimitExceededOnFileTransfer):
                        self.fu.copyfile(**self.kwargs, return_result=return_result)
                    self.assertEqual([c.args[0] for c in self.device.execute.call_args_list
                                      if c.args[0].startswith('copy ')], [
                        'copy https://unique.example:8443/image.bin flash:/image.bin'])
                    self.assert_cleanup(vrf='Transfer-vrf')

    def test_explicit_vrf_overrides_management_vrf(self):
        for vrf in ('Transfer-vrf', None):
            with self.subTest(vrf=vrf):
                self.setUp()
                self.kwargs['vrf'] = vrf
                with self.fu.file_transfer_config(**self.kwargs):
                    pass
                self.device.api.configure_ip_host.assert_called_once_with(
                    hostname='unique.example', ip_address='192.0.2.10', vrf=vrf)
                self.assert_cleanup(vrf=vrf)

    def test_explicit_vrf_existing_host_is_preserved(self):
        for vrf in ('Transfer-vrf', None):
            with self.subTest(vrf=vrf):
                self.setUp()
                self.kwargs['vrf'] = vrf
                host_prefix = ('ip host vrf Transfer-vrf unique.example'
                               if vrf else 'ip host unique.example')
                self.device.execute.side_effect = lambda command, **kw: (
                    'ip host vrf Mgmt-vrf unique.example 192.0.2.99\n'
                    + host_prefix + ' 192.0.2.10\n'
                    if '^ip host' in command else '')
                with self.fu.file_transfer_config(**self.kwargs):
                    pass
                self.device.api.configure_ip_host.assert_not_called()
                self.assert_cleanup(host_owned=False)

    def test_ipv6_host_uses_ipv6_cli_and_cleans_up(self):
        for vrf in ('Transfer-vrf', None):
            for failure in (None, 'host', 'certificate', 'transfer'):
                with self.subTest(vrf=vrf, failure=failure):
                    self.setUp()
                    self.kwargs['vrf'] = vrf
                    self.fu.url_mapping['unique.example'] = '2001:db8::10'
                    prefix = ('ipv6 host vrf Transfer-vrf unique.example'
                              if vrf else 'ipv6 host unique.example')
                    host_command = prefix + ' 2001:db8::10'
                    if failure == 'host':
                        def configure(commands):
                            if commands == [host_command]:
                                raise RuntimeError('host failed')
                        self.device.configure.side_effect = configure
                    elif failure == 'certificate':
                        self.device.api.configure_pki_authenticate_certificate.side_effect = (
                            RuntimeError('certificate failed'))
                    if failure:
                        with self.assertRaisesRegex(RuntimeError, failure + ' failed'):
                            with self.fu.file_transfer_config(**self.kwargs):
                                if failure == 'transfer':
                                    raise RuntimeError('transfer failed')
                                self.fail('setup must fail')
                    else:
                        with self.fu.file_transfer_config(**self.kwargs):
                            pass
                    self.device.execute.assert_any_call(
                        'show running-config | include ^ipv6 host')
                    self.assertEqual(self.device.configure.call_args_list, [
                        call(['ip http client source-interface GigabitEthernet1']),
                        call([host_command]),
                        call(['no ' + host_command]),
                        call(['no ip http client source-interface GigabitEthernet1']),
                    ])
                    self.device.api.configure_ip_host.assert_not_called()
                    self.device.api.unconfigure_ip_host.assert_not_called()
                    self.fu._remove_temporary_transfer_route.assert_called_once_with(
                        self.device, {'route': 'owned'})

    def test_ipv6_existing_host_is_preserved_and_conflicts_fail(self):
        self.kwargs['vrf'] = 'Transfer-vrf'
        self.fu.url_mapping['unique.example'] = '2001:db8::10'
        for address in ('2001:0db8:0:0:0:0:0:0010', '2001:db8::99'):
            with self.subTest(address=address):
                self.device.reset_mock()
                self.device.execute.side_effect = lambda command, **kw: (
                    'ipv6 host vrf Transfer-vrf unique.example {}\n'.format(address)
                    if '^ipv6 host' in command else '')
                if address.endswith('99'):
                    with self.assertRaisesRegex(ValueError, 'Conflicting IP host'):
                        with self.fu.file_transfer_config(**self.kwargs):
                            self.fail('copy must not start')
                else:
                    with self.fu.file_transfer_config(**self.kwargs):
                        pass
                self.assertEqual(self.device.configure.call_args_list, [
                    call(['ip http client source-interface GigabitEthernet1']),
                    call(['no ip http client source-interface GigabitEthernet1']),
                ])
                self.device.api.configure_ip_host.assert_not_called()
                self.device.api.unconfigure_ip_host.assert_not_called()

    def test_source_interface_restored_on_success_and_failure(self):
        for fail in (False, True):
            with self.subTest(fail=fail):
                self.setUp()
                self.device.execute.side_effect = lambda command, **kw: (
                    'ip http client source-interface Vlan1\n'
                    if 'source-interface' in command else '')
                try:
                    with self.fu.file_transfer_config(**self.kwargs):
                        if fail:
                            raise RuntimeError('transfer failed')
                except RuntimeError:
                    if not fail:
                        raise
                self.assertEqual(self.device.configure.call_args_list, [
                    call(['ip http client source-interface GigabitEthernet1']),
                    call(['no ip http client source-interface GigabitEthernet1',
                          'ip http client source-interface Vlan1']),
                ])
                self.fu._remove_temporary_transfer_route.assert_called_once()

    def test_setup_failure_cleans_partial_config(self):
        for api in ('configure_ip_host', 'configure_trustpoint',
                    'configure_pki_authenticate_certificate'):
            with self.subTest(api=api):
                self.setUp()
                getattr(self.device.api, api).side_effect = RuntimeError('setup failed')
                with self.assertRaisesRegex(RuntimeError, 'setup failed'):
                    with self.fu.file_transfer_config(**self.kwargs):
                        self.fail('copy must not start')
                self.assert_cleanup(trustpoint_owned=api != 'configure_ip_host')

    def test_certificate_failure_restores_interface_and_route(self):
        self.fu.get_certificate_details.side_effect = RuntimeError('certificate failed')
        with self.assertRaisesRegex(RuntimeError, 'certificate failed'):
            with self.fu.file_transfer_config(**self.kwargs):
                self.fail('copy must not start')
        self.assert_cleanup(host_owned=False, trustpoint_owned=False)

    def test_existing_host_is_not_changed_or_removed(self):
        self.device.execute.side_effect = lambda command, **kw: (
            'ip host vrf Mgmt-vrf unique.example 192.0.2.10\n'
            if '^ip host' in command else '')
        with self.fu.file_transfer_config(**self.kwargs):
            pass
        self.device.api.configure_ip_host.assert_not_called()
        self.assert_cleanup(host_owned=False)

    def test_conflicting_host_is_not_clobbered(self):
        self.device.execute.side_effect = lambda command, **kw: (
            'ip host vrf Mgmt-vrf unique.example 192.0.2.99\n'
            if '^ip host' in command else '')
        with self.assertRaisesRegex(ValueError, 'Conflicting IP host'):
            with self.fu.file_transfer_config(**self.kwargs):
                self.fail('copy must not start')
        self.device.api.configure_ip_host.assert_not_called()
        self.assert_cleanup(host_owned=False, trustpoint_owned=False)

    def test_cleanup_failure_does_not_skip_host_interface_or_route_cleanup(self):
        self.device.api.unconfigure_trustpoint.side_effect = RuntimeError('cleanup failed')
        with self.assertRaisesRegex(RuntimeError, 'cleanup failed'):
            with self.fu.file_transfer_config(**self.kwargs):
                pass
        self.assert_cleanup()

    def test_trustpoints_are_unique_per_transfer(self):
        for _ in range(2):
            with self.fu.file_transfer_config(**self.kwargs):
                pass
        names = [c.kwargs['tp_name']
                 for c in self.device.api.configure_trustpoint.call_args_list]
        self.assertEqual(len(set(names)), 2)
        self.assertEqual(self.device.api.unconfigure_trustpoint.call_args_list,
                         [call(name) for name in names])

    def test_non_https_uses_only_inherited_setup(self):
        self.kwargs['source'] = 'http://192.0.2.10/image.bin'
        with self.fu.file_transfer_config(**self.kwargs):
            pass
        self.fu.get_certificate_details.assert_not_called()
        self.device.api.configure_ip_host.assert_not_called()
        self.device.api.configure_trustpoint.assert_not_called()
        self.assert_cleanup(host_owned=False, trustpoint_owned=False)


class TestHttpVrfBinding(unittest.TestCase):
    def setUp(self):
        self.device = Mock()
        self.device.os = 'iosxe'
        self.device.device = self.device
        self.device.state_machine.current_state = 'enable'
        self.device.testbed = None
        self.device.management = {'interface': 'Gi0/0',
                                  'address': {'ipv4': '192.0.2.5/24'}}
        self.device.execute.return_value = ''
        self.device.api.get_interface_interfaces_under_vrf.return_value = ['Gi0/0', 'Gi0/1']
        self.device.api.get_mgmt_interface.return_value = 'Gi0/0'

    def copy(self, protocol='https', upload=False, **kwargs):
        self.fu = FileUtils.from_device(self.device, protocol=protocol)
        self.fu.get_auth = Mock(return_value=(None, None))
        if protocol == 'https':
            self.fu.get_certificate_details = Mock(return_value=('PUBLIC PEM', 'transfer.example'))
            self.fu.url_mapping['transfer.example'] = '192.0.2.10'
        remote = protocol + '://transfer.example:8444/index.html'
        source, destination = ('flash:/index.html', remote) if upload else (remote, 'flash:/index.html')
        self.fu.copyfile(source=source, destination=destination, device=kwargs.pop('device', self.device),
                         vrf='Mgmt-vrf', wait_after_restore=0, **kwargs)
        return 'copy ' + source + ' ' + destination

    def assert_no_config_or_copy(self):
        self.device.configure.assert_not_called()
        self.assertFalse(any(c.args[0].startswith('copy ') for c in self.device.execute.call_args_list))
        self.device.api.configure_ip_host.assert_not_called()
        self.device.api.configure_trustpoint.assert_not_called()

    def test_http_https_upload_download_verified_interface_selection(self):
        for protocol in ('http', 'https'):
            for upload in (False, True):
                for selection in ('explicit', 'exported', 'ipv4', 'ipv6-exported', 'ipv6-explicit'):
                    with self.subTest(protocol=protocol, upload=upload, selection=selection):
                        self.setUp()
                        options = {}
                        if selection.endswith('explicit'):
                            options['interface'] = 'Gi0/1'
                        if selection == 'ipv4':
                            del self.device.management['interface']
                        if selection.startswith('ipv6'):
                            self.device.management['address'] = {'ipv6': '2001:db8::5/64'}
                        expected_interface = 'GigabitEthernet0/1' if options else 'GigabitEthernet0/0'
                        command = self.copy(protocol, upload, **options)
                        self.device.execute.assert_any_call(command, timeout=300, reply=ANY,
                                                            error_pattern=ANY, prompt_recovery=True)
                        self.assertEqual(self.device.configure.call_args_list, [
                            call(['ip http client source-interface ' + expected_interface]),
                            call(['no ip http client source-interface ' + expected_interface]),
                        ])
                        self.device.api.get_interface_interfaces_under_vrf.assert_called_once_with(vrf='Mgmt-vrf')
                        if selection == 'ipv4':
                            self.device.api.get_mgmt_interface.assert_called_once_with(mgmt_ip='192.0.2.5')
                        else:
                            self.device.api.get_mgmt_interface.assert_not_called()

    def test_missing_invalid_or_wrong_vrf_interface_fails_before_changes(self):
        for case in ('wrong-vrf', 'empty-vrf-result', 'non-list-vrf-result', 'invalid-vrf-member',
                     'missing', 'ipv6-only', 'ipv6-under-ipv4', 'invalid-ipv4', 'ambiguous-ipv4', 'empty-interface',
                     'nonstring-interface', 'ambiguous-interface', 'injected-interface',
                     'lookup-none', 'lookup-ambiguous', 'lookup-error', 'vrf-parser-error'):
            with self.subTest(case=case):
                self.setUp()
                options = {}
                if case == 'wrong-vrf': self.device.api.get_interface_interfaces_under_vrf.return_value = ['Gi9']
                if case == 'empty-vrf-result': self.device.api.get_interface_interfaces_under_vrf.return_value = []
                if case == 'non-list-vrf-result': self.device.api.get_interface_interfaces_under_vrf.return_value = 'Gi0/0'
                if case == 'invalid-vrf-member': self.device.api.get_interface_interfaces_under_vrf.return_value = [None]
                if case in ('missing', 'ipv6-only', 'ipv6-under-ipv4', 'invalid-ipv4', 'ambiguous-ipv4', 'lookup-none', 'lookup-ambiguous', 'lookup-error'):
                    del self.device.management['interface']
                if case == 'missing': self.device.management['address'] = {}
                if case == 'ipv6-only': self.device.management['address'] = {'ipv6': '2001:db8::5/64'}
                if case == 'ipv6-under-ipv4': self.device.management['address'] = {'ipv4': '2001:db8::5/64'}
                if case == 'invalid-ipv4': self.device.management['address'] = {'ipv4': 'not-an-ip'}
                if case == 'ambiguous-ipv4': self.device.management['address'] = {'ipv4': ['192.0.2.5', '192.0.2.6']}
                if case == 'empty-interface': options['interface'] = ''
                if case == 'nonstring-interface': options['interface'] = 1
                if case == 'ambiguous-interface': options['interface'] = ['Gi0/0', 'Gi0/1']
                if case == 'injected-interface': options['interface'] = 'Gi0/0\nshutdown'
                if case == 'lookup-none': self.device.api.get_mgmt_interface.return_value = None
                if case == 'lookup-ambiguous': self.device.api.get_mgmt_interface.return_value = ['Gi0/0', 'Gi0/1']
                if case == 'lookup-error': self.device.api.get_mgmt_interface.side_effect = RuntimeError('lookup failed')
                if case == 'vrf-parser-error': self.device.api.get_interface_interfaces_under_vrf.side_effect = RuntimeError('parser failed')
                with self.assertRaises((ValueError, RuntimeError)):
                    self.copy(**options)
                self.assert_no_config_or_copy()

    def test_source_interface_ownership_absent_matching_and_different(self):
        for protocol in ('http', 'https'):
            for original in ('', 'ip http client source-interface GigabitEthernet0/0',
                             'ip http client source-interface Vlan1'):
                with self.subTest(protocol=protocol, original=original):
                    self.setUp()
                    self.device.execute.side_effect = lambda command, **kw: (
                        original if 'include ip http client source-interface' in command else '')
                    self.copy(protocol)
                    binding = 'ip http client source-interface GigabitEthernet0/0'
                    expected = [] if original == binding else [call([binding]), call(
                        ['no ' + binding] + ([original] if original else []))]
                    self.assertEqual(self.device.configure.call_args_list, expected)

    def test_partial_binding_failure_unwinds_and_prevents_copy(self):
        for protocol in ('http', 'https'):
            for original in ('', 'ip http client source-interface Vlan1'):
                with self.subTest(protocol=protocol, original=original):
                    self.setUp()
                    binding = 'ip http client source-interface GigabitEthernet0/0'
                    self.device.execute.side_effect = lambda command, **kw: (
                        original if 'include ip http client source-interface' in command else '')
                    def configure(commands):
                        if commands == [binding]: raise RuntimeError('partial binding failed')
                    self.device.configure.side_effect = configure
                    with self.assertRaisesRegex(RuntimeError, 'partial binding failed'):
                        self.copy(protocol)
                    self.assertEqual(self.device.configure.call_args_list, [call([binding]), call(
                        ['no ' + binding] + ([original] if original else []))])
                    self.assertFalse(any(c.args[0].startswith('copy ') for c in self.device.execute.call_args_list))
                    self.device.api.configure_trustpoint.assert_not_called()

    def test_binding_recovery_failure_still_removes_owned_route(self):
        owned_route = {'route': 'owned'}
        self.device.state_machine.current_state = 'config'
        self.device.configure.side_effect = TimeoutError('partial binding failed')
        base = 'genie.libs.filetransferutils.plugins.fileutils.FileUtils'
        with patch(base + '._ensure_temporary_transfer_route', return_value=owned_route), \
                patch(base + '._remove_temporary_transfer_route') as remove:
            with self.assertRaisesRegex(FileTransferConfigurationError, 'Unable to restore HTTP/S'):
                self.copy()
        remove.assert_called_once_with(self.device, owned_route)
        self.device.execute.assert_any_call('end', allow_state_change=True)
        self.assertEqual(self.device.configure.call_count, 1)
        self.assertFalse(any(c.args[0].startswith('copy ') for c in self.device.execute.call_args_list))

    def test_non_enable_after_setup_prevents_copy_and_restores_binding(self):
        def configure(commands):
            if self.device.configure.call_count == 1:
                self.device.state_machine.current_state = 'config'

        def execute(command, **kwargs):
            if command == 'end':
                self.device.state_machine.current_state = 'enable'
            return ''

        self.device.configure.side_effect = configure
        self.device.execute.side_effect = execute
        with self.assertRaisesRegex(FileTransferConfigurationError, 'not in enable mode'):
            self.copy()
        self.device.configure.assert_called_with(['no ip http client source-interface GigabitEthernet0/0'])
        self.assertFalse(any(c.args[0].startswith('copy ') for c in self.device.execute.call_args_list))

    def test_transfer_failure_restores_binding_without_fallback(self):
        for protocol in ('http', 'https'):
            with self.subTest(protocol=protocol):
                self.setUp()
                def execute(command, **kwargs):
                    if command.startswith('copy '): raise RuntimeError('transfer failed')
                    return ''
                self.device.execute.side_effect = execute
                with self.assertRaisesRegex(RuntimeError, 'transfer failed'):
                    self.copy(protocol)
                self.assertEqual(len([c for c in self.device.execute.call_args_list
                                      if c.args[0].startswith('copy ')]), 1)
                self.device.configure.assert_called_with(['no ip http client source-interface GigabitEthernet0/0'])

    def test_binding_cleanup_failure_propagates(self):
        for protocol in ('http', 'https'):
            with self.subTest(protocol=protocol):
                self.setUp()
                def configure(commands):
                    if commands[0].startswith('no ip http client'): raise RuntimeError('restore failed')
                self.device.configure.side_effect = configure
                with self.assertRaisesRegex(RuntimeError, 'restore failed'):
                    self.copy(protocol)
                self.assertEqual(len([c for c in self.device.execute.call_args_list
                                      if c.args[0].startswith('copy ')]), 1)
                if protocol == 'https':
                    self.device.api.unconfigure_trustpoint.assert_called_once()
                    self.device.api.unconfigure_ip_host.assert_called_once()

    def test_binding_snapshot_failure_prevents_copy(self):
        self.device.execute.side_effect = RuntimeError('snapshot failed')
        with self.assertRaisesRegex(RuntimeError, 'snapshot failed'):
            self.copy()
        self.assert_no_config_or_copy()

    def test_connection_wrapper_uses_actual_device_for_binding_and_copy(self):
        connection = Mock()
        connection.device = self.device
        command = self.copy(device=connection)
        self.device.execute.assert_any_call(command, timeout=300, reply=ANY,
                                            error_pattern=ANY, prompt_recovery=True)
        connection.execute.assert_not_called()
        connection.configure.assert_not_called()

    def test_generic_iosxe_http_copy_still_binds_source_interface(self):
        fu = IOSXEFileUtils(os='iosxe', device=self.device, _parent=True)
        fu.get_auth = Mock(return_value=(None, None))
        fu.copyfile(source='http://192.0.2.10/index.html', destination='flash:/index.html',
                    vrf='Mgmt-vrf', device=self.device, wait_after_restore=0)
        self.assertEqual(self.device.configure.call_args_list, [
            call(['ip http client source-interface GigabitEthernet0/0']),
            call(['no ip http client source-interface GigabitEthernet0/0']),
        ])

    def test_non_http_context_also_aborts_on_setup_failure(self):
        fu = FileUtils.from_device(self.device, protocol='scp')
        self.device.configure.side_effect = RuntimeError('legacy setup failed')
        with self.assertRaisesRegex(FileTransferConfigurationError, 'legacy setup failed'):
            with fu.file_transfer_config(device=self.device, interface='GigabitEthernet0/0',
                                         vrf='Mgmt-vrf', source='scp://192.0.2.10/index.html',
                                         destination='flash:/index.html'):
                self.fail('transfer must not run after prerequisite configuration fails')

    def test_http_vrf_structured_result_keeps_bare_copy_destination(self):
        fu = IOSXEFileUtils(os='iosxe', device=self.device, _parent=True)
        fu.get_auth = Mock(return_value=(None, None))
        output = '1012 bytes copied in 0.106 secs (9547 bytes/sec)'
        self.device.execute.side_effect = lambda command, **kw: output if command.startswith('copy ') else ''
        result = fu.copyfile(source='http://192.0.2.10/index.html', destination='flash:/index.html',
                             vrf='Mgmt-vrf', device=self.device, wait_after_restore=0, return_result=True)
        self.assertEqual(result['output'], output)
        self.assertEqual(result['resolved_destination'], 'flash:/index.html')
        self.assertFalse(result['verified'])
        self.assertEqual(result['status'], 'indeterminate')
        self.device.execute.assert_any_call('copy http://192.0.2.10/index.html flash:/index.html',
                                            timeout=300, reply=ANY, error_pattern=ANY, prompt_recovery=True)


class TestHttpsNamedSource(unittest.TestCase):
    hostname = 'transfer-test.example.invalid'
    address = '192.0.2.11'
    source = 'https://transfer-test.example.invalid:8444/index.html'

    @classmethod
    def setUpClass(cls):
        cls.key = ec.generate_private_key(ec.SECP256R1())

    def certificate(self, cn='localhost', dns_names=('transfer-test.example.invalid',)):
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)] if cn else [])
        now = datetime.now(timezone.utc)
        builder = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
                   .public_key(self.key.public_key()).serial_number(1)
                   .not_valid_before(now - timedelta(days=1))
                   .not_valid_after(now + timedelta(days=1)))
        if dns_names:
            builder = builder.add_extension(x509.SubjectAlternativeName(
                [x509.DNSName(name) for name in dns_names] +
                [x509.IPAddress(ipaddress.ip_address(self.address))]), critical=cn is None)
        return builder.sign(self.key, hashes.SHA256()).public_bytes(
            serialization.Encoding.PEM).decode()

    def setUp(self):
        self.device = Mock()
        self.device.os = 'iosxe'
        self.device.testbed = None
        self.device.device = self.device
        self.device.state_machine.current_state = 'enable'
        self.device.management = {'vrf': 'Mgmt-vrf', 'interface': 'GigabitEthernet1'}
        self.device.api.get_interface_interfaces_under_vrf.return_value = ['Gi1']
        self.device.execute.return_value = ''
        self.pem = self.certificate()
        self.device.api.get_server_certificate_pem.return_value = self.pem
        self.fu = FileUtils.from_device(self.device, protocol='https')
        self.fu.get_auth = Mock(return_value=(None, None))
        self.fu._ensure_temporary_transfer_route = Mock(return_value={'route': 'owned'})
        self.fu._remove_temporary_transfer_route = Mock()
        self.kwargs = dict(device=self.device, source=self.source,
                           destination='flash:/index.html', vrf='Mgmt-vrf',
                           interface='GigabitEthernet1', wait_after_restore=0)
        resolver = patch('socket.getaddrinfo')
        self.resolve = resolver.start()
        self.addCleanup(resolver.stop)
        self.resolve.return_value = [(socket.AF_INET, socket.SOCK_STREAM, 6, '',
                                      (self.address, 8444))]

    def assert_host(self, address):
        config = dict(hostname=self.hostname, ip_address=address, vrf='Mgmt-vrf')
        self.device.api.configure_ip_host.assert_called_once_with(**config)
        self.device.api.unconfigure_ip_host.assert_called_once_with(**config)
        trustpoint = self.device.api.configure_trustpoint.call_args.kwargs['tp_name']
        self.device.api.configure_pki_authenticate_certificate.assert_called_once_with(
            self.pem.strip(), trustpoint)
        self.device.api.unconfigure_trustpoint.assert_called_once_with(trustpoint)

    def assert_transport_cleanup(self):
        self.assertEqual(self.device.configure.call_args_list, [
            call(['ip http client source-interface GigabitEthernet1']),
            call(['no ip http client source-interface GigabitEthernet1']),
        ])
        self.fu._remove_temporary_transfer_route.assert_called_once_with(
            self.device, {'route': 'owned'})

    def test_named_source_preserves_san_and_configures_literal_ip(self):
        self.assertEqual(self.fu.validate_and_update_url(self.source, device=self.device),
                         self.source)
        self.fu.copyfile(**self.kwargs)
        self.device.execute.assert_any_call('copy ' + self.source +
                                           ' flash:/index.html',
                                           timeout=300, reply=ANY,
                                           error_pattern=ANY, prompt_recovery=True)
        self.assert_host(self.address)
        self.assert_transport_cleanup()
        self.device.api.get_server_certificate_pem.assert_called_once_with(self.hostname, 8444)
        self.resolve.assert_called_once_with(self.hostname, 8444, type=socket.SOCK_STREAM)
        self.assertEqual(self.fu.url_mapping, {})

    def test_dns_san_exact_match_is_case_insensitive(self):
        self.device.api.get_server_certificate_pem.return_value = self.certificate(
            dns_names=('TRANSFER-TEST.EXAMPLE.INVALID',))
        self.assertEqual(self.fu.validate_and_update_url(self.source, device=self.device),
                         self.source)

    def test_named_source_host_config_uses_literal_ip(self):
        with self.fu.file_transfer_config(**self.kwargs):
            pass
        self.assert_host(self.address)
        self.assert_transport_cleanup()

    def test_mapped_ip_wins_dns_and_keeps_original_san_identity(self):
        self.fu.url_mapping.update({self.hostname: '192.0.2.10',
                                    '192.0.2.10': self.address})
        self.assertEqual(self.fu.validate_and_update_url(self.source, device=self.device),
                         self.source)
        with self.fu.file_transfer_config(**self.kwargs):
            pass
        self.device.api.get_server_certificate_pem.assert_called_once_with(self.address, 8444)
        self.resolve.assert_not_called()
        self.assert_host('192.0.2.10')
        self.assert_transport_cleanup()
        self.assertEqual(self.fu.url_mapping, {self.hostname: '192.0.2.10',
                                             '192.0.2.10': self.address})

    def test_san_route_preserves_controller_fetch_and_device_address(self):
        from genie.libs.sdk.apis.server_route_lookup import find_server_ip_for_device_ip

        server = AttrDict(address=self.address, server=self.hostname,
                          interfaces=AttrDict(device=AttrDict(ipv4='192.0.2.10/24')),
                          management=AttrDict(routes=AttrDict(ipv4=[
                              dict(subnet='10.1.0.0/16', interface='device')])))
        self.device.testbed = AttrDict(servers=AttrDict(controller=server))
        self.device.management['address'] = {'ipv4': '10.1.5.10/16'}
        self.device.api.find_server_ip_for_device_ip.side_effect = (
            lambda *args, **kwargs: find_server_ip_for_device_ip(self.device, *args, **kwargs))
        for route_ip in ('192.0.2.10', '192.0.2.10', '192.0.2.11', '192.0.2.10'):
            with self.subTest(route_ip=route_ip):
                self.device.reset_mock()
                self.fu._ensure_temporary_transfer_route.reset_mock()
                self.fu._remove_temporary_transfer_route.reset_mock()
                server.interfaces.device.ipv4 = route_ip + '/24'
                self.fu.get_certificate_details.cache_clear()
                url = self.fu.validate_and_update_url(self.source, device=self.device)
                self.assertEqual(url, self.source)
                self.assertEqual(self.fu._resolve_server_route_url(url, device=self.device),
                                 self.source)
                with self.fu.file_transfer_config(**self.kwargs):
                    pass
                self.assert_host(route_ip)
                self.assert_transport_cleanup()
                self.resolve.assert_not_called()
                self.device.api.find_server_ip_for_device_ip.assert_called_once_with(
                    '10.1.5.10', self.device.testbed.servers, server_hostname=self.hostname)
                self.assertEqual(self.fu.url_mapping[self.hostname], route_ip)
                for requested, identity in ((self.hostname, self.hostname), (route_ip, 'localhost')):
                    self.fu.get_certificate_details.cache_clear()
                    self.assertEqual(self.fu.get_certificate_details(self.device, requested, 8444),
                                     (self.pem.strip(), identity))
                self.assertTrue(all(c.args == (self.hostname, 8444) for c in
                                    self.device.api.get_server_certificate_pem.call_args_list))

    def test_ipv6_literal_mapping_is_normalized_without_dns(self):
        self.fu.url_mapping[self.hostname] = '2001:0db8:0:0:0:0:0:0010'
        with self.fu.file_transfer_config(**self.kwargs):
            pass
        self.resolve.assert_not_called()
        command = 'ipv6 host vrf Mgmt-vrf transfer-test.example.invalid 2001:db8::10'
        self.assertEqual(self.device.configure.call_args_list, [
            call(['ip http client source-interface GigabitEthernet1']),
            call([command]), call(['no ' + command]),
            call(['no ip http client source-interface GigabitEthernet1']),
        ])
        self.device.api.configure_ip_host.assert_not_called()
        self.device.api.unconfigure_ip_host.assert_not_called()

    def test_dns_ipv6_result_is_normalized(self):
        self.resolve.return_value = [(socket.AF_INET6, socket.SOCK_STREAM, 6, '',
                                     ('2001:0db8:0:0:0:0:0:0010', 8444, 0, 0))]
        with self.fu.file_transfer_config(**self.kwargs):
            pass
        command = 'ipv6 host vrf Mgmt-vrf transfer-test.example.invalid 2001:db8::10'
        self.device.configure.assert_any_call([command])
        self.device.configure.assert_any_call(['no ' + command])
        self.device.api.configure_ip_host.assert_not_called()

    def test_legacy_cn_fallback_for_ip_or_nonmatching_san(self):
        for hostname, dns_names in ((self.address, (self.hostname,)),
                                    (self.hostname, ()),
                                    (self.hostname, ('not-transfer-test.example.invalid',)),
                                    ('a.example.com', ('*.example.com',))):
            with self.subTest(hostname=hostname, dns_names=dns_names):
                self.device.api.get_server_certificate_pem.return_value = self.certificate(
                    dns_names=dns_names)
                self.fu.get_certificate_details.cache_clear()
                self.assertEqual(self.fu.get_certificate_details(self.device, hostname, 8444)[1],
                                 'localhost')

    def test_san_without_common_name(self):
        self.device.api.get_server_certificate_pem.return_value = self.certificate(cn=None)
        self.assertEqual(self.fu.validate_and_update_url(self.source, device=self.device),
                         self.source)

    def test_mapped_san_without_common_name(self):
        self.device.api.get_server_certificate_pem.return_value = self.certificate(cn=None)
        self.fu.url_mapping[self.hostname] = self.address
        self.assertEqual(self.fu.get_certificate_details(self.device, self.hostname, 8444)[1],
                         self.hostname)

    def test_no_matching_san_or_common_name_fails(self):
        self.device.api.get_server_certificate_pem.return_value = self.certificate(
            cn=None, dns_names=('another.example',))
        with self.assertRaisesRegex(ValueError, 'no matching DNS SAN or Common Name'):
            self.fu.get_certificate_details(self.device, self.hostname, 8444)

    def test_dns_failure_has_no_host_or_trust_side_effects(self):
        self.resolve.side_effect = socket.gaierror('Name lookup failed')
        with self.assertRaisesRegex(ValueError, 'Could not resolve HTTPS server address'):
            with self.fu.file_transfer_config(**self.kwargs):
                self.fail('copy must not start')
        self.device.api.configure_ip_host.assert_not_called()
        self.device.api.unconfigure_ip_host.assert_not_called()
        self.device.api.configure_trustpoint.assert_not_called()
        self.device.api.unconfigure_trustpoint.assert_not_called()
        self.device.api.configure_pki_authenticate_certificate.assert_not_called()
        self.device.execute.assert_called_once_with(
            'show running-config | include ip http client source-interface')
        self.assert_transport_cleanup()

    def test_certificate_mapping_cycle_fails_before_fetch(self):
        self.fu.url_mapping.update({self.hostname: self.address, self.address: self.hostname})
        with self.assertRaisesRegex(ValueError, 'Cyclic certificate address mapping'):
            self.fu.get_certificate_details(self.device, self.hostname, 8444)
        self.device.api.get_server_certificate_pem.assert_not_called()


if __name__ == '__main__':
    unittest.main()

# vim: ft=python et sw=4
