"""Offline SDK integration: real TLS/backend, simulated IOSXE CLI boundary."""

import base64
import hashlib
import http.client
import socket
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from genie.libs.clean.stages.tests.utils import create_test_device
from genie.libs.filetransferutils import FileServer
from genie.libs.sdk.apis.utils import copy_from_device, copy_to_device


class TestLocalHttpsRoundTrip(unittest.TestCase):

    def test_default_https_download_and_named_upload(self):
        device = create_test_device(name='router', os='iosxe')
        device.device = device
        device.state_machine = Mock(current_state='enable')
        device.management = {}
        device.api = Mock()
        device.api.get_proxy.return_value = None
        device.api.get_local_ip.return_value = '127.0.0.1'
        device.api.get_mgmt_ip_and_mgmt_src_ip_addresses.return_value = (
            '127.0.0.2', ['127.0.0.1'])
        device.api.get_mgmt_interface.return_value = 'GigabitEthernet1'
        servers = []
        processes = []
        staging = []

        def record_server(*args, **kwargs):
            # Observe ownership only; the real backend and lifecycle are unchanged.
            server = FileServer(*args, **kwargs)
            servers.append(server)
            return server

        methods = []
        payload = bytes(range(256)) * 4097
        digest = hashlib.sha256(payload).digest()

        with tempfile.TemporaryDirectory() as directory, \
                patch('genie.libs.sdk.apis.utils.FileServer', new=record_server):
            root = Path(directory)
            source = root / 'payload.bin'
            source.write_bytes(payload)
            device_file = root / 'device.bin'
            destination = root / 'named-upload.bin'

            def execute(command, **kwargs):
                if command.startswith('show running-config'):
                    return ''
                self.assertTrue(command.startswith('copy '), command)
                _, source_url, destination_url = command.split()
                download = source_url.startswith('https://')
                url = urlsplit(source_url if download else destination_url)
                self.assertEqual(url.scheme, 'https')
                self.assertEqual(destination_url if download else source_url,
                                 'flash:/payload.bin')
                host = device.api.configure_ip_host.call_args.kwargs
                self.assertEqual(host['hostname'], url.hostname)
                self.assertEqual(host['ip_address'], '127.0.0.1')
                cert = device.api.configure_pki_authenticate_certificate.call_args.args[0]
                context = ssl.create_default_context(cadata=cert)
                self.assertTrue(context.check_hostname)
                self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
                replies = [statement.args.get('key') for statement in kwargs['reply']]
                self.assertIn(url.username, replies)
                self.assertIn(url.password, replies)
                auth = 'Basic ' + base64.b64encode(
                    '{}:{}'.format(url.username, url.password).encode()).decode()
                server = servers[-1]
                self.assertEqual(server.server_info['port'], url.port)
                processes.append(server.server_proc)
                staging.append(Path(server.staging_directory.name))

                method = 'GET' if download else 'PUT'
                for authenticated in (False, True):
                    # Route the DNS SAN to loopback without bypassing TLS identity checks.
                    with socket.create_connection(('127.0.0.1', url.port), timeout=3) as raw:
                        with context.wrap_socket(raw, server_hostname=url.hostname) as secured:
                            connection = http.client.HTTPSConnection(
                                url.hostname, url.port, context=context, timeout=3)
                            connection.sock = secured
                            try:
                                connection.request(
                                    method if authenticated else 'GET', url.path,
                                    body=device_file.read_bytes() if authenticated and not download else None,
                                    headers={'Authorization': auth} if authenticated else {})
                                response = connection.getresponse()
                                self.assertEqual(
                                    response.status,
                                    (200 if download else 201) if authenticated else 401)
                                contents = response.read()
                                if authenticated and download:
                                    device_file.write_bytes(contents)
                            finally:
                                connection.close()
                methods.append(method)
                return '{} bytes copied in 0.01 secs'.format(len(payload))

            device.execute = Mock(side_effect=execute)
            device.api.get_file_size.side_effect = lambda **kwargs: device_file.stat().st_size
            output = copy_to_device(
                device, remote_path=str(source), local_path='flash:/payload.bin',
                wait_after_restore=0)
            self.assertIn('bytes copied', output)
            self.assertEqual(device_file.stat().st_size, len(payload))
            self.assertEqual(hashlib.sha256(device_file.read_bytes()).digest(), digest)
            result = copy_from_device(
                device, local_path='flash:/payload.bin', remote_path=str(destination),
                return_result=True, verify_transfer=True, return_filename=True,
                wait_after_restore=0)
            self.assertIsInstance(result, dict)
            self.assertEqual(result['status'], 'success')
            self.assertIs(result['verified'], True)
            self.assertEqual(result['resolved_destination'], str(destination))
            self.assertEqual(result['requested_destination'], str(destination))
            self.assertEqual(result['destination_size'], len(payload))
            self.assertEqual(result['source_size'], len(payload))
            self.assertEqual(destination.stat().st_size, len(payload))
            self.assertEqual(hashlib.sha256(destination.read_bytes()).digest(), digest)
            self.assertEqual(set(root.iterdir()), {source, device_file, destination})

        self.assertEqual(methods, ['GET', 'PUT'])
        self.assertEqual(device.api.unconfigure_trustpoint.call_count, 2)
        self.assertEqual(device.api.unconfigure_ip_host.call_count, 2)
        self.assertEqual([server.protocol for server in servers], ['https', 'https'])
        self.assertTrue(all(server.server_proc is None for server in servers))
        self.assertTrue(all(server.staging_directory is None for server in servers))
        self.assertTrue(all(not process.is_alive() for process in processes))
        self.assertTrue(all(not path.exists() for path in staging))
        self.assertFalse(root.exists())
