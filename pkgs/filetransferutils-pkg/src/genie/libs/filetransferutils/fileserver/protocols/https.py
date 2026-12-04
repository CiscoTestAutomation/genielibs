import datetime
import logging
import os
import pathlib
import ssl
import tempfile
import uuid

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from .http import (
    FileServer as HTTPFileServer,
    ThreadingHTTPServer,
    HTTPRequestHandler,
    REQUEST_TIMEOUT,
)

log = logging.getLogger(__name__)


class ThreadingHTTPSServer(ThreadingHTTPServer):
    def finish_request(self, request, client_address):
        # TLS handshakes run in request threads, not the accept loop.
        request.settimeout(REQUEST_TIMEOUT)
        try:
            with self.ssl_context.wrap_socket(request, server_side=True) as secured:
                try:
                    super().finish_request(secured, client_address)
                finally:
                    # Preserve rejection responses even when request bodies are unread.
                    self.shutdown_request(secured)
        except OSError:
            log.debug('Closed failed TLS request from %s', client_address,
                      exc_info=True)


class FileServer(HTTPFileServer):
    """Ephemeral HTTPS file server with a unique, public certificate identity."""

    protocol = 'https'

    def start_server(self):
        hostname = 'pyats-{}.local'.format(uuid.uuid4().hex)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
        now = datetime.datetime.now(datetime.timezone.utc)
        certificate = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None),
                           critical=True)
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname)]),
                           critical=False)
            .sign(key, hashes.SHA256())
            .public_bytes(serialization.Encoding.PEM)
        )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        # Load in the parent before forking so no certificate files survive startup.
        with tempfile.TemporaryDirectory(prefix='pyats-https-') as directory:
            cert_path = pathlib.Path(directory) / 'certificate.pem'
            key_path = pathlib.Path(directory) / 'key.pem'
            cert_path.write_bytes(certificate)
            with open(os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                              0o600), 'wb') as stream:
                stream.write(key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption()))
            context.load_cert_chain(cert_path, key_path)
        self.ssl_context = context
        try:
            info = super().start_server()
        finally:
            del self.ssl_context
        info.update(protocol=self.protocol, hostname=hostname,
                    certificate=certificate.decode('ascii'))
        return info

    def create_server(self, server_address):
        server = ThreadingHTTPSServer(server_address, HTTPRequestHandler)
        server.ssl_context = self.ssl_context
        return server
