import os
import re
import shutil
import subprocess
import tempfile
import unittest
from enum import IntEnum
from unittest.mock import Mock, patch
from pyats.topology import loader
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.linux.socat.relay import (
    socat_relay, start_socat_relay)
from genie.libs.sdk.libs.utils.utils import (
    get_socat_relay_args, get_socat_relay_owner_check)

TOKEN = '0123abcd'
PID_FILE = f'/tmp/genie-socat-{TOKEN}.pid'
ARGS = 'TCP4-LISTEN:0,reuseaddr,fork TCP4:10.28.88.99:4005'
LAUNCH = ('command -v socat >/dev/null 2>&1 || echo "socat: command" "not found"; '
          f'socat {ARGS} </dev/null >/dev/null 2>&1 & '
          f'printf "%s %s\\n" {TOKEN} "$!" > {PID_FILE}')
CLEANUP = (f'p=$(sed -n "s/^{TOKEN} //p" {PID_FILE} 2>/dev/null); '
           f'[ -n "$p" ] && '
           f'[ "$(tr \'\\0\' \' \' 2>/dev/null <"/proc/$p/cmdline")" = \'socat {ARGS} \' ] && '
           f'kill "$p"; '
           f'rm -f {PID_FILE}')
# Values that must be rejected before anything runs on the proxy.
SHELL_INJECTION_ADDRESSES = (
    'fe80::1%$(id)', 'fe80::1%`id`', 'fe80::1%a;b', 'fe80::1%a|b',
    'fe80::1%a&&b', 'fe80::1%a b', "fe80::1%a'b", 'fe80::1%a\nb',
    'fe80::1%a\n', 'host.example.com\n', 'host.example.com\nreboot',
)


def probe(pid):
    return (f"tr '\\0' ' ' </proc/{pid}/cmdline; echo; "
            f'netstat -anp 2>/dev/null | grep -w {pid}/socat')


def relay_output(pid, port, args=ARGS):
    return (f'socat {args} \n'
            f'tcp 0 0 0.0.0.0:{port} 0.0.0.0:* LISTEN {pid}/socat')


@patch('genie.libs.sdk.apis.linux.socat.relay.sleep')
@patch('genie.libs.sdk.apis.linux.socat.relay.uuid.uuid4',
       return_value=Mock(hex=TOKEN))
class TestSocatRelay(unittest.TestCase):

    @classmethod
    def setUpClass(self):
        testbed = f"""
        devices:
          linux-server:
            connections:
              defaults:
                class: unicon.Unicon
              a:
                command: mock_device_cli --os linux --mock_data_dir {os.path.dirname(__file__)}/mock_data --state connect
                protocol: unknown
            os: linux
            platform: linux
            type: linux
        """
        self.testbed = loader.load(testbed)
        self.device = self.testbed.devices['linux-server']
        self.device.connect(
            learn_hostname=True,
            init_config_commands=[],
            init_exec_commands=[]
        )

    def test_socat_relay(self, _uuid, _sleep):
        result = socat_relay(self.device, '10.28.88.99', '80', 'TCP4')
        self.assertEqual(result, 42899)


@patch('genie.libs.sdk.apis.linux.socat.relay.sleep')
@patch('genie.libs.sdk.apis.linux.socat.relay.uuid.uuid4',
       return_value=Mock(hex=TOKEN))
