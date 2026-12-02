import os
import base64
import contextlib
import logging
import pathlib
import socket
import http.server
import tempfile
import threading
import urllib.parse
import uuid

from pyats import log as pyats_log
from pyats.topology.credentials import Credentials
from pyats.utils.secret_strings import SecretString, to_plaintext
from python_multipart import MultipartParser
from python_multipart.decoders import Base64Decoder, QuotedPrintableDecoder
from python_multipart.exceptions import FormParserError, MultipartParseError
from python_multipart.multipart import parse_options_header
from urllib.parse import urlparse, unquote


from ..server import FileServer as BaseFileServer

DEFAULT_PORT = 0
REQUEST_TIMEOUT = 30

log = logging.getLogger(__name__)


class HTTPRequestHandler(http.server.SimpleHTTPRequestHandler):

    def upload_path(self, filename):
        server_dir = pathlib.Path(self.server.directory).resolve()
        filename = pathlib.Path(filename)
        if '..' in filename.parts:
            raise PermissionError('Upload path escapes server directory')
        filepath = (server_dir / filename).resolve()
        try:
            filepath.relative_to(server_dir)
        except ValueError as exc:
            raise PermissionError('Upload path escapes server directory') from exc
        return filepath

    def read_body(self, length):
        remaining = length
        while remaining:
            data = self.rfile.read(min(remaining, 64 * 1024))
            if not data:
                raise EOFError('Incomplete request body')
            remaining -= len(data)
            yield data

    def publish_upload(self, source, target):
        target = self.upload_path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target = self.upload_path(target)
        try:
            mode = target.stat().st_mode
        except FileNotFoundError:
            pass
        else:
            # Preserve access permissions without promoting uploaded content to setuid/setgid.
            source.chmod(mode & 0o777)
        os.replace(source, target)

    def receive_multipart(self, filename, length):
        _, options = parse_options_header(self.headers.get('Content-Type'))
        boundary = options.get(b'boundary')
        if not boundary or not length:
            raise MultipartParseError('Missing multipart boundary or body')
        staged = []
        stream = writer = encoding = None
        quoted_tail = b''
        header_name, header_value = bytearray(), bytearray()
        ended = False
        try:
            with contextlib.ExitStack() as files:
                def on_part_begin():
                    nonlocal encoding, quoted_tail
                    encoding = None
                    quoted_tail = b''

                def on_header_begin():
                    header_name.clear()
                    header_value.clear()

                def on_header_field(data, start, end):
                    header_name.extend(data[start:end])

                def on_header_value(data, start, end):
                    if header_name.lower() == b'content-transfer-encoding':
                        header_value.extend(data[start:end])

                def on_header_end():
                    nonlocal encoding
                    if header_name.lower() == b'content-transfer-encoding' and encoding is None:
                        encoding = bytes(header_value).strip().lower()

                def on_headers_finished():
                    nonlocal stream, writer
                    target = pathlib.Path(filename)
                    if staged:
                        target = target.with_name(
                            '{}_{}{}'.format(target.stem, len(staged), target.suffix))
                    target = self.upload_path(target)
                    stream = files.enter_context(open(
                        pathlib.Path(self.server.staging_directory) / uuid.uuid4().hex, 'xb'))
                    staged.append((pathlib.Path(stream.name), target))
                    decoder = {b'base64': Base64Decoder,
                               b'quoted-printable': QuotedPrintableDecoder}.get(encoding)
                    writer = decoder(stream) if decoder is not None else stream

                def on_part_data(data, start, end):
                    nonlocal quoted_tail
                    data = data[start:end]
                    if encoding == b'base64':
                        # MIME base64 permits folded whitespace between encoded bytes.
                        data = data.translate(None, b' \t\r\n')
                    elif encoding == b'quoted-printable':
                        # Keep partial escapes out of the decoder's chunk boundaries.
                        data = quoted_tail + data
                        tail_start = data.rfind(b'=', max(0, len(data) - 2))
                        quoted_tail = data[tail_start:] if tail_start >= 0 else b''
                        if tail_start >= 0:
                            data = data[:tail_start]
                    written = writer.write(data)
                    if writer is stream and written != len(data):
                        raise OSError('Incomplete file write')

                def on_part_end():
                    if writer is not stream:
                        if quoted_tail:
                            writer.write(quoted_tail)
                        writer.finalize()
                    stream.close()

                def on_end():
                    nonlocal ended
                    ended = True

                callbacks = {
                    'on_part_begin': on_part_begin,
                    'on_header_begin': on_header_begin,
                    'on_header_field': on_header_field,
                    'on_header_value': on_header_value,
                    'on_header_end': on_header_end,
                    'on_headers_finished': on_headers_finished,
                    'on_part_data': on_part_data,
                    'on_part_end': on_part_end,
                    'on_end': on_end,
                }
                parser = MultipartParser(boundary, callbacks, max_size=length)
                for data in self.read_body(length):
                    parser.write(data)
                parser.finalize()
                # finalize() does not check for a terminating boundary.
                if not ended:
                    raise MultipartParseError('Missing final multipart boundary')
            targets = [self.upload_path(target) for _, target in staged]
            for target in targets:
                if target.is_dir():
                    raise IsADirectoryError(str(target))
            for (source, _), target in zip(staged, targets):
                self.publish_upload(source, target)
        finally:
            for source, _ in staged:
                source.unlink(missing_ok=True)

    def receive_raw(self, filename, length):
        staged_path = None
        try:
            with open(pathlib.Path(self.server.staging_directory) / uuid.uuid4().hex, 'xb') as stream:
                staged_path = pathlib.Path(stream.name)
                for data in self.read_body(length):
                    if stream.write(data) != len(data):
                        raise OSError('Incomplete file write')
            self.publish_upload(staged_path, filename)
        finally:
            if staged_path is not None:
                staged_path.unlink(missing_ok=True)

    def do_AUTHHEAD(self):
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Test"')
        self.send_header("Content-type", "text/html")
        self.end_headers()

    def do_POST(self):
        self.do_PUT()

    def do_PUT(self):
        try:
            if self.server.auth:
                if self.headers.get(
                        "Authorization") != "Basic " + self.server.auth:
                    self.do_AUTHHEAD()
                    return
            # Translate path to the local filename
            server_dir = pathlib.Path(self.server.directory)
            path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
            filepath = self.upload_path(path.lstrip('/'))
            log.debug(f'Receiving file {path} to location {server_dir}')
            length = self.headers.get('Content-Length')
            if length is None:
                self.send_error(411, 'Content-Length is required')
                return
            try:
                length = length.strip()
                if not length.isascii() or not length.isdecimal():
                    raise ValueError('Invalid Content-Length')
                length = int(length)
            except ValueError:
                self.send_error(400, 'Invalid Content-Length')
                return
            if self.server.staging_directory is None:
                self.send_error(503, 'Upload staging is unavailable')
                return
            # Signal to device that we are ready to receive the file data
            if self.headers.get('Expect', '') == '100-continue':
                self.send_response_only(100)
                self.end_headers()
            if 'multipart' in self.headers.get('Content-Type', ''):
                self.receive_multipart(filepath, length)
            else:
                self.receive_raw(filepath, length)
            self.send_response(201, "Created")
            self.end_headers()

        except PermissionError:
            self.send_error(403, 'Upload path is not permitted')
        except EOFError:
            self.send_error(400, 'Incomplete request body')
        except FormParserError:
            self.send_error(400, 'Invalid multipart request body')
        except TimeoutError:
            self.send_error(408, 'Request body timed out')
        except Exception:
            log.error('Unable to receive file', exc_info=True)
            self.send_error(500, 'Unable to receive file')

    def do_GET(self):
        self.directory = self.server.directory
        log.debug(f'Sending file {self.path} from location {self.directory}')
        if self.server.auth:
            if self.headers.get(
                    "Authorization") != "Basic " + self.server.auth:
                self.do_AUTHHEAD()
                return
        super().do_GET()


