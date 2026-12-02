""" File utils base class for HTTP on IOSXR devices. """

from urllib.parse import urlparse

from ..fileutils import FileUtils as FileUtilsXRBase


class FileUtils(FileUtilsXRBase):
    COPY_CONFIG_TEMPLATE = ['http client source-interface ipv4 {interface}']

    COPY_CONFIG_VRF_TEMPLATE = ['http client vrf {vrf}', 'http client source-interface ipv4 {interface}']

    def _normalize_destination_filename(self, destination):
        if destination:
            # proto://server:port//filename.bin -> /filename.bin
            # bootflash:/filename.bin -> /filename.bin
            try:
                p = urlparse(destination)
                # if destination ends with a slash, assume it's a directory
                # rather than a filename
                if not p.path.endswith('/'):
                    return p.path.replace('//', '/')
            except Exception:
                pass