class TestSocatRelayOwnership(unittest.TestCase):

    def _device(self, responses):
        device = Mock()
        device.execute.side_effect = lambda cmd, **kw: responses.get(cmd, '')
        return device

    def _commands(self, device):
        return [c.args[0] for c in device.execute.call_args_list]

    def test_stale_output_with_other_valid_pid_is_ignored(self, _uuid, _sleep):
        device = self._device({
            LAUNCH: '[1] 1111\r\nSOCAT_PID=1111',
            f'cat {PID_FILE}': f'{TOKEN} 2222',
            probe(1111): relay_output(1111, 40000),
            probe(2222): relay_output(2222, 42899),
        })
        self.assertEqual(start_socat_relay(device, '10.28.88.99', '4005'),
                         (42899, 2222))
        commands = self._commands(device)
        self.assertFalse([c for c in commands if '1111' in c])
        self.assertEqual(commands[-1], f'rm -f {PID_FILE}')

    def test_identical_concurrent_relays_are_not_touched(self, _uuid, _sleep):
        device = self._device({
            f'cat {PID_FILE}': f'{TOKEN} 3333',
            probe(3333): relay_output(3333, 42899),
            probe(4444): relay_output(4444, 41000),
        })
        self.assertEqual(start_socat_relay(device, '10.28.88.99', '4005'),
                         (42899, 3333))
        for command in self._commands(device):
            self.assertNotIn('4444', command)
            self.assertNotIn('pgrep', command)
            self.assertNotIn('pkill', command)

    def test_output_lagging_one_command_behind(self, _uuid, _sleep):
        # Mirrors a real proxy shell: '\r\n\r' line breaks, output one command late.
        responses = {
            f'cat {PID_FILE}': f'cat {PID_FILE}\r\n\r{TOKEN} 3240462',
            probe(3240462): '\r\n\r'.join(
                relay_output(3240462, 42899).splitlines()),
        }
        previous = ['']

        def execute(cmd, **kwargs):
            output, previous[0] = previous[0], responses.get(cmd, '')
            return output

        device = Mock()
        device.execute.side_effect = execute
        self.assertEqual(start_socat_relay(device, '10.28.88.99', '4005'),
                         (42899, 3240462))

    def test_pid_for_other_command_line_is_rejected(self, _uuid, _sleep):
        device = self._device({
            f'cat {PID_FILE}': f'{TOKEN} 5555',
            probe(5555): relay_output(
                5555, 42899,
                args='TCP4-LISTEN:0,reuseaddr,fork TCP4:10.28.88.99:40053'),
        })
        self.assertIsNone(start_socat_relay(device, '10.28.88.99', '4005'))
        commands = self._commands(device)
        # 5555 is never killed directly; cleanup kills only an exact command-line match.
        self.assertFalse([c for c in commands if c.startswith('kill')])
        self.assertEqual(commands[-1], CLEANUP)

    def test_setup_failure_kills_only_this_launch(self, _uuid, _sleep):
        device = self._device({})
        self.assertIsNone(socat_relay(device, '10.28.88.99', '4005'))
        self.assertEqual(self._commands(device)[-1], CLEANUP)
        for command in self._commands(device):
            self.assertNotIn('pkill', command)

    def test_scoped_ipv6_target_is_shell_quoted(self, _uuid, _sleep):
        args = 'TCP6-LISTEN:0,reuseaddr,fork TCP6:[fe80::1%eth0.10]:69'
        device = self._device({
            f'cat {PID_FILE}': f'{TOKEN} 6666',
            probe(6666): (f'socat {args} \n'
                          f'tcp6 0 0 :::42899 :::* LISTEN 6666/socat'),
        })
        self.assertEqual(
            start_socat_relay(device, 'fe80::1%eth0.10', 69, 'TCP6'),
            (42899, 6666))
        self.assertEqual(
            self._commands(device)[0],
            'command -v socat >/dev/null 2>&1 || echo "socat: command" "not found"; '
            "socat TCP6-LISTEN:0,reuseaddr,fork 'TCP6:[fe80::1%eth0.10]:69' "
            '</dev/null >/dev/null 2>&1 & '
            f'printf "%s %s\\n" {TOKEN} "$!" > {PID_FILE}')

    def test_shell_metacharacters_are_rejected(self, _uuid, _sleep):
        for remote_ip in SHELL_INJECTION_ADDRESSES:
            with self.subTest(remote_ip=remote_ip):
                device = Mock()
                with self.assertRaises(ValueError):
                    start_socat_relay(device, remote_ip, 69, 'TCP6')
                with self.assertRaises(ValueError):
                    socat_relay(device, remote_ip, 69, 'TCP6')
                device.execute.assert_not_called()


@patch('genie.libs.sdk.apis.linux.socat.relay.sleep')
@patch('genie.libs.sdk.apis.linux.socat.relay.uuid.uuid4',
       return_value=Mock(hex=TOKEN))
class TestSocatRelayMissingSocat(unittest.TestCase):

    def _launch_command(self):
        device = Mock()
        device.execute.return_value = ''
        start_socat_relay(device, '10.28.88.99', '4005')
        return device.execute.call_args_list[0].args[0]

    def _run_launch(self, command, path):
        # The PID file goes to a private directory so the test leaves nothing in /tmp.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        command = command.replace('/tmp/', f'{tmp.name}/')
        return subprocess.run([shutil.which('bash'), '-c', command],
                              capture_output=True, text=True,
                              env={'PATH': path}), tmp.name

    def test_missing_socat_is_reported(self, _uuid, _sleep):
        command = self._launch_command()
        # unicon may leave the command echo in the output, so the command
        # itself must not match the error pattern.
        self.assertIsNone(re.search('command not found', command))
        result, _ = self._run_launch(command, '/nonexistent')
        self.assertIn('socat: command not found', result.stdout)

    @unittest.skipUnless(shutil.which('socat'), 'requires socat')
    def test_present_socat_check_is_silent(self, _uuid, _sleep):
        command = self._launch_command()
        path = os.path.dirname(shutil.which('socat')) + ':/usr/bin:/bin'
        result, tmp = self._run_launch(command, path)
        with open(f'{tmp}/genie-socat-{TOKEN}.pid') as f:
            pid = int(f.read().split()[1])
        self.addCleanup(lambda: subprocess.run(['kill', str(pid)]))
        self.assertEqual(result.stdout, '')

    def test_missing_socat_cause_is_logged_and_cleaned_up(self, _uuid, _sleep):
        device = Mock()

        def execute(cmd, **kwargs):
            if cmd.startswith('command -v socat'):
                raise SubCommandFailure('socat: command not found')
            return ''

        device.execute.side_effect = execute
        with self.assertLogs('genie.libs.sdk.apis.linux.socat.relay',
                             'ERROR') as logs:
            self.assertIsNone(start_socat_relay(device, '10.28.88.99', '4005'))
        self.assertIn('socat: command not found',
                      str(logs.records[0].exc_info[1]))
        self.assertEqual(device.execute.call_args_list[-1].args[0], CLEANUP)


