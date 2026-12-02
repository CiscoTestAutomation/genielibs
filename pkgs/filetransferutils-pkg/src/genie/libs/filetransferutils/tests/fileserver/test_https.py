import base64
import contextlib
import concurrent.futures
import errno
import http.client
import io
import os
import pathlib
import quopri
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

import psutil
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.x509.oid import NameOID
from pyats.utils.secret_strings import SecretString, to_plaintext

from genie.libs.filetransferutils import FileServer
from genie.libs.filetransferutils.fileserver.protocols import http as http_backend, https


def multipart(*payloads, encodings=None):
    body = b''
    for index, payload in enumerate(payloads):
        body += (b'--boundary\r\nContent-Disposition: form-data; name="file"; '
                 b'filename="../ignored.txt"\r\n')
        if encodings is not None:
            body += b'Content-Transfer-Encoding: ' + encodings[index] + b'\r\n'
        body += b'\r\n' + payload + b'\r\n'
    return body + b'--boundary--\r\n'


class TestHTTPUploads(unittest.TestCase):
    protocol = 'http'

    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.temp = stack.enter_context(tempfile.TemporaryDirectory())
        self.directory = pathlib.Path(self.temp) / 'served'
        self.directory.mkdir()
        self.server = FileServer(protocol=self.protocol, address='127.0.0.1',
                                 path=str(self.directory))
        self.fs = stack.enter_context(self.server)
        self.assertEqual(pathlib.Path(self.server.staging_directory.name).stat().st_dev,
                         self.directory.stat().st_dev)
        self.assertEqual(stat.S_IMODE(pathlib.Path(self.server.staging_directory.name).stat().st_mode),
                         0o700)
        creds = self.fs['credentials'][self.protocol]
        self.auth = 'Basic ' + base64.b64encode('{}:{}'.format(
            creds['username'], to_plaintext(creds['password'])).encode()).decode()

    def connection(self):
        if self.protocol == 'https':
            context = ssl.create_default_context(cadata=self.fs['certificate'])
            # HTTPConnection must connect to loopback; verify DNS separately below.
            context.check_hostname = False
            return http.client.HTTPSConnection(
                self.fs['address'], self.fs['port'], context=context, timeout=3)
        return http.client.HTTPConnection(self.fs['address'], self.fs['port'], timeout=3)

    def request(self, method, path, body=None, auth=True, headers=None):
        headers = dict(headers or {})
        if auth is not False:
            headers['Authorization'] = self.auth if auth is True else auth
        with contextlib.closing(self.connection()) as connection:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return response.status, response.read()

    def test_authenticated_get_put_post(self):
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                payload = b'file contents\x00\xff'
                status, _ = self.request(method, '/' + method, payload)
                self.assertEqual(status, 201)
                self.assertEqual((self.directory / method).read_bytes(), payload)
                self.assertEqual(self.request('GET', '/' + method), (200, payload))

    def test_large_binary_and_empty_uploads(self):
        for method in ('PUT', 'POST'):
            for payload in (b'', bytes(range(256)) * 8193):
                with self.subTest(method=method, length=len(payload)):
                    self.assertEqual(self.request(method, '/binary', payload)[0], 201)
                    self.assertEqual((self.directory / 'binary').read_bytes(), payload)

    def test_raw_upload_preserves_destination_permissions(self):
        destination = self.directory / 'existing'
        for method in ('PUT', 'POST'):
            for mode in (0o640, 0o600, 0o4640, 0o2640):
                with self.subTest(method=method, mode=oct(mode)):
                    destination.write_bytes(b'original')
                    destination.chmod(mode)
                    self.assertEqual(self.request(method, '/existing', b'new')[0], 201)
                    self.assertEqual(destination.read_bytes(), b'new')
                    self.assertEqual(stat.S_IMODE(destination.stat().st_mode), mode & 0o777)

    def test_multipart_upload_preserves_each_destination_permissions(self):
        destinations = (self.directory / 'existing.txt', self.directory / 'existing_1.txt')
        modes = (0o640, 0o600)
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                for destination, mode in zip(destinations, modes):
                    destination.write_bytes(b'original')
                    destination.chmod(mode)
                self.assertEqual(self.request(
                    method, '/existing.txt', multipart(b'first', b'second'),
                    headers={'Content-Type': 'multipart/form-data; boundary=boundary'})[0], 201)
                for destination, payload, mode in zip(destinations, (b'first', b'second'), modes):
                    self.assertEqual(destination.read_bytes(), payload)
                    self.assertEqual(stat.S_IMODE(destination.stat().st_mode), mode)

    def test_new_upload_permissions_honor_umask(self):
        # Change umask only in a fresh process, before starting any server threads.
        script = '''
import os
import stat
import sys
from genie.libs.filetransferutils.tests.fileserver import test_https

os.umask(int(sys.argv[2], 8))
case = getattr(test_https, sys.argv[1])()
try:
    case.setUp()
    for method in ('PUT', 'POST'):
        for content_type in ('application/octet-stream', 'multipart/form-data; boundary=boundary'):
            body = test_https.multipart(b'first', b'second') if 'multipart' in content_type else b'first'
            case.assertEqual(case.request(method, '/new.txt', body,
                                          headers={'Content-Type': content_type})[0], 201)
            for target in case.directory.iterdir():
                case.assertEqual(stat.S_IMODE(target.stat().st_mode), int(sys.argv[3], 8))
                target.unlink()
finally:
    case.doCleanups()
'''
        for mask, mode in (('022', '644'), ('077', '600')):
            with self.subTest(umask=mask):
                result = subprocess.run(
                    [sys.executable, '-c', script, type(self).__name__, mask, mode],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_concurrent_distinct_destinations(self):
        payloads = [bytes([index]) * (128 * 1024 + index) for index in range(8)]

        def upload(index):
            method = 'PUT' if index % 2 else 'POST'
            return self.request(method, '/concurrent-{}'.format(index), payloads[index])[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as workers:
            self.assertEqual(list(workers.map(upload, range(8))), [201] * 8)
        for index, payload in enumerate(payloads):
            self.assertEqual((self.directory / 'concurrent-{}'.format(index)).read_bytes(), payload)

    def test_missing_served_directory_created_for_upload(self):
        directory = pathlib.Path(self.temp) / 'missing' / 'nested'
        with FileServer(protocol=self.protocol, address='127.0.0.1',
                        path=str(directory), credentials=self.fs['credentials']) as fs:
            with mock.patch.object(self, 'fs', fs):
                self.assertEqual(self.request('PUT', '/created', b'new file')[0], 201)
                self.assertEqual((directory / 'created').read_bytes(), b'new file')

    def test_unavailable_staging_keeps_read_only_downloads_working(self):
        directory = pathlib.Path(self.temp) / 'readonly'
        directory.mkdir()
        destination = directory / 'existing'
        destination.write_bytes(b'original')
        directory.chmod(0o555)
        temporary_directory = tempfile.TemporaryDirectory
        try:
            for error in (PermissionError(errno.EACCES, 'Permission denied'),
                          OSError(errno.EROFS, 'Read-only filesystem')):
                with self.subTest(error=error):
                    def unavailable_staging(*args, **kwargs):
                        if kwargs.get('prefix') == 'pyats-http-upload-':
                            raise error
                        return temporary_directory(*args, **kwargs)

                    server = FileServer(protocol=self.protocol, address='127.0.0.1',
                                        path=str(directory), credentials=self.fs['credentials'])
                    with mock.patch.object(http_backend.tempfile, 'TemporaryDirectory',
                                           unavailable_staging), \
                            self.assertLogs(http_backend.log, level='WARNING'):
                        with server as fs, mock.patch.object(self, 'fs', fs):
                            self.assertIsNone(server.staging_directory)
                            self.assertEqual(self.request('GET', '/existing'), (200, b'original'))
                            self.assertEqual(self.request('GET', '/existing', auth=False)[0], 401)
                            for method in ('PUT', 'POST'):
                                for content_type in ('application/octet-stream',
                                                     'multipart/form-data; boundary=boundary'):
                                    with self.subTest(method=method, content_type=content_type), \
                                            contextlib.closing(self.connection()) as connection:
                                        connection.putrequest(method, '/existing')
                                        connection.putheader('Authorization', self.auth)
                                        connection.putheader('Content-Length', '4')
                                        connection.putheader('Content-Type', content_type)
                                        connection.putheader('Expect', '100-continue')
                                        connection.endheaders()
                                        response = connection.getresponse()
                                        self.assertEqual(response.status, 503)
                                        self.assertIn(b'Upload staging is unavailable', response.read())
                                    self.assertEqual(destination.read_bytes(), b'original')
                            self.assertEqual(self.request('GET', '/existing'), (200, b'original'))
                    self.assertIsNone(server.server_proc)
                    self.assertIsNone(server.staging_directory)
        finally:
            directory.chmod(0o755)

    def test_shutdown_stops_active_requests_before_cleaning_staging(self):
        destination = self.directory / 'existing'
        destination.write_bytes(b'original')
        server = FileServer(protocol=self.protocol, address='127.0.0.1',
                            path=str(self.directory), credentials=self.fs['credentials'])
        with contextlib.ExitStack() as clients:
            with server as fs:
                staging = pathlib.Path(server.staging_directory.name)
                if self.protocol == 'https':
                    stalled = clients.enter_context(socket.create_connection(
                        ('127.0.0.1', fs['port']), timeout=3))
                    stalled.sendall(b'\x16')
                with mock.patch.object(self, 'fs', fs):
                    connection = clients.enter_context(contextlib.closing(self.connection()))
                connection.request('PUT', '/existing', b'x' * (64 * 1024), headers={
                    'Authorization': self.auth, 'Content-Length': str(2 * 1024 * 1024)})
                deadline = time.monotonic() + 3
                while not any(path.stat().st_size for path in staging.iterdir()):
                    self.assertLess(time.monotonic(), deadline, 'Upload did not reach staging')
                    time.sleep(0.01)
                process = server.server_proc
                worker_process = psutil.Process(process.pid)
                self.assertEqual(worker_process.children(recursive=True), [])
                self.assertEqual(destination.read_bytes(), b'original')
            self.assertFalse(process.is_alive())
            self.assertFalse(psutil.pid_exists(process.pid))
            self.assertIsNone(server.server_proc)
            self.assertFalse(staging.exists())
            self.assertEqual(connection.sock.recv(1), b'')
            if self.protocol == 'https':
                self.assertEqual(stalled.recv(1), b'')
            time.sleep(0.05)
            self.assertEqual(destination.read_bytes(), b'original')
            self.assertFalse(staging.exists())

    def test_missing_and_wrong_auth_reject(self):
        (self.directory / 'file').write_bytes(b'original')
        for method in ('GET', 'PUT', 'POST'):
            for auth in (False, 'Basic ' + base64.b64encode(b'wrong:wrong').decode()):
                with self.subTest(method=method, auth=auth):
                    status, _ = self.request(method, '/file', b'new', auth=auth)
                    self.assertEqual(status, 401)
                    self.assertEqual((self.directory / 'file').read_bytes(), b'original')

    def test_multipart_uploads(self):
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                status, _ = self.request(
                    method, '/' + method + '.txt', multipart(b'first', b'second'),
                    headers={'Content-Type': 'multipart/form-data; boundary=boundary'})
                self.assertEqual(status, 201)
                self.assertEqual((self.directory / (method + '.txt')).read_bytes(), b'first')
                self.assertEqual((self.directory / (method + '_1.txt')).read_bytes(), b'second')
                self.assertFalse((self.directory.parent / 'ignored.txt').exists())

    def test_large_multipart_binary_ordered_parts(self):
        payloads = (b'\x00\xff' * (1024 * 1024 + 1), b'',
                    b'\r\n--boundary-not-a-delimiter\x00\xff' * 3000)
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                status, _ = self.request(
                    method, '/large.bin', multipart(*payloads) + b'epilogue' * 10000,
                    headers={'Content-Type': 'multipart/form-data; boundary="boundary"'})
                self.assertEqual(status, 201)
                for index, payload in enumerate(payloads):
                    name = 'large.bin' if not index else 'large_{}.bin'.format(index)
                    self.assertEqual((self.directory / name).read_bytes(), payload)
                self.assertEqual(list(pathlib.Path(self.server.staging_directory.name).iterdir()), [])

    def test_multipart_transfer_encodings(self):
        binary = bytes(range(256)) * 1025
        payloads = (binary, binary, b'raw 7bit', b'raw\xff8bit', b'raw\x00binary', b'=unknown\xff')
        body = multipart(base64.encodebytes(binary), quopri.encodestring(binary), *payloads[2:],
                         encodings=(b'BaSe64', b'Quoted-Printable', b'7bit', b'8bit', b'binary', b'unknown'))
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                self.assertEqual(self.request(method, '/encoded', body, headers={
                    'Content-Type': 'multipart/form-data; boundary=boundary'})[0], 201)
                for index, payload in enumerate(payloads):
                    name = 'encoded' if not index else 'encoded_{}'.format(index)
                    self.assertEqual((self.directory / name).read_bytes(), payload)

    def test_invalid_multipart_preserves_all_destinations(self):
        valid = multipart(b'new first', b'new second')
        # The first part is complete before the malformed second part is parsed.
        second_header = valid.rfind(b'Content-Disposition')
        invalid_header = (valid[:second_header] +
                          valid[second_header:].replace(b'Content-Disposition', b'Bad Header', 1))
        cases = (
            ('no boundary', valid, 'multipart/form-data'),
            ('empty', b'', 'multipart/form-data; boundary=boundary'),
            ('invalid initial boundary', b'not multipart', 'multipart/form-data; boundary=boundary'),
            ('missing closing boundary', valid[:-len(b'--boundary--\r\n')],
             'multipart/form-data; boundary=boundary'),
            ('invalid second header', invalid_header, 'multipart/form-data; boundary=boundary'),
            ('incomplete base64', multipart(b'new first', b'A', encodings=(b'binary', b'base64')),
             'multipart/form-data; boundary=boundary'),
            ('invalid base64', multipart(b'new first', b'ab=c', encodings=(b'binary', b'base64')),
             'multipart/form-data; boundary=boundary'),
            ('oversized header', valid.replace(b'Content-Disposition', b'X' * 4225, 1),
             'multipart/form-data; boundary=boundary'),
            ('too many headers', valid.replace(b'\r\n\r\n', b'\r\nX: y' * 8 + b'\r\n\r\n', 1),
             'multipart/form-data; boundary=boundary'),
            ('oversized boundary', valid, 'multipart/form-data; boundary=' + 'b' * 257),
        )
        destinations = (self.directory / 'existing.txt', self.directory / 'existing_1.txt')
        for method in ('PUT', 'POST'):
            for label, body, content_type in cases:
                with self.subTest(method=method, case=label):
                    for destination, mode in zip(destinations, (0o640, 0o600)):
                        destination.write_bytes(b'original')
                        destination.chmod(mode)
                    self.assertEqual(self.request(method, '/existing.txt', body,
                                                  headers={'Content-Type': content_type})[0], 400)
                    for destination, mode in zip(destinations, (0o640, 0o600)):
                        self.assertEqual(destination.read_bytes(), b'original')
                        self.assertEqual(stat.S_IMODE(destination.stat().st_mode), mode)
                    self.assertEqual(list(pathlib.Path(self.server.staging_directory.name).iterdir()), [])

    def test_multipart_directory_target_preserves_all_destinations(self):
        destination = self.directory / 'existing.txt'
        destination.write_bytes(b'original')
        (self.directory / 'existing_1.txt').mkdir()
        status, _ = self.request('PUT', '/existing.txt', multipart(b'first', b'second'), headers={
            'Content-Type': 'multipart/form-data; boundary=boundary'})
        self.assertEqual(status, 500)
        self.assertEqual(destination.read_bytes(), b'original')
        self.assertEqual(list(pathlib.Path(self.server.staging_directory.name).iterdir()), [])

    def test_upload_traversal_rejected(self):
        outside = pathlib.Path(self.temp) / 'outside'
        outside.write_bytes(b'original')
        for method in ('PUT', 'POST'):
            for path in ('/../outside', '/%2e%2e/outside', '/..%2foutside',
                         '/%2E%2E%2Foutside'):
                for content_type in ('application/octet-stream',
                                     'multipart/form-data; boundary=boundary'):
                    with self.subTest(method=method, path=path, content_type=content_type):
                        body = multipart(b'new') if 'multipart' in content_type else b'new'
                        status, _ = self.request(method, path, body,
                                                 headers={'Content-Type': content_type})
                        self.assertEqual(status, 403)
                        self.assertEqual(outside.read_bytes(), b'original')

    def test_symlink_escape_rejected(self):
        outside = pathlib.Path(self.temp) / 'outside'
        outside.write_bytes(b'original')
        (self.directory / 'link').symlink_to(outside)
        (self.directory / 'parts.txt').write_bytes(b'original first')
        (self.directory / 'parts_1.txt').symlink_to(outside)
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                self.assertEqual(self.request(method, '/link', b'new')[0], 403)
                self.assertEqual(self.request(
                    method, '/parts.txt', multipart(b'first', b'new'),
                    headers={'Content-Type': 'multipart/form-data; boundary=boundary'})[0], 403)
                self.assertEqual(outside.read_bytes(), b'original')
                self.assertEqual((self.directory / 'parts.txt').read_bytes(), b'original first')

    def test_valid_nested_encoded_upload(self):
        (self.directory / 'nested').mkdir()
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                path = '/nested/' + method + '%20file?ignored=true'
                self.assertEqual(self.request(method, path, b'data')[0], 201)
                self.assertEqual((self.directory / 'nested' / (method + ' file')).read_bytes(), b'data')

    def test_ipv6_loopback_transfer(self):
        if not socket.has_ipv6:
            self.skipTest('IPv6 unavailable')
        try:
            with socket.socket(socket.AF_INET6) as probe:
                probe.bind(('::1', 0))
        except OSError as exc:
            self.skipTest('IPv6 loopback unavailable: {}'.format(exc))
        with FileServer(protocol=self.protocol, address='::1', path=str(self.directory),
                        credentials=self.fs['credentials']) as fs:
            with mock.patch.object(self, 'fs', fs):
                for method in ('PUT', 'POST'):
                    self.assertEqual(self.request(method, '/ipv6', b'IPv6 data')[0], 201)
                    self.assertEqual(self.request('GET', '/ipv6'), (200, b'IPv6 data'))

    def test_truncated_upload_preserves_files(self):
        for method in ('PUT', 'POST'):
            for content_type in ('application/octet-stream',
                                 'multipart/form-data; boundary=boundary'):
                with self.subTest(method=method, content_type=content_type):
                    destination = self.directory / 'existing.txt'
                    sibling = self.directory / 'existing_1.txt'
                    destination.write_bytes(b'original')
                    sibling.write_bytes(b'original sibling')
                    destination.chmod(0o640)
                    sibling.chmod(0o600)
                    body = multipart(b'new', b'new sibling') if 'multipart' in content_type else b'new'
                    with contextlib.closing(self.connection()) as connection:
                        connection.request(method, '/existing.txt', body, headers={
                            'Authorization': self.auth, 'Content-Type': content_type,
                            'Content-Length': str(len(body) + 1)})
                        # Half-close TCP without discarding the client's TLS read state.
                        socket.socket.shutdown(connection.sock, socket.SHUT_WR)
                        try:
                            response = connection.getresponse()
                        except (ssl.SSLError, http.client.RemoteDisconnected):
                            # A raw TCP EOF can break TLS before HTTP errors are readable.
                            if self.protocol != 'https':
                                raise
                        else:
                            self.assertEqual(response.status, 400)
                            response.read()
                    self.assertEqual(destination.read_bytes(), b'original')
                    self.assertEqual(sibling.read_bytes(), b'original sibling')
                    self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o640)
                    self.assertEqual(stat.S_IMODE(sibling.stat().st_mode), 0o600)

    def test_upload_timeout_preserves_files(self):
        with mock.patch.object(http_backend, 'REQUEST_TIMEOUT', 0.2):
            with FileServer(protocol=self.protocol, address='127.0.0.1',
                            path=str(self.directory), credentials=self.fs['credentials']) as fs:
                with mock.patch.object(self, 'fs', fs):
                    for method in ('PUT', 'POST'):
                        for content_type in ('application/octet-stream',
                                             'multipart/form-data; boundary=boundary'):
                            with self.subTest(method=method, content_type=content_type):
                                destination = self.directory / 'existing.txt'
                                sibling = self.directory / 'existing_1.txt'
                                destination.write_bytes(b'original')
                                sibling.write_bytes(b'original sibling')
                                body = multipart(b'new', b'new sibling') if 'multipart' in content_type else b'new'
                                status, _ = self.request(method, '/existing.txt', body, headers={
                                    'Content-Type': content_type, 'Content-Length': str(len(body) + 1)})
                                self.assertEqual(status, 408)
                                self.assertEqual(destination.read_bytes(), b'original')
                                self.assertEqual(sibling.read_bytes(), b'original sibling')

    def test_invalid_upload_lengths_preserve_file(self):
        destination = self.directory / 'existing'
        destination.write_bytes(b'original')
        for method in ('PUT', 'POST'):
            for length in (None, '', '-1', 'invalid', '+1', '1_0'):
                with self.subTest(method=method, length=length):
                    with contextlib.closing(self.connection()) as connection:
                        connection.putrequest(method, '/existing')
                        connection.putheader('Authorization', self.auth)
                        if length is not None:
                            connection.putheader('Content-Length', length)
                        connection.endheaders()
                        response = connection.getresponse()
                        self.assertEqual(response.status, 411 if length is None else 400)
                        response.read()
                    self.assertEqual(destination.read_bytes(), b'original')

    def test_expect_continue_upload(self):
        for method in ('PUT', 'POST'):
            with self.subTest(method=method):
                with contextlib.closing(self.connection()) as connection:
                    connection.putrequest(method, '/continued')
                    connection.putheader('Authorization', self.auth)
                    connection.putheader('Content-Length', '4')
                    connection.putheader('Expect', '100-continue')
                    connection.endheaders()
                    interim = b''
                    while not interim.endswith(b'\r\n\r\n'):
                        chunk = connection.sock.recv(4096)
                        self.assertTrue(chunk, 'Server closed before 100 Continue')
                        interim += chunk
                    self.assertIn(b' 100 Continue\r\n', interim)
                    connection.send(b'data')
                    response = connection.getresponse()
                    self.assertEqual(response.status, 201)
                    response.read()
                self.assertEqual((self.directory / 'continued').read_bytes(), b'data')


class TestHTTPS(TestHTTPUploads):
    protocol = 'https'

    def test_certificate_metadata_and_verified_identity(self):
        self.assertEqual(self.fs['protocol'], 'https')
        self.assertEqual(set(self.fs['credentials']), {'https'})
        self.assertIsInstance(self.fs['credentials']['https']['password'], SecretString)
        self.assertNotIn('PRIVATE KEY', repr(self.fs))
        certificate = x509.load_pem_x509_certificate(self.fs['certificate'].encode())
        hostname = self.fs['hostname']
        self.assertEqual(certificate.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value,
                         hostname)
        self.assertEqual(certificate.extensions.get_extension_for_class(
            x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName), [hostname])
        self.assertTrue(certificate.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)
        self.assertEqual(certificate.public_key().key_size, 2048)
        self.assertEqual(certificate.signature_hash_algorithm.name, 'sha256')
        certificate.public_key().verify(certificate.signature, certificate.tbs_certificate_bytes,
                                        padding.PKCS1v15(), certificate.signature_hash_algorithm)
        context = ssl.create_default_context(cadata=self.fs['certificate'])
        with socket.create_connection(('127.0.0.1', self.fs['port']), timeout=3) as raw:
            with context.wrap_socket(raw, server_hostname=hostname) as secured:
                self.assertEqual(secured.getpeercert(binary_form=True),
                                 ssl.PEM_cert_to_DER_cert(self.fs['certificate']))
                secured.sendall(('GET / HTTP/1.0\r\nAuthorization: ' + self.auth +
                                 '\r\n\r\n').encode())
                while secured.recv(4096):
                    pass
        with FileServer(protocol='https', address='127.0.0.1',
                        path=str(self.directory)) as other:
            self.assertNotEqual(other['hostname'], hostname)
            self.assertNotEqual(other['certificate'], self.fs['certificate'])

    def test_plain_http_cannot_transfer(self):
        (self.directory / 'private').write_bytes(b'secret contents')
        connection = http.client.HTTPConnection('127.0.0.1', self.fs['port'], timeout=3)
        with contextlib.closing(connection):
            connection.request('GET', '/private', headers={'Authorization': self.auth})
            with self.assertRaises((OSError, http.client.HTTPException)):
                connection.getresponse()

    def test_https_credentials_are_used(self):
        with FileServer(protocol='https', address='127.0.0.1', path=str(self.directory),
                        credentials={'https': {'username': 'supplied', 'password': 'secret'}}) as fs:
            self.assertEqual(fs['credentials']['https']['username'], 'supplied')
            self.assertIsInstance(fs['credentials']['https']['password'], SecretString)
            self.assertEqual(to_plaintext(fs['credentials']['https']['password']), 'secret')
            context = ssl.create_default_context(cadata=fs['certificate'])
            context.check_hostname = False
            connection = http.client.HTTPSConnection('127.0.0.1', fs['port'],
                                                     context=context, timeout=3)
            with contextlib.closing(connection):
                auth = 'Basic ' + base64.b64encode(b'supplied:secret').decode()
                connection.request('GET', '/', headers={'Authorization': auth})
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                response.read()

    def test_incomplete_tls_does_not_block_accept_loop(self):
        with mock.patch.object(https, 'REQUEST_TIMEOUT', 2):
            with FileServer(protocol='https', address='127.0.0.1', path=str(self.directory)) as fs:
                with socket.create_connection(('127.0.0.1', fs['port']), timeout=3) as stalled:
                    stalled.sendall(b'\x16')
                    context = ssl.create_default_context(cadata=fs['certificate'])
                    context.check_hostname = False
                    connection = http.client.HTTPSConnection('127.0.0.1', fs['port'],
                                                             context=context, timeout=3)
                    started = time.monotonic()
                    with contextlib.closing(connection):
                        connection.request('GET', '/')
                        response = connection.getresponse()
                        self.assertEqual(response.status, 401)
                        response.read()
                    self.assertLess(time.monotonic() - started, 1)
                    self.assertEqual(stalled.recv(1), b'')


class TestUploadReadFailure(unittest.TestCase):
    def test_read_error_preserves_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = pathlib.Path(directory) / 'existing'
            destination.write_bytes(b'original')
            for method in ('do_PUT', 'do_POST'):
                for content_type in ('application/octet-stream',
                                     'multipart/form-data; boundary=boundary'):
                    with self.subTest(method=method, content_type=content_type):
                        handler = http_backend.HTTPRequestHandler.__new__(http_backend.HTTPRequestHandler)
                        handler.server = types.SimpleNamespace(
                            directory=directory, staging_directory=directory, auth=None)
                        handler.path = '/existing'
                        handler.headers = {'Content-Length': '10', 'Content-Type': content_type}
                        handler.rfile = mock.Mock()
                        handler.rfile.read.side_effect = OSError('read failed')
                        handler.send_error = mock.Mock()
                        handler.send_response = mock.Mock()
                        with self.assertLogs(http_backend.log, level='ERROR'):
                            getattr(handler, method)()
                        handler.send_error.assert_called_once_with(500, 'Unable to receive file')
                        handler.send_response.assert_not_called()
                        self.assertEqual(destination.read_bytes(), b'original')
                        self.assertEqual(list(pathlib.Path(directory).iterdir()), [destination])

    def test_raw_reads_are_bounded_and_replace_only_after_close(self):
        payload = bytes(range(256)) * 8193
        for method in ('do_PUT', 'do_POST'):
            with self.subTest(method=method), tempfile.TemporaryDirectory() as directory:
                destination = pathlib.Path(directory) / 'existing'
                destination.write_bytes(b'original')
                staging = pathlib.Path(directory) / 'staging'
                staging.mkdir()
                handler = http_backend.HTTPRequestHandler.__new__(http_backend.HTTPRequestHandler)
                handler.server = types.SimpleNamespace(
                    directory=directory, staging_directory=staging, auth=None)
                handler.path = '/existing'
                handler.headers = {'Content-Length': str(len(payload))}
                source = io.BytesIO(payload)
                remaining = len(payload)

                def bounded_read(size):
                    nonlocal remaining
                    self.assertEqual(size, min(remaining, 64 * 1024))
                    self.assertEqual(destination.read_bytes(), b'original')
                    data = source.read(size)
                    remaining -= len(data)
                    return data

                handler.rfile = mock.Mock()
                handler.rfile.read.side_effect = bounded_read
                handler.send_error = mock.Mock()
                handler.send_response = mock.Mock()
                handler.end_headers = mock.Mock()
                replace = os.replace
                streams = []
                open_file = open

                def record_stream(*args, **kwargs):
                    stream = open_file(*args, **kwargs)
                    streams.append(stream)
                    return stream

                def replace_after_close(source_path, target_path):
                    self.assertTrue(streams[0].closed)
                    self.assertEqual(remaining, 0)
                    self.assertEqual(pathlib.Path(source_path).read_bytes(), payload)
                    replace(source_path, target_path)

                with mock.patch.object(http_backend, 'open', record_stream, create=True), \
                        mock.patch.object(http_backend.os, 'replace', replace_after_close):
                    getattr(handler, method)()
                handler.send_error.assert_not_called()
                handler.send_response.assert_called_once_with(201, 'Created')
                self.assertEqual(destination.read_bytes(), payload)
                self.assertEqual(list(staging.iterdir()), [])

    def test_raw_write_close_and_replace_errors_preserve_destination(self):
        for method in ('do_PUT', 'do_POST'):
            for failure in ('write', 'close', 'chmod', 'replace'):
                with self.subTest(method=method, failure=failure), \
                        tempfile.TemporaryDirectory() as directory:
                    destination = pathlib.Path(directory) / 'existing'
                    destination.write_bytes(b'original')
                    staging = pathlib.Path(directory) / 'staging'
                    staging.mkdir()
                    handler = http_backend.HTTPRequestHandler.__new__(http_backend.HTTPRequestHandler)
                    handler.server = types.SimpleNamespace(
                        directory=directory, staging_directory=staging, auth=None)
                    handler.path = '/existing'
                    handler.headers = {'Content-Length': '4'}
                    handler.rfile = io.BytesIO(b'data')
                    handler.send_error = mock.Mock()
                    handler.send_response = mock.Mock()
                    open_file = open

                    @contextlib.contextmanager
                    def failing_file(*args, **kwargs):
                        with open_file(*args, **kwargs) as stream:
                            proxy = mock.Mock(wraps=stream)
                            proxy.name = stream.name
                            if failure == 'write':
                                proxy.write.side_effect = OSError('write failed')
                            yield proxy
                            if failure == 'close':
                                raise OSError('close failed')

                    with contextlib.ExitStack() as patches:
                        patches.enter_context(mock.patch.object(
                            http_backend, 'open', failing_file, create=True))
                        if failure == 'chmod':
                            patches.enter_context(mock.patch.object(
                                pathlib.Path, 'chmod', side_effect=OSError('chmod failed')))
                        if failure == 'replace':
                            patches.enter_context(mock.patch.object(
                                http_backend.os, 'replace', side_effect=OSError('replace failed')))
                        with self.assertLogs(http_backend.log, level='ERROR'):
                            getattr(handler, method)()
                    handler.send_error.assert_called_once_with(500, 'Unable to receive file')
                    handler.send_response.assert_not_called()
                    self.assertEqual(destination.read_bytes(), b'original')
                    self.assertEqual(list(staging.iterdir()), [])


class TestMultipartStreaming(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.directory = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.staging = self.directory / 'staging'
        self.staging.mkdir()
        self.destinations = [self.directory / name for name in
                             ('existing.bin', 'existing_1.bin', 'existing_2.bin')]
        for destination in self.destinations:
            destination.write_bytes(b'original')

    def handler(self, body):
        handler = http_backend.HTTPRequestHandler.__new__(http_backend.HTTPRequestHandler)
        handler.server = types.SimpleNamespace(
            directory=self.directory, staging_directory=self.staging, auth=None)
        handler.path = '/existing.bin'
        handler.headers = {'Content-Length': str(len(body)),
                           'Content-Type': 'multipart/form-data; boundary=boundary'}
        handler.rfile = io.BytesIO(body)
        handler.send_error = mock.Mock()
        handler.send_response = mock.Mock()
        handler.end_headers = mock.Mock()
        return handler

    def test_bounded_reads_publish_only_after_all_streams_closed_and_body_read(self):
        payloads = (b'\x00\xff' * (1024 * 1024 + 1), b'second', b'third')
        body = multipart(*payloads) + b'epilogue' * 10000
        for method in ('do_PUT', 'do_POST'):
            with self.subTest(method=method):
                for destination in self.destinations:
                    destination.write_bytes(b'original')
                handler = self.handler(body)
                source = io.BytesIO(body)
                remaining = len(body)

                def bounded_read(size):
                    nonlocal remaining
                    self.assertEqual(size, min(remaining, 64 * 1024))
                    for destination in self.destinations:
                        self.assertEqual(destination.read_bytes(), b'original')
                    data = source.read(size)
                    remaining -= len(data)
                    return data

                handler.rfile = mock.Mock()
                handler.rfile.read.side_effect = bounded_read
                streams = []
                open_file = open
                replace = os.replace

                def record_stream(*args, **kwargs):
                    stream = open_file(*args, **kwargs)
                    streams.append(stream)
                    return stream

                def replace_after_close(source_path, target):
                    self.assertEqual(remaining, 0)
                    self.assertEqual(len(streams), len(payloads))
                    self.assertTrue(all(stream.closed for stream in streams))
                    self.assertEqual(pathlib.Path(source_path).read_bytes(),
                                     payloads[self.destinations.index(target)])
                    replace(source_path, target)

                with mock.patch.object(http_backend, 'open', record_stream, create=True), \
                        mock.patch.object(http_backend.os, 'replace', replace_after_close):
                    getattr(handler, method)()
                handler.send_error.assert_not_called()
                handler.send_response.assert_called_once_with(201, 'Created')
                for destination, payload in zip(self.destinations, payloads):
                    self.assertEqual(destination.read_bytes(), payload)
                self.assertEqual(list(self.staging.iterdir()), [])

    def test_fragmented_headers_boundaries_and_transfer_encodings(self):
        binary = bytes(range(256)) + b'\x00\xff'
        payloads = (binary, binary, b'unknown=encoding\xff')
        body = multipart(base64.encodebytes(binary), quopri.encodestring(binary), payloads[2],
                         encodings=(b' BaSe64 ', b' Quoted-Printable ', b'unknown'))
        body = body.replace(b'Content-Transfer-Encoding', b'cOnTeNt-TrAnSfEr-EnCoDiNg')
        for chunk_size in (1, 2, 7, 64 * 1024):
            with self.subTest(chunk_size=chunk_size):
                handler = self.handler(body)
                source = io.BytesIO(body)

                def fragmented_read(size):
                    self.assertEqual(size, min(len(body) - source.tell(), 64 * 1024))
                    return source.read(min(size, chunk_size))

                handler.rfile = mock.Mock()
                handler.rfile.read.side_effect = fragmented_read
                handler.do_PUT()
                handler.send_error.assert_not_called()
                handler.send_response.assert_called_once_with(201, 'Created')
                for destination, payload in zip(self.destinations, payloads):
                    self.assertEqual(destination.read_bytes(), payload)
                self.assertEqual(list(self.staging.iterdir()), [])

    def test_late_read_write_close_and_creation_failures_preserve_all_destinations(self):
        body = multipart(b'first', b'second', b'third')
        for method in ('do_PUT', 'do_POST'):
            for failure in ('read', 'timeout', 'write', 'short write', 'close', 'create'):
                with self.subTest(method=method, failure=failure):
                    handler = self.handler(body)
                    if failure in ('read', 'timeout'):
                        handler.rfile = mock.Mock()
                        error = TimeoutError('timed out') if failure == 'timeout' else OSError('read failed')
                        handler.rfile.read.side_effect = [body[:-16], error]
                    open_file = open
                    streams = []

                    @contextlib.contextmanager
                    def failing_file(*args, **kwargs):
                        if failure == 'create' and len(streams) == 1:
                            raise OSError('create failed')
                        with open_file(*args, **kwargs) as stream:
                            streams.append(stream)
                            proxy = mock.Mock(wraps=stream)
                            proxy.name = stream.name
                            if len(streams) == 2:
                                if failure == 'write':
                                    proxy.write.side_effect = OSError('write failed')
                                elif failure == 'short write':
                                    proxy.write.return_value = 0
                                elif failure == 'close':
                                    proxy.close.side_effect = OSError('close failed')
                            yield proxy

                    with mock.patch.object(http_backend, 'open', failing_file, create=True):
                        if failure == 'timeout':
                            getattr(handler, method)()
                        else:
                            with self.assertLogs(http_backend.log, level='ERROR'):
                                getattr(handler, method)()
                    handler.send_error.assert_called_once_with(
                        408 if failure == 'timeout' else 500,
                        'Request body timed out' if failure == 'timeout' else 'Unable to receive file')
                    handler.send_response.assert_not_called()
                    self.assertTrue(streams)
                    self.assertTrue(all(stream.closed for stream in streams))
                    for destination in self.destinations:
                        self.assertEqual(destination.read_bytes(), b'original')
                    self.assertEqual(list(self.staging.iterdir()), [])

    def test_quoted_printable_tail_finalization(self):
        encoded = (b'end=', b'end=A', b'end=\n')
        body = multipart(*encoded, encodings=(b'quoted-printable',) * 3)
        for chunk_size in (1, 2, 3, 7, 64 * 1024):
            with self.subTest(chunk_size=chunk_size):
                handler = self.handler(body)
                source = io.BytesIO(body)
                handler.rfile = mock.Mock()
                handler.rfile.read.side_effect = lambda size: source.read(min(size, chunk_size))
                handler.do_PUT()
                handler.send_error.assert_not_called()
                handler.send_response.assert_called_once_with(201, 'Created')
                for destination, payload in zip(self.destinations, encoded):
                    self.assertEqual(destination.read_bytes(), quopri.decodestring(payload))
                self.assertEqual(list(self.staging.iterdir()), [])


class TestHTTPWorkers(unittest.TestCase):
    def test_worker_ceiling_and_failure_release(self):
        with http_backend.ThreadingHTTPServer(
                ('127.0.0.1', 0), http_backend.HTTPRequestHandler) as server:
            for _ in range(40):
                self.assertTrue(server.request_slots.acquire(blocking=False))
            self.assertFalse(server.request_slots.acquire(blocking=False))
            for _ in range(40):
                server.request_slots.release()
            for method in ('process_request', 'process_request_thread'):
                with self.subTest(method=method):
                    if method == 'process_request_thread':
                        server.request_slots.acquire()
                    with mock.patch.object(http_backend.http.server.ThreadingHTTPServer,
                                           method, side_effect=OSError('worker failed')):
                        with self.assertRaisesRegex(OSError, 'worker failed'):
                            getattr(server, method)(mock.Mock(), ('127.0.0.1', 1))
                    for _ in range(40):
                        self.assertTrue(server.request_slots.acquire(blocking=False))
                    self.assertFalse(server.request_slots.acquire(blocking=False))
                    for _ in range(40):
                        server.request_slots.release()


class TestHTTPSStartup(unittest.TestCase):
    def test_process_start_failure_cleans_staging(self):
        for protocol in ('http', 'https'):
            with self.subTest(protocol=protocol), tempfile.TemporaryDirectory() as directory:
                server = FileServer(protocol=protocol, address='127.0.0.1', path=directory)
                with mock.patch(
                        'genie.libs.filetransferutils.fileserver.server.process.Process.start',
                        side_effect=OSError('start failed')):
                    with self.assertRaisesRegex(OSError, 'start failed'):
                        server.__enter__()
                self.assertIsNone(server.server_proc)
                self.assertIsNone(server.staging_directory)
                self.assertFalse(hasattr(server, 'ssl_context'))
                server.stop_server()

    def test_success_removes_private_files_and_stops_server(self):
        directories = []
        temporary_directory = tempfile.TemporaryDirectory

        def record_directory(*args, **kwargs):
            directory = temporary_directory(*args, **kwargs)
            directories.append(directory.name)
            return directory

        with tempfile.TemporaryDirectory() as served, \
                mock.patch.object(https.tempfile, 'TemporaryDirectory', record_directory):
            server = FileServer(protocol='https', address='127.0.0.1', path=served)
            with server:
                process = server.server_proc
                self.assertTrue(process.is_alive())
                self.assertTrue(directories)
                staging = pathlib.Path(server.staging_directory.name)
                self.assertTrue(staging.exists())
                self.assertTrue(all(not pathlib.Path(directory).exists()
                                    for directory in directories if pathlib.Path(directory) != staging))
                self.assertFalse(hasattr(server, 'ssl_context'))
            self.assertFalse(process.is_alive())
            self.assertIsNone(server.server_proc)
            self.assertTrue(all(not pathlib.Path(directory).exists() for directory in directories))

    def test_chain_load_failure_cleans_private_files_without_starting_process(self):
        directories = []
        temporary_directory = tempfile.TemporaryDirectory

        def record_directory(*args, **kwargs):
            directory = temporary_directory(*args, **kwargs)
            directories.append(directory.name)
            return directory

        def fail_load(context, certificate, key):
            self.assertEqual(stat.S_IMODE(os.stat(key).st_mode), 0o600)
            self.assertTrue(pathlib.Path(certificate).exists())
            raise ssl.SSLError('load failed')

        server = FileServer(protocol='https', address='127.0.0.1')
        with mock.patch.object(https.tempfile, 'TemporaryDirectory', record_directory), \
                mock.patch.object(ssl.SSLContext, 'load_cert_chain', fail_load):
            with self.assertRaises(ssl.SSLError):
                server.__enter__()
        self.assertTrue(directories)
        self.assertTrue(all(not pathlib.Path(directory).exists() for directory in directories))
        self.assertIsNone(getattr(server, 'server_proc', None))
        self.assertFalse(hasattr(server, 'ssl_context'))

    def test_bind_failure_stops_process_and_cleans_files(self):
        directories = []
        temporary_directory = tempfile.TemporaryDirectory

        def record_directory(*args, **kwargs):
            directory = temporary_directory(*args, **kwargs)
            directories.append(directory.name)
            return directory

        with socket.socket() as occupied:
            occupied.bind(('127.0.0.1', 0))
            occupied.listen()
            server = FileServer(protocol='https', address='127.0.0.1',
                                port=occupied.getsockname()[1], timeout=0.2)
            with mock.patch.object(https.tempfile, 'TemporaryDirectory', record_directory):
                with self.assertRaisesRegex(Exception, 'HTTPS server did not start'):
                    server.__enter__()
            self.assertIsNone(server.server_proc)
            self.assertFalse(hasattr(server, 'ssl_context'))
        self.assertTrue(directories)
        self.assertTrue(all(not pathlib.Path(directory).exists() for directory in directories))


if __name__ == '__main__':
    unittest.main()