class ThreadingHTTPServer(http.server.ThreadingHTTPServer):
    """Concurrent requests confined to the isolated server process."""

    def __init__(self, server_address, RequestHandlerClass, bind_and_activate=True):
        self.address_family = socket.getaddrinfo(
            server_address[0] or None, server_address[1],
            type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE)[0][0]
        super().__init__(server_address, RequestHandlerClass, bind_and_activate)
        # Preserve the former ForkingMixIn's 40-worker ceiling.
        self.request_slots = threading.BoundedSemaphore(40)

    def process_request(self, request, client_address):
        self.request_slots.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            self.request_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.request_slots.release()

    def finish_request(self, request, client_address):
        '''Closes a stale request

        Closes a request after being inactive for REQUEST_TIMEOUT seconds
        '''
        request.settimeout(REQUEST_TIMEOUT)
        try:
            http.server.HTTPServer.finish_request(self, request, client_address)
        except BrokenPipeError:
            # We catch [Errno 32] Broken pipe from first Hello packet
            log.debug("Cleaned up the following request: %s", str(request))


class FileServer(BaseFileServer):
    '''FileServer for http protocol

    Starts a HTTP server in another process and returns address information
    '''
    protocol = 'http'

    def start_server(self):
        local_dir = pathlib.Path(self.server_info.get('path', '/'))
        local_dir.mkdir(parents=True, exist_ok=True)
        self.staging_directory = None
        try:
            staging_parent = pathlib.Path(tempfile.gettempdir())
            # Keep default read-only roots usable, without crossing filesystems.
            if staging_parent.stat().st_dev != local_dir.stat().st_dev:
                staging_parent = local_dir
            self.staging_directory = tempfile.TemporaryDirectory(
                prefix='pyats-http-upload-', dir=staging_parent)
        except OSError as exc:
            log.warning('Upload staging is unavailable; downloads remain enabled: %s', exc)
        try:
            return super().start_server()
        except Exception:
            self.stop_server()
            raise

    def stop_server(self):
        server_proc = getattr(self, 'server_proc', None)
        if server_proc is not None and server_proc.pid is None:
            self.server_proc = None
        super().stop_server()
        staging_directory = getattr(self, 'staging_directory', None)
        if staging_directory is not None:
            staging_directory.cleanup()
            self.staging_directory = None

    def create_server(self, server_address):
        return ThreadingHTTPServer(server_address, HTTPRequestHandler)

    def run_server(self):
        # Run server in separate process
        address = self.server_info.get('address', '0.0.0.0')
        port = self.server_info.get('port', DEFAULT_PORT)
        local_dir = self.server_info.get('path', '/')
        # use authentication by default
        http_auth = self.server_info.get('custom', {}).get('http_auth', True)

        # Set up logging for the server
        logfile = self.server_info.get('logfile', None)
        if logfile:
            local_logger = logging.getLogger(__name__)
            local_logger.setLevel(logging.DEBUG)
            local_logger.propagate = False
            http_handler = pyats_log.TaskLogHandler(logfile)
            local_logger.addHandler(http_handler)

        # Setup local HTTP server
        server_address = (address, port)
        httpd = self.create_server(server_address)
        httpd.directory = local_dir
        httpd.staging_directory = (
            self.staging_directory.name if self.staging_directory is not None else None)
        local_port = httpd.server_port

        if http_auth:
            creds = self.server_info.get('credentials', {}).get(self.protocol, {})
            username = creds.get('username', self._generate_credential())
            password = creds.get(
                'password',
                SecretString.from_plaintext(self._generate_credential()))

            httpd.auth = base64.b64encode(
                "{}:{}".format(username, to_plaintext(password)).encode()).decode()
        else:
            httpd.auth = None

        # Send new info back to parent process
        self.queue.put({
            'port': local_port,
            'path': local_dir,
            'credentials': Credentials({
                self.protocol: {
                    'username': username,
                    'password': password
                }
            }) if http_auth else {}
        })

        # Keep process alive
        httpd.serve_forever()

    def verify_server(self):
        """ No verification is done.

        This is on purpose, it does not always work
        e.g. if local VPN is preventing connectivity.
        """
        pass
