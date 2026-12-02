"""Resolution order for registered FileUtils implementations."""

import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from genie.abstract import Lookup
from genie.libs.filetransferutils.bases import fileutils as base


class FakeLookup:
    def __init__(self, *tokens, packages):
        self.package = SimpleNamespace(token_vals={
            'os': {'iosxe'}, 'protocol': {'scp'}})
        if isinstance(packages, dict):
            self.filetransferutils = next(iter(packages.values()))


class TestLookupPriority(unittest.TestCase):

    def test_registered_packages_follow_bundled_package(self):
        first = SimpleNamespace(__name__='first')
        second = SimpleNamespace(__name__='second')
        bundled = SimpleNamespace(__name__='bundled')
        entrypoints = (
            SimpleNamespace(name='first', load=lambda: first),
            SimpleNamespace(name='second', load=lambda: second),
        )
        try:
            with patch.object(base, 'get_entry_points', return_value=entrypoints), \
                    patch.object(base, 'filetransferutils', bundled):
                base.get_filetransferutils_packages.cache_clear()
                self.assertEqual(base.get_filetransferutils_packages(),
                                 (bundled, first, second))
        finally:
            base.get_filetransferutils_packages.cache_clear()

    def test_specific_implementation_precedes_generic_extension(self):
        class Specific(base.FileUtilsBase):
            pass

        class Generic(base.FileUtilsBase):
            pass

        extension = SimpleNamespace(fileutils=SimpleNamespace(FileUtils=Generic))
        bundled = SimpleNamespace(plugins=SimpleNamespace(
            iosxe=SimpleNamespace(scp=SimpleNamespace(
                fileutils=SimpleNamespace(FileUtils=Specific)))))
        with patch.object(base, 'Lookup', FakeLookup), \
                patch.object(base, 'get_filetransferutils_packages',
                             return_value=(bundled, extension)):
            result = base.FileUtilsBase._resolve_fileutils_class(
                os='iosxe', protocol='scp')
        self.assertIs(result, Specific)

    def test_extension_wins_at_same_specificity(self):
        class Extension(base.FileUtilsBase):
            pass

        class Bundled(base.FileUtilsBase):
            pass

        def package(implementation):
            return SimpleNamespace(plugins=SimpleNamespace(
                iosxe=SimpleNamespace(scp=SimpleNamespace(
                    fileutils=SimpleNamespace(FileUtils=implementation)))))

        with patch.object(base, 'Lookup', FakeLookup), \
                patch.object(base, 'get_filetransferutils_packages',
                             return_value=(package(Bundled), package(Extension))):
            result = base.FileUtilsBase._resolve_fileutils_class(
                os='iosxe', protocol='scp')
        self.assertIs(result, Extension)

    def make_extension(self, directory, specific=True):
        """Create an importable extension for real Genie Lookup coverage."""
        name = 'test_fileutils_extension_' + uuid4().hex
        root = Path(directory) / name
        root.mkdir()
        declaration = (
            'from genie import abstract\n'
            "abstract.declare_package(feature='filetransferutils', "
            "order=['os', 'protocol'])\n"
        )
        implementation = (
            'from genie.libs.filetransferutils.bases.fileutils '
            'import FileUtilsBase\n'
            'class FileUtils(FileUtilsBase):\n    pass\n'
        )
        if specific:
            (root / '__init__.py').write_text(declaration)
            for path, token in (
                    ('plugins', 'abstract.declare_token()'),
                    ('plugins/iosxe', "abstract.declare_token(os='iosxe')"),
                    ('plugins/iosxe/scp',
                     "abstract.declare_token(protocol='scp')")):
                location = root / path
                location.mkdir(parents=True)
                (location / '__init__.py').write_text(
                    'from genie import abstract\n' + token + '\n'
                    + ('from .fileutils import FileUtils\n'
                       if path.endswith('scp') else ''))
            (root / 'plugins/iosxe/scp/fileutils.py').write_text(
                implementation)
        else:
            (root / '__init__.py').write_text(
                'from .fileutils import FileUtils\n' + declaration)
            (root / 'fileutils.py').write_text(implementation)
        return name

    def test_real_lookup_extension_overrides_same_path(self):
        with tempfile.TemporaryDirectory() as directory:
            name = self.make_extension(directory)
            sys.path.insert(0, directory)
            try:
                extension = importlib.import_module(name)
                packages = (base.filetransferutils, extension)
                with patch.object(base, 'get_filetransferutils_packages',
                                  return_value=packages):
                    merged = Lookup('iosxe', 'scp', packages=packages)
                    resolved = base.FileUtilsBase._resolve_fileutils_class(
                        os='iosxe', protocol='scp')
                    parent = base.FileUtilsBase(os='iosxe', _parent=True)
                    child = parent.get_child('scp')
                self.assertIs(resolved, merged.fileutils.FileUtils)
                self.assertIs(child.__class__, resolved)
                self.assertTrue(resolved.__module__.startswith(name))
            finally:
                sys.path.remove(directory)
                for module_name in list(sys.modules):
                    if module_name == name or module_name.startswith(name + '.'):
                        del sys.modules[module_name]

    def test_real_lookup_specific_bundled_beats_generic_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            name = self.make_extension(directory, specific=False)
            sys.path.insert(0, directory)
            try:
                extension = importlib.import_module(name)
                packages = (base.filetransferutils, extension)
                with patch.object(base, 'get_filetransferutils_packages',
                                  return_value=packages):
                    merged = Lookup('iosxe', 'scp', packages=packages)
                    resolved = base.FileUtilsBase._resolve_fileutils_class(
                        os='iosxe', protocol='scp')
                self.assertIs(resolved, merged.fileutils.FileUtils)
                self.assertFalse(resolved.__module__.startswith(name))
                self.assertIn('iosxe.scp', resolved.__module__)
            finally:
                sys.path.remove(directory)
                for module_name in list(sys.modules):
                    if module_name == name or module_name.startswith(name + '.'):
                        del sys.modules[module_name]

    def test_real_lookup_later_extension_wins_same_path(self):
        with tempfile.TemporaryDirectory() as directory:
            names = (self.make_extension(directory),
                     self.make_extension(directory))
            sys.path.insert(0, directory)
            try:
                first, second = (importlib.import_module(name)
                                 for name in names)
                packages = (base.filetransferutils, first, second)
                with patch.object(base, 'get_filetransferutils_packages',
                                  return_value=packages):
                    merged = Lookup('iosxe', 'scp', packages=packages)
                    resolved = base.FileUtilsBase._resolve_fileutils_class(
                        os='iosxe', protocol='scp')
                self.assertIs(resolved, merged.fileutils.FileUtils)
                self.assertTrue(resolved.__module__.startswith(names[1]))
            finally:
                sys.path.remove(directory)
                for module_name in list(sys.modules):
                    if any(module_name == name or
                           module_name.startswith(name + '.')
                           for name in names):
                        del sys.modules[module_name]

    def test_unrelated_implementation_is_rejected(self):
        with patch.object(base.FileUtilsBase, '_resolve_fileutils_class',
                          return_value=object):
            with self.assertRaises(TypeError):
                base.FileUtilsBase(os='iosxe', protocol='scp')


if __name__ == '__main__':
    unittest.main()
