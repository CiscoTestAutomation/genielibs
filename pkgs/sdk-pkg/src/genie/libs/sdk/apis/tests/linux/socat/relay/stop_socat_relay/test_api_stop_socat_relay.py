import os
import shutil
import subprocess
import unittest
from enum import IntEnum
from unittest.mock import ANY, Mock
from pyats.topology import loader
from genie.libs.sdk.apis.linux.socat.relay import stop_socat_relay


class TestStopSocatRelay(unittest.TestCase):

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

    def test_stop_socat_relay(self):
        result = stop_socat_relay(self.device, '3240462')
        expected_output = None
        self.assertEqual(result, expected_output)

    def test_stop_socat_relay_invalid_pid(self):
        for pid in ('1234; reboot', '-1', 0, None):
            with self.subTest(pid=pid):
                with self.assertRaises(ValueError):
                    stop_socat_relay(self.device, pid)


class TestStopSocatRelayPidValidation(unittest.TestCase):

    def test_ambiguous_pids_are_rejected_without_executing(self):
        # True would become 'kill 1' and 1.9 'kill 1' under int() coercion.
        for pid in (True, False, 1.9, 12.0, '1_234', ' 1234', '1234 ',
                    '1234\n', '+1234', '01234', '0x10', '1e3', b'1234',
                    -1, 0, '', None):
            with self.subTest(pid=pid):
                device = Mock()
                with self.assertRaises(ValueError):
                    stop_socat_relay(device, pid)
                with self.assertRaises(ValueError):
                    stop_socat_relay(device, pid, remote_ip='10.28.88.99',
                                     remote_port=80)
                device.execute.assert_not_called()

    def test_valid_pids(self):
        class Pid(IntEnum):
            SOCAT = 3240462

        for pid in (3240462, '3240462', Pid.SOCAT):
            with self.subTest(pid=pid):
                device = Mock()
                stop_socat_relay(device, pid)
                device.execute.assert_called_once_with('kill 3240462',
                                                       reply=ANY)


class TestStopSocatRelayOwnership(unittest.TestCase):

    def test_kill_is_guarded_by_relay_command_line(self):
        device = Mock()
        stop_socat_relay(device, '3240462', remote_ip='10.28.88.99',
                         remote_port=80, protocol='TCP4')
        device.execute.assert_called_once_with(
            "[ \"$(tr '\\0' ' ' 2>/dev/null <\"/proc/3240462/cmdline\")\" = "
            "'socat TCP4-LISTEN:0,reuseaddr,fork TCP4:10.28.88.99:80 ' ] "
            "&& kill 3240462",
            reply=ANY)

    def test_invalid_relay_target(self):
        device = Mock()
        for target in ({'remote_ip': '1.1.1.1; reboot', 'remote_port': 80},
                       {'remote_ip': '1.1.1.1', 'remote_port': '80; reboot'},
                       {'remote_ip': '1.1.1.1'},
                       {'remote_port': 80},
                       {'remote_ip': 'fe80::1%$(reboot)', 'remote_port': 80,
                        'protocol': 'TCP6'},
                       {'remote_ip': 'fe80::1%`reboot`', 'remote_port': 80,
                        'protocol': 'TCP6'},
                       {'remote_ip': 'fe80::1%a;reboot', 'remote_port': 80,
                        'protocol': 'TCP6'},
                       {'remote_ip': 'host.example.com\nreboot',
                        'remote_port': 80}):
            with self.subTest(target=target):
                with self.assertRaises(ValueError):
                    stop_socat_relay(device, 1234, **target)
        device.execute.assert_not_called()


class _ShellDevice:
    """Runs commands in a local shell, standing in for the proxy connection."""

    def execute(self, command, **kwargs):
        return subprocess.run(['bash', '-c', command], capture_output=True,
                              text=True).stdout


@unittest.skipUnless(os.path.isdir('/proc/self'), 'requires Linux /proc')
class TestStopSocatRelayReusedPid(unittest.TestCase):

    def _wait_exit(self, proc):
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            return False
        return True

    def test_exited_relay_is_a_quiet_no_op(self):
        # Unicon's Linux error patterns match "No such file or directory", so
        # the ownership check must not print it for a PID that has exited.
        gone = subprocess.Popen(['true'])
        gone.wait()
        device = Mock()
        stop_socat_relay(device, gone.pid, remote_ip='127.0.0.1',
                         remote_port=9, protocol='TCP4')
        command = device.execute.call_args.args[0]
        result = subprocess.run(['bash', '-c', command], capture_output=True,
                                text=True)
        self.assertEqual(result.stderr, '')
        self.assertNotEqual(result.returncode, 0)

    def test_reused_pid_is_not_killed(self):
        # The relay has exited and its PID now belongs to an unrelated command.
        other = subprocess.Popen(['sleep', '60'])
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        stop_socat_relay(_ShellDevice(), other.pid, remote_ip='127.0.0.1',
                         remote_port=9, protocol='TCP4')
        self.assertIsNone(other.poll())

    @unittest.skipUnless(shutil.which('socat'), 'requires socat')
    def test_matching_relay_is_killed(self):
        relay = subprocess.Popen(
            ['socat', 'TCP4-LISTEN:0,reuseaddr,fork', 'TCP4:127.0.0.1:9'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        self.addCleanup(relay.wait)
        self.addCleanup(relay.kill)
        stop_socat_relay(_ShellDevice(), relay.pid, remote_ip='127.0.0.1',
                         remote_port=9, protocol='TCP4')
        self.assertTrue(self._wait_exit(relay))
