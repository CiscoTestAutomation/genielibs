"""Prepare pyATS Health datafiles for execution around Clean stages."""

import copy
import fcntl
import hashlib
import inspect
import json
import logging
import multiprocessing
import os
import re
from argparse import Namespace
from types import SimpleNamespace

import yaml

from genie.harness.datafile.loader import TriggerdatafileLoader
from genie.libs.health import health_yamls
from genie.libs.health.processors import build_health_processors
from pyats.utils.dicts import recursive_update
from pyats.utils.yaml.dumper import OrderedSafeDumper
from pyats.easypy import runtime


log = logging.getLogger(__name__)
_MISSING = object()


def _stage_selectors(value, section_selector=False):
    """Adapt Health section selectors without changing action payloads."""
    if isinstance(value, dict):
        return {key: _stage_selectors(
            item, key in ('health_tc_sections', 'health_sections'))
            for key, item in value.items()}
    if isinstance(value, list):
        return [_stage_selectors(item, section_selector) for item in value]
    if section_selector:
        translated = {'type:TestCase': 'type:TestSection',
                      'type:CommonSetup': r'^Connect(?:\(\d+\))?$'}.get(value, value)
        if translated != value:
            log.info('Translating Clean Health selector %s to %s', value, translated)
        return translated
    return value


def load_clean_health(device, configuration):
    """Load configured built-in checks or a custom pyATS Health datafile.

    Args:
        device: The device being cleaned, with an associated testbed.
        configuration (dict): ``checks`` selects named built-in checks;
            ``health_file`` selects a custom Health datafile. Optional
            ``health_settings`` overrides settings in that datafile.

    Returns:
        dict: Source, settings, reconnect parameters, and Health sections.

    Raises:
        ValueError: Neither checks nor a Health datafile was supplied, or an
            unknown built-in check is requested.
    """
    checks = configuration.get('checks')
    health_file = configuration.get('health_file')
    if not checks and not health_file:
        raise ValueError('health_checks must define checks or health_file')

    loader = TriggerdatafileLoader(testbed=device.testbed)
    if health_file:
        loaded = loader.load(health_file)
    else:
        with open(health_yamls.pyats_health_yaml) as stream:
            loaded = loader.load(stream.read())

    root = loaded.get('pyats_health_processors', {})
    if not root.get('source') or not root.get('test_sections'):
        raise ValueError('Health datafile must define a source and test_sections')
    settings = copy.deepcopy(root.get('health_settings') or {})
    builtin_checks = set(settings.get('checks', {}))
    recursive_update(settings, configuration.get('health_settings') or {})
    sections = copy.deepcopy(root['test_sections'])
    if checks:
        enabled = {name for name, enabled in checks.items() if enabled} \
            if isinstance(checks, dict) else set(checks)
        if not health_file:
            unknown = enabled - builtin_checks
            if unknown:
                raise ValueError('Unknown built-in health checks: {}'.format(
                    ', '.join(sorted(unknown))))
            settings['checks'] = {name: name in enabled for name in builtin_checks}
            sections = [entry for entry in sections if any(
                name == 'get_testcase_name' or name in enabled or
                (name.endswith('_pre_check') and name[:-10] in enabled)
                for name in entry)]
        else:
            # A custom file defines its own checks and settings. An optional
            # selection narrows the datafile's named sections.
            sections = [entry for entry in sections if any(name in enabled for name in entry)]
            missing = enabled - {name for entry in sections for name in entry}
            if missing:
                raise ValueError('Health sections not found: {}'.format(
                    ', '.join(sorted(missing))))
    sections = _stage_selectors(sections)
    settings['devices'] = {device.name: device.os}
    return {'source': root['source'], 'settings': settings,
            'reconnect': root.get('reconnect'), 'sections': sections}


def clean_health_processors(prepared):
    """Build the same reportable Health dispatchers used by test scripts."""
    return build_health_processors(prepared['source'], prepared['sections'],
                                   prepared['settings'], prepared['reconnect'])


def _supports_archive_collection(device, function):
    """Check the resolved device API without changing shared API dispatch."""
    try:
        api = device.api.get_api(function, device)
        return 'collect_to_runinfo' in inspect.signature(api).parameters
    except (AttributeError, LookupError, NotImplementedError, TypeError, ValueError):
        return False


