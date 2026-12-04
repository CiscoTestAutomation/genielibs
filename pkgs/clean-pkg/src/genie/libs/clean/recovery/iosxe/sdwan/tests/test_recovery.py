import unittest
import shlex
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from unicon.core.errors import (
    UniconAuthenticationError, TimeoutError as UniconTimeoutError)
from unicon.eal.expect import Spawn
from unicon.plugins.generic.settings import GenericSettings

from genie.libs.clean.recovery.iosxe.sdwan.recovery import recovery_worker


class TestRecoveryWorker(unittest.TestCase):

    @patch('genie.libs.clean.recovery.iosxe.sdwan.recovery.time.sleep')
    @patch('genie.libs.clean.recovery.iosxe.sdwan.recovery.BreakBootDialog')
    @patch('genie.libs.clean.recovery.iosxe.sdwan.recovery.Spawn')
    def test_break_callbacks_preserve_existing_argument_order(
            self, spawn_cls, break_dialog_cls, sleep):
        device = SimpleNamespace(
            name='Router', hostname='Router', instantiate=Mock(),
            cli=SimpleNamespace(settings={}, context={}))

        recovery_worker(
            start='telnet 127.0.0.1 0000', device=device,
            console_activity_pattern=r'\.{3,}',
            console_breakboot_char='\x03', break_count=1,
            grub_activity_pattern='GRUB', grub_breakboot_char='c')

        console_stmt, grub_stmt = [
            call.args[0] for call in
            break_dialog_cls.return_value.add_statement.call_args_list]
        console_spawn, grub_spawn = Mock(), Mock()

        console_stmt.action(console_spawn, 1, '\x03', session={})
        grub_stmt.action(grub_spawn, 'c', session={})

        console_spawn.send.assert_called_once_with('\x03')
        grub_spawn.send.assert_called_once_with('c')
        spawn_cls.return_value.close.assert_called_once_with()

    @patch('genie.libs.clean.recovery.iosxe.sdwan.recovery.device_recovery')
    @patch('genie.libs.clean.recovery.iosxe.sdwan.recovery.BreakBootDialog')
    @patch('genie.libs.clean.recovery.iosxe.sdwan.recovery.Spawn')
    def test_legacy_dispatcher_derives_start_after_instantiate(
            self, spawn_cls, break_dialog_cls, device_recovery):
        device = MagicMock()
        device.name = 'aDevice'
        device.hostname = 'aDevice'
        device.start = 'telnet 127.0.0.1 0000'
        device.cli.settings = {}
        device.instantiate = Mock()

        recovery_worker(device=device, golden_image=['bootflash:image.bin'])

        device.instantiate.assert_called_once_with(connection_timeout=600)
        spawn_cls.assert_called_once_with(
            spawn_command='telnet 127.0.0.1 0000',
            settings={},
            target='aDevice_0000',
            log=unittest.mock.ANY,
            logfile=None)
        device_recovery.assert_called_once()
        spawn_cls.return_value.close.assert_called_once_with()


