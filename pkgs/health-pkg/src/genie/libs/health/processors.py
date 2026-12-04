"""Construct Health processors for test scripts and Clean stages."""

import functools
import importlib


def build_health_processors(source, sections, health_settings, reconnect=None,
                            affect_result=True):
    """Build reportable context processors using a Health dispatcher.

    This factory owns the result-policy handoff: it supplies the same value
    for AEtest's ``result_rollup`` and the dispatcher's ``affect_result``
    parameter. Dispatchers must honor that policy; the standard
    ``Health.health_dispatcher`` applies it before executing either phase.

    Health results remain visible in processor reports in both modes. With
    ``affect_result=True``, findings roll up to the wrapped section and
    unexpected check-execution exceptions propagate to AEtest. With False,
    findings stay on the Health processor; the standard dispatcher logs
    unexpected check-execution exceptions and reports Errored without
    changing the wrapped section's result. Clean and the test-script plugin
    both use the default True.

    Args:
        source (dict): ``pkg`` and ``class`` identifying the Health dispatcher
            class, for example ``{'pkg': 'genie.libs.health',
            'class': 'health.Health'}``. The class is instantiated once for
            this processor collection.
        sections (list): Ordered ``test_sections`` entries from a Health
            datafile, mapping each check name to its action list.
        health_settings (dict): Settings exposed to actions through
            ``testscript.health_settings``. Passed to the dispatcher unchanged.
        reconnect (dict or None): Connectivity retry options passed to the
            dispatcher, such as ``max_time`` and ``interval``. Defaults to None.
        affect_result (bool): Whether Health results affect the wrapped
            section. Defaults to True. Reporting stays enabled when False.

    Returns:
        list: ``functools.partial`` objects ready to attach as AEtest context
        processors, one per named check, in datafile order.

    Raises:
        ValueError: The source configuration is missing.
        ImportError: The configured source module cannot be imported.
        AttributeError: The source module does not expose the configured class.
    """
    from pyats.aetest.processors.decorator import ProcessorDecorator

    if not source:
        raise ValueError("Couldn't find 'pyats_health_processors' source")
    module_name = source.get('pkg', '')
    class_path = '.'.join([module_name, source.get('class', '')]).split('.')
    health_class = getattr(importlib.import_module('.'.join(class_path[:-1])),
                           class_path[-1])
    health = health_class()
    built = []
    for section in sections:
        for name, data in section.items():
            decorated = ProcessorDecorator().context(
                func=health.health_dispatcher,
                name='pyATS Health Check {}'.format(name))
            built.append(functools.partial(
                decorated, report=True, result_rollup=affect_result,
                parameters={'reconnect': reconnect,
                            'health_settings': health_settings,
                            'name': name, 'data': data,
                            'affect_result': affect_result,
                            'suppress_logs': True}))
    return built