class TestSocatArgs(unittest.TestCase):

    def test_valid_values(self):
        self.assertEqual(get_socat_relay_args('10.28.88.99', '80', 'tcp4'),
                         'TCP4-LISTEN:0,reuseaddr,fork TCP4:10.28.88.99:80')
        self.assertEqual(get_socat_relay_args('2001:db8::1', 69, 'UDP6'),
                         'UDP6-LISTEN:0,reuseaddr,fork UDP6:[2001:db8::1]:69')
        self.assertEqual(get_socat_relay_args('tftp-server.cisco.com', 443, 'TCP4'),
                         'TCP4-LISTEN:0,reuseaddr,fork TCP4:tftp-server.cisco.com:443')
        self.assertEqual(get_socat_relay_args('fileserver.example.com.', 80, 'TCP4'),
                         'TCP4-LISTEN:0,reuseaddr,fork TCP4:fileserver.example.com.:80')
        self.assertEqual(get_socat_relay_args('pdu_rack1.lab_net', 161, 'UDP4'),
                         'UDP4-LISTEN:0,reuseaddr,fork UDP4:pdu_rack1.lab_net:161')
        self.assertEqual(get_socat_relay_args('fe80::1%eth0', 69, 'UDP6'),
                         'UDP6-LISTEN:0,reuseaddr,fork UDP6:[fe80::1%eth0]:69')
        self.assertEqual(get_socat_relay_args('fe80::1%2', 69, 'UDP6'),
                         'UDP6-LISTEN:0,reuseaddr,fork UDP6:[fe80::1%2]:69')
        self.assertEqual(get_socat_relay_args('10.28.88.99', 80),
                         'TCP4-LISTEN:0,reuseaddr,fork TCP4:10.28.88.99:80')

    def test_invalid_values(self):
        invalid = [
            ('10.28.88.99', 80, 'TCP4;reboot'),
            ('10.28.88.99', 80, 'SCTP4'),
            ('10.28.88.99;rm -rf /', 80, 'TCP4'),
            ('$(id)', 80, 'TCP4'),
            ('host name', 80, 'TCP4'),
            ('host..example.com', 80, 'TCP4'),
            ('host.example.com..', 80, 'TCP4'),
            ('.', 80, 'TCP4'),
            ('10.28.88.99', 0, 'TCP4'),
            ('10.28.88.99', 65536, 'TCP4'),
            ('10.28.88.99', '80;id', 'TCP4'),
            ('10.28.88.99', None, 'TCP4'),
            ('10.28.88.99', True, 'TCP4'),
            ('10.28.88.99', 80.9, 'TCP4'),
            ('10.28.88.99', '80\n', 'TCP4'),
            ('10.28.88.99', ' 80', 'TCP4'),
        ] + [(ip, 80, 'TCP6') for ip in SHELL_INJECTION_ADDRESSES]
        for remote_ip, remote_port, protocol in invalid:
            with self.subTest(remote_ip=remote_ip, remote_port=remote_port,
                              protocol=protocol):
                device = Mock()
                with self.assertRaises(ValueError):
                    start_socat_relay(device, remote_ip, remote_port, protocol)
                device.execute.assert_not_called()

    def test_int_subclass_port(self):
        class Port(IntEnum):
            HTTP = 80

        self.assertEqual(get_socat_relay_args('10.28.88.99', Port.HTTP),
                         'TCP4-LISTEN:0,reuseaddr,fork TCP4:10.28.88.99:80')


class TestSocatRelayOwnerCheck(unittest.TestCase):

    def test_valid_pids(self):
        for pid, ref in ((1234, '1234'), ('1234', '1234'), ('$p', '$p')):
            with self.subTest(pid=pid):
                self.assertEqual(
                    get_socat_relay_owner_check(pid, ARGS),
                    f"[ \"$(tr '\\0' ' ' 2>/dev/null <\"/proc/{ref}/cmdline\")\" = "
                    f"'socat {ARGS} ' ]")

    def test_invalid_pids(self):
        for pid in ('1$(id)', '$q', '1234;id', True, 0, -1, 1.5, None, ''):
            with self.subTest(pid=pid):
                with self.assertRaises(ValueError):
                    get_socat_relay_owner_check(pid, ARGS)