class TestRecoveryAuthentication(unittest.TestCase):
    """Exercise the real break dialog and PTY using a local console peer."""

    def run_console(self, scenario, terminal_server=True,
                    acknowledgement_ending='\n'):
        script = '''
import sys, time
scenario = sys.argv[1]
def prompt(text):
    sys.stdout.write(text)
    sys.stdout.flush()
def raw_console():
    import termios
    attributes = termios.tcgetattr(sys.stdin.fileno())
    attributes[3] &= ~(termios.ICANON | termios.ISIG)
    termios.tcsetattr(sys.stdin.fileno(), termios.TCSANOW, attributes)
if scenario.startswith('direct_'):
    prompt('rommon 1 >' if scenario == 'direct_rommon' else 'Username:')
else:
    if scenario == 'telnet_transport_boot':
        import select
        prompt('Trying 127.0.0.1...\\n')
        assert not select.select([sys.stdin], [], [], 1.5)[0], \
            'Unexpected break before terminal-server authentication'
    if scenario.startswith('telnet_'):
        import select
        prompt("Escape character is '^]'.\\n")
        assert not select.select([sys.stdin], [], [], 1.5)[0], \
            'Unexpected input before terminal-server login'
    prompt('Username:')
    assert input() == 'console-user'
    prompt('Password:')
    assert input() == 'console-password'
    if scenario == 'rejected':
        prompt('% Bad passwords\\n')
    elif scenario == 'repeated':
        prompt('Username:')
    else:
        if scenario == 'repeated_password':
            prompt('Password:')
            assert input() == 'console-password'
        elif scenario == 'repeated_password_timeout':
            for _ in range(100):
                time.sleep(0.1)
                prompt('Password:')
                assert input() == 'console-password'
        acknowledgement = ('Password OK - Terminal server access granted.'
                           + bytes.fromhex(sys.argv[2]).decode('ascii'))
        if scenario == 'combined_router_login':
            prompt(acknowledgement + 'Username:')
        elif scenario in ('grub_menu', 'delayed_grub_menu'):
            import os, select
            raw_console()
            menu = 'Use the UP and DOWN arrow keys to select\\n'
            if scenario == 'delayed_grub_menu':
                prompt(acknowledgement)
                assert not select.select([sys.stdin], [], [], 0.5)[0], \
                    'Unexpected input before the GRUB menu'
                prompt(menu)
            else:
                prompt(acknowledgement + menu)
            received = os.read(sys.stdin.fileno(), 1)
            assert received == b'c', \
                'Expected GRUB break c, received ' + repr(received)
            prompt('grub >')
        else:
            prompt(acknowledgement)
            input()
            if scenario == 'telnet_transport_boot':
                import os
                raw_console()
                prompt('........\\n')
                assert os.read(sys.stdin.fileno(), 1) == b'\\x03'
            prompt('Username:' if scenario == 'router_login' else 'rommon 1 >')
time.sleep(30)
'''
        context = {
            'login_creds': ['terminal_server', 'default']
                if terminal_server else ['default'],
            'credentials': {
                'terminal_server': {
                    'username': 'console-user', 'password': 'console-password'},
                'default': {'username': 'router-user', 'password': 'router-password'},
            },
        }
        settings = GenericSettings()
        settings.POST_DISCONNECT_WAIT_SEC = 0
        device = SimpleNamespace(
            name='Router', hostname='Router', instantiate=Mock(),
            cli=SimpleNamespace(settings=settings, context=context))
        command = shlex.join([
            sys.executable, '-u', '-c', script, scenario,
            acknowledgement_ending.encode('ascii').hex()])
        spawns = []

        def create_spawn(**kwargs):
            spawn = Spawn(**kwargs)
            self.addCleanup(spawn.close)
            spawns.append(spawn)
            return spawn

        with patch(
                'genie.libs.clean.recovery.iosxe.sdwan.recovery.Spawn',
                side_effect=create_spawn) as spawn_cls, patch(
                'genie.libs.clean.recovery.iosxe.sdwan.recovery.device_recovery'
                ) as boot:
            try:
                break_options = {}
                if scenario == 'telnet_transport_boot':
                    break_options = dict(
                        console_activity_pattern=r'\.{3,}',
                        console_breakboot_char='\x03', break_count=1)
                elif scenario in ('grub_menu', 'delayed_grub_menu'):
                    break_options = dict(
                        grub_activity_pattern=(
                            'Use the UP and DOWN arrow keys to select'),
                        grub_breakboot_char='c')
                recovery_worker(
                    start=command, device=device, timeout=5,
                    golden_image=['bootflash:image.bin'], **break_options)
            finally:
                self.assertEqual(1, spawn_cls.call_count)
                self.assertIsNone(spawns[0].fd)
                self.assertEqual(
                    ['terminal_server', 'default'] if terminal_server else ['default'],
                    context['login_creds'])
            boot.assert_called_once()

    def test_terminal_server_login_reaches_rommon(self):
        self.run_console('rommon')

    def test_telnet_banner_does_not_submit_empty_username(self):
        self.run_console('telnet_rommon')

    def test_break_pattern_waits_for_terminal_server_authentication(self):
        self.run_console('telnet_transport_boot')

    def test_authentication_acknowledgement_line_endings(self):
        for ending in ('\r\n', '\r\r\n'):
            with self.subTest(ending=repr(ending)):
                self.run_console('telnet_transport_boot',
                                 acknowledgement_ending=ending)

    def test_grub_menu_break_precedes_console_wakeup(self):
        self.run_console('grub_menu')

    def test_grub_menu_break_after_separate_authentication_packet(self):
        self.run_console('delayed_grub_menu')

    def test_router_login_after_terminal_server_remains_fatal(self):
        with self.assertRaisesRegex(
                Exception, 'Device reached login prompt before rommon prompt'):
            self.run_console('router_login')

    def test_terminal_server_authentication_rejection(self):
        with self.assertRaises(UniconAuthenticationError):
            self.run_console('rejected')

    def test_acknowledgement_and_router_login_in_same_buffer(self):
        for ending in ('\n', '\r\n', '\r\r\n'):
            with self.subTest(ending=repr(ending)):
                with self.assertRaisesRegex(
                        Exception,
                        'Device reached login prompt before rommon prompt'):
                    self.run_console('combined_router_login',
                                     acknowledgement_ending=ending)

    def test_repeated_terminal_server_login_is_bounded(self):
        with self.assertRaises(UniconAuthenticationError):
            self.run_console('repeated')

    def test_repeated_password_prompt_can_complete_authentication(self):
        self.run_console('repeated_password')

    def test_repeated_password_prompts_do_not_extend_dialog_timeout(self):
        with self.assertRaises(UniconTimeoutError):
            self.run_console('repeated_password_timeout')

    def test_direct_console_rommon(self):
        self.run_console('direct_rommon', terminal_server=False)

    def test_direct_console_login_remains_fatal(self):
        with self.assertRaisesRegex(
                Exception, 'Device reached login prompt before rommon prompt'):
            self.run_console('direct_login', terminal_server=False)