def _collection_actions(value, baseline_only, archive_dir, device, settings):
    """Use the existing Health APIs' verified archive collection mode."""
    if isinstance(value, list):
        return [_collection_actions(item, baseline_only, archive_dir, device, settings)
                for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: _collection_actions(item, baseline_only, archive_dir, device, settings)
              for key, item in value.items()}
    if 'api' in result:
        action = result['api']
        if action.get('function') in ('health_core', 'health_crashinfo'):
            arguments = action.setdefault('arguments', {})
            if action['function'] == 'health_core':
                if not _supports_archive_collection(device, 'health_core'):
                    # Keep existing platform Health checks available while
                    # leaving file cleanup to APIs with verified collection.
                    arguments.update(delete_core=False, protocol='scp',
                                     remote_device=None, remote_path=None)
                    log.info('Running the platform core check without archive collection')
                    return result
            arguments.update(collect_to_runinfo=True, baseline_only=baseline_only,
                             archive_dir=archive_dir)
            if action['function'] == 'health_crashinfo':
                directories = settings.get('crashinfo_default_dir', {}).get(device.os)
                if directories is not None:
                    arguments['default_dir'] = directories
            action.setdefault('include', []).append(
                "value_operator('scan_error_count', '==', 0)")
            # Remote destinations belong to the test-script Health workflow.
            # Clean keeps its collected evidence in the run archive.
            for key in ('remote_device', 'remote_path', 'remote_via', 'protocol', 'vrf'):
                arguments.pop(key, None)
            delete_files = settings.get('delete_files', True)
            if action['function'] == 'health_core':
                arguments['delete_core'] = delete_files and not baseline_only
            else:
                arguments.update(copy_files=not baseline_only,
                                 delete_files=delete_files and not baseline_only)
    return result


class CleanHealthIntegration:
    """Own one device's Health adaptation inside a Clean worker process.

    Discovery creates one integration per device and prepares its datafile.
    Clean then calls ``start()`` once, ``processors()`` before each stage,
    ``stage_finished()`` after each non-skipped stage, and ``finish()`` in its
    iterator's finally block. Stages execute sequentially within this worker;
    other workers have their own integrations and Health runtime state.

    ``CleanHealthRuntime`` initializes and archives the worker's settings,
    writes its results, restores the previous runtime attributes, and shuts
    down a synchronization manager only when it created that manager.

    ``connected_stage_completed`` tracks whether a stage has finished with
    the device connected, regardless of the stage result. It controls initial
    built-in pre-check scheduling and deferral of artifact checks. It does
    not certify a successful filesystem scan. The SDK APIs separately own
    per-filesystem baselines in ``runtime.health_data``; a failed scan can
    still require a baseline after this scheduling flag becomes True.

    Args:
        device: Device owned by this Clean worker, with its testbed attached.
        configuration (dict): Per-device ``health_checks`` configuration.
        reporter: Optional Clean reporter providing the worker's run directory.
    """

    def __init__(self, device, configuration, reporter=None):
        self.device = device
        self.configuration = _stage_selectors(configuration)
        self.prepared = load_clean_health(device, self.configuration)
        self.builtin = not configuration.get('health_file')
        self.connected_stage_completed = False
        self.runtime = CleanHealthRuntime(device, self.configuration, reporter)

    def start(self):
        self.runtime.start(self.prepared)

    def finish(self):
        self.runtime.finish()

    def processors(self):
        prepared = dict(self.prepared)
        if not self.builtin:
            return clean_health_processors(prepared)
        sections = []
        for section in self.prepared['sections']:
            name = next(iter(section))
            if (name in ('crashinfo', 'crashinfo_pre_check') and
                    not _supports_archive_collection(self.device, 'health_crashinfo')):
                log.info('Skipping unsupported crashinfo archive collection')
                continue
            if name.endswith('_pre_check'):
                if self.connected_stage_completed:
                    continue
            elif (not self.connected_stage_completed and not self.device.connected and
                  name in ('core', 'crashinfo')):
                # Defer artifact checks until the first connected scan has
                # recorded the files that predate Clean.
                continue
            sections.append(_collection_actions(
                section, name.endswith('_pre_check'), self.runtime.archive_dir, self.device,
                self.prepared['settings']))
        prepared['sections'] = sections
        return clean_health_processors(prepared)

    def stage_finished(self):
        if self.device.connected:
            self.connected_stage_completed = True


class CleanHealthRuntime:
    """Provide pyATS Health runtime state inside a single Clean worker.

    Clean may run before an easypy task or under standalone Kleenex. In either
    case the Health task plugin has not initialized the state needed by the
    Health dispatcher and SDK APIs. Keep that state per worker and write a
    per-device report so concurrent Clean workers do not overwrite each other.
    """

    _ATTRIBUTES = ('job', 'tasks', 'args', 'synchro', 'reporter', 'health_data', 'health_results')

    def __init__(self, device, configuration, reporter=None):
        self.device = device
        self.configuration = configuration
        self.reporter = reporter
        self.previous = {}
        self.manager = None

    def start(self, prepared=None):
        for name in self._ATTRIBUTES:
            self.previous[name] = getattr(runtime, name, _MISSING)
        try:
            if getattr(runtime, 'synchro', None) is None:
                self.manager = multiprocessing.Manager()
                runtime.synchro = self.manager
            if getattr(runtime, 'job', None) is None:
                runtime.job = SimpleNamespace(testbed=self.device.testbed, uid='kleenex')
            if not getattr(getattr(runtime, 'tasks', None), '_tasks', ()):
                # The shared Health action runner expects a task ID even when
                # Clean executes before easypy starts its first test task.
                tasks = getattr(runtime, 'tasks', None)
                runtime.tasks = copy.copy(tasks) if tasks is not None else SimpleNamespace()
                runtime.tasks._tasks = [SimpleNamespace(taskid='Clean')]
            if getattr(runtime, 'reporter', None) is None and self.reporter is not None:
                runtime.reporter = self.reporter
            args = copy.copy(getattr(runtime, 'args', None) or Namespace())
            for name in ('health_notify_webex', 'health_webex'):
                if not hasattr(args, name):
                    setattr(args, name, False)
            for name in ('health_tc_sections', 'health_tc_uids', 'health_tc_groups',
                         'health_sections', 'health_uids', 'health_groups'):
                value = self.configuration.get(name)
                setattr(args, name, ' '.join(value) if isinstance(value, list) else value)
            runtime.args = args
            runtime.health_data = runtime.synchro.dict()
            with open(health_yamls.health_config) as stream:
                report_settings = yaml.safe_load(stream) or {}
            runtime.health_results = runtime.synchro.dict()
            runtime.health_results.update(report_settings)
            runtime.health_results['health_data'] = runtime.synchro.list()
            if prepared is not None:
                self._archive_datafile(prepared)
        except Exception:
            self._restore()
            raise

    def _archive_datafile(self, prepared):
        """Preserve each worker's translated Health data in the run archive."""
        data = {'pyats_health_processors': {
            'source': prepared['source'],
            'health_settings': prepared['settings'],
            'reconnect': prepared['reconnect'],
            'test_sections': prepared['sections']}}
        for name in ('health_tc_sections', 'health_tc_uids', 'health_tc_groups'):
            if name in self.configuration:
                data[name] = self.configuration[name]
        filename = os.path.join(self.archive_dir, 'pyats_clean_health.yaml')
        try:
            # Clean workers share the run directory. Hold the lock across the
            # read and write so each device keeps its own effective datafile.
            with open(filename, 'a+') as stream:
                fcntl.flock(stream, fcntl.LOCK_EX)
                stream.seek(0)
                archive = yaml.safe_load(stream) or {}
                archive.setdefault('devices', {})[self.device.name] = data
                stream.seek(0)
                stream.truncate()
                yaml.dump(archive, stream, Dumper=OrderedSafeDumper,
                          default_flow_style=False)
            log.info('Saved Clean Health datafile for %s to %s',
                     self.device.name, filename)
        except (OSError, yaml.YAMLError):
            log.exception('Unable to archive Clean Health datafile for %s', self.device.name)

    @property
    def archive_dir(self):
        """Return the archive root for easypy or standalone Clean."""
        return (getattr(self.reporter, 'runinfo_dir', None) or
                getattr(self.reporter, 'directory', None) or runtime.directory)

    def finish(self):
        try:
            if getattr(runtime, 'health_results', None) is not None:
                safe_name = re.sub(r'[^A-Za-z0-9_.-]', '_', self.device.name)
                digest = hashlib.sha256(self.device.name.encode()).hexdigest()[:12]
                directory = os.path.join(self.archive_dir, 'clean_health',
                                         '{}-{}'.format(safe_name, digest))
                os.makedirs(directory, exist_ok=True)
                report = {'health_settings': runtime.health_results.get('health_settings', {}),
                          'health_data': list(runtime.health_results.get('health_data', []))}
                filename = os.path.join(directory, 'health_results.json')
                if os.path.exists(filename):
                    with open(filename) as stream:
                        report['health_data'] = json.load(stream).get('health_data', []) + report['health_data']
                with open(filename, 'w') as stream:
                    json.dump(report, stream, ensure_ascii=False, indent=2)
        except (OSError, ValueError, TypeError):
            log.exception('Unable to write Clean Health results')
        finally:
            self._restore()

    def _restore(self):
        for name, value in self.previous.items():
            if value is _MISSING:
                if hasattr(runtime, name):
                    delattr(runtime, name)
            else:
                setattr(runtime, name, value)
        if self.manager is not None:
            self.manager.shutdown()
