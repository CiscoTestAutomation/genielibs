# Python
import logging
from functools import partial
from collections import OrderedDict
from typing import Any, Iterator, Optional as TypingOptional

# pyATS
from pyats import aetest
from pyats import results
from pyats.results import Passed, Passx, Failed, Errored, Skipped
from pyats.aetest import Testcase
from pyats.aetest.container import TestContainer
from pyats.log.utils import banner
from pyats.aetest import processors
from pyats.clean.bases import BaseCleaner
from pyats.clean.exceptions import CleanRetryRequest
from pyats.aetest.parameters import ParameterDict
from pyats.aetest.sections import TestSection
from pyats.aetest.signals import ResultSignal

# Genie
from genie.harness.utils import load_class
from genie.libs.clean.utils import (
    pretty_schema_exception,
    get_clean_function,
    load_clean_json,
    get_image_handler)
from genie.metaparser.util.schemaengine import Schema, Optional
from genie.libs.clean.recovery import recovery_processor, block_section
from genie.libs.clean.recovery.recovery import RecoveryOutcome
from genie.libs.clean.health import HEALTH_CHECKS_SCHEMA

# Logger
log = logging.getLogger(__name__)

NOT_A_STAGE = ['device_recovery', 'health_checks', 'images', 'order', 'mgt_itf', 'template', 'resources']

GLOBAL_STAGE_REUSE_LIMIT = 3


def _recovery_before_health(section, processor, steps):
    """Run recovery before Health on normal and exceptional stage exits.

    AEtest closes context processors before post-processors when a stage
    raises. A recovery context placed before the Health contexts preserves
    the same recovery-before-Health order on either exit path.
    """
    try:
        yield
    except ResultSignal as signal:
        section.result = signal.result
        raise
    except Exception as error:
        section.result = Errored.clone(str(error))
        raise
    finally:
        section.parent.device_recovery_processor(
            section=section, processor=processor, steps=steps)

REUSE_LIMIT_MSG = """\n
*** Terminating Genie Clean ***
\u0020
To protect against an infinite loop scenario.
\u0020
stage_reuse_limit = {limit}
{stage} ran {limit} times
"""


class StageSection(TestSection):

    def __str__(self):
        '''Context __str__

        Formats the logging output

        Example
        -------
            >>> str(section)
        '''
        return 'stage %s' % self.uid


class BaseStage(TestContainer):
    """ Container for class based clean stages.

    This container enables executing an instantiated class just like a function.
    Class methods are executed based on the run_order list defined. If a method
    in the exec_order list does not exist within the class an AttributeError
    will be raised.

    Examples
    --------
        >>> class Stage(BaseStage):
        ...     exec_order = ['func1', 'func2']
        ...     def func2(self):
        ...         print("I am func2")
        ...     def func1(self):
        ...         print("I am func1")
        ...
        >>> stage = Stage()
        >>> stage()
        I am func1
        I am func2

        >>> class Stage(BaseStage):
        ...     exec_order = ['func1', 'some_other_func', 'func2']
        ...     def func1(self):
        ...         print("I am func1")
        ...     def func2(self):
        ...         print("I am func2")
        ...
        >>> stage = Stage()
        >>> stage()
        Traceback (most recent call last):
          (snip)
        AttributeError: The class variable 'exec_order' from <class '__main__.Stage'> contains undefined methods: some_other_func
    """

    exec_order = []

    def __call__(self, **parameters):
        # Update the parameters with user provided
        self.parameters.update(parameters)

        for func in self:
            # Retrieve a partial func with all func args populated
            func = self.apply_parameters(func, self.parameters)

            # Run it
            func()

    def __iter__(self):

        if not self.exec_order:
            raise AttributeError(
                f"The class variable 'exec_order' from {self.__class__} is empty "
                f"or not defined.")

        undefined_methods = []
        methods = []

        # Ensure all methods are defined and retrieve them
        for method_name in self.exec_order:
            try:
                method = getattr(self, method_name)
            except AttributeError:
                undefined_methods.append(method_name)
            else:
                methods.append(method)

        if undefined_methods:
            raise AttributeError(
                f"The class variable 'exec_order' from {self.__class__} contains "
                f"undefined methods: {', '.join(undefined_methods)}")

        return iter(methods)


class CleanTestcase(Testcase):
    """Execute one device's ordered stages with shared generated-testbed state.

    ``testbed_config`` is injected into every stage's parameter dictionary. A
    stage may add fragments to it without depending on Kleenex internals. A
    coordinated stage receives ``coordination_context`` explicitly; the
    owning cleaner and worker handle transport after the testcase succeeds.
    """

    def __init__(
            self, device: Any, global_stage_reuse_limit: int, *args: Any,
            testbed_config: TypingOptional[Any] = None,
            coordination_context: TypingOptional[Any] = None,
            **kwargs: Any) -> None:
        """Initialize a device Clean testcase and its shared stage context.

        Args:
            device: Genie device whose configured stages will execute.
            global_stage_reuse_limit: Default maximum executions per stage.
            *args: Positional arguments forwarded to the AEtest testcase.
            testbed_config: Optional collector shared with every clean stage so
                stages can publish runtime testbed changes.
            coordination_context: Optional process-safe context shared by
                coordinated Clean stages.
            **kwargs: Keyword arguments forwarded to the AEtest testcase.
        """
        # Retain device execution state and the worker-owned collector that
        # stages will access through their parameter dictionaries.
        self.device = device
        self.global_stage_reuse_limit = global_stage_reuse_limit
        self.testbed_config = testbed_config
        self.coordination_context = coordination_context
        self.stages = {}
        self.device_recovery_processor = None
        self.clean_health = None
        self.image_handler = get_image_handler(device)
        self.history = OrderedDict()
        super().__init__(*args, **kwargs)

    def __iter__(self) -> Iterator[Any]:
        '''Built-in function __iter__

        Generator function, yielding each testable item within this container
        in the order of appearance inside the test cases. This is the main
        mechanism that allows looping through CleanTestcase Section's child
        items.

        Yields
        ------
            StageSection
                The next configured clean stage with resolved parameters.
        '''
        self.discover()
        if self.clean_health:
            self.clean_health.start()
        try:
            yield from self._iterate_stages()
        finally:
            if self.clean_health:
                self.clean_health.finish()

    def _iterate_stages(self):
        """Execute discovered stages with recovery and Health processors."""
        used_uids = {}

        order = self.device.clean['order']
        while True:
            for stage in order:
                if stage not in self.stages:
                    raise Exception("Stage '{}' has no configuration"
                                    " in clean.yaml for device {}"
                                    .format(stage, self.device.name))

                # Check if stage has hit execution limits to protect
                # against an infinite loop scenario
                count = len(used_uids.get(stage, []))
                limit = self.stages[stage]['stage_reuse_limit'] or \
                        self.global_stage_reuse_limit

                if count >= limit:
                    # Dont log this for every remaining stage
                    if not aetest.executer.goto:
                        log.error(banner(REUSE_LIMIT_MSG.format(
                            stage=stage, limit=limit)))

                    aetest.executer.goto_result = results.Blocked
                    aetest.executer.goto = [['Infinite loop scenario', str]]

                # If image handler has a method to update this section - execute it
                if self.image_handler:
                    self.image_handler.update_section(stage, update_history=True)

                cls = self.stages[stage]['func']

                # Get a unique ID for the section
                cls_name = stage.split('__')[0]
                if cls_name not in used_uids:
                    used_uids[cls_name] = []
                    cls.uid = cls.__name__
                else:
                    cls.uid = f"{cls.__name__}({len(used_uids[cls_name])+1})"

                used_uids[cls_name].append(cls.uid)

                cls.parameters = ParameterDict()
                cls.parameters['device'] = self.device
                if self.clean_health:
                    cls.parameters['testbed'] = self.device.testbed

                args = self.stages[stage]['args']
                for parameter, value in args.items():
                    cls.parameters[parameter] = value

                # Inject after configured arguments when the collector exists,
                # preserving legacy values with pre-collector pyATS versions.
                if self.testbed_config is not None:
                    cls.parameters['testbed_config'] = self.testbed_config
                if self.coordination_context is not None:
                    cls.parameters['coordination_context'] = \
                        self.coordination_context

                had_processors = '__processors__' in cls.__dict__
                original_processors = getattr(cls, '__processors__', None)
                if self.device_recovery_processor or self.clean_health:
                    health_processors = (self.clean_health.processors()
                                         if self.clean_health else [])
                    recovery_post = ([self.device_recovery_processor]
                                     if self.device_recovery_processor else [])
                    if self.device_recovery_processor and self.clean_health:
                        context = processors.context(
                            _recovery_before_health, name='Clean device recovery')
                        health_processors.insert(0, partial(context, report=True))
                        recovery_post = []
                    if original_processors is not None:
                        # Work on a copy of local or inherited processors so
                        # reused stages and their base classes stay unchanged.
                        cls.__processors__ = original_processors.copy()
                    processors.add(cls, context=health_processors, post=recovery_post)
                    if self.device_recovery_processor:
                        cls.__processors__.prepend(pre=[block_section])

                stage_class = cls
                try:
                    cls = cls()
                    cls.__name__ = cls.__uid__
                    cls.history = self.history
                    cls.history[cls.uid] = cls

                    new_section = StageSection(cls, parent=self)

                    # For some unknown reason, this is required for internal arguments
                    # like 'steps' and 'section' to be propagated. Do not remove.
                    cls.parameters.internal = new_section.parameters.internal

                    yield new_section
                finally:
                    if self.device_recovery_processor or self.clean_health:
                        if had_processors:
                            stage_class.__processors__ = original_processors
                        elif '__processors__' in stage_class.__dict__:
                            del stage_class.__processors__

                # The stage, recovery, and Health processors have completed.
                if new_section.result != Skipped and self.clean_health:
                    self.clean_health.stage_finished()

                # Recovery processors record flow decisions on the testcase so
                # the stage result remains owned by the stage itself.
                recovery_outcome = self.parameters.get(
                    'recovery_outcomes', {}).pop(new_section.uid, None)
                if not isinstance(recovery_outcome, RecoveryOutcome):
                    recovery_outcome = None

                recovery_continue = bool(
                    recovery_outcome and recovery_outcome.continue_clean)
                recovery_terminate = bool(
                    recovery_outcome and recovery_outcome.terminate_clean)

                if recovery_outcome and recovery_outcome.retry_clean:
                    self.parameters['clean_retry_request'] = recovery_outcome

                if recovery_outcome and \
                        recovery_outcome.clean_flow_result is not None:
                    # TestResult += rolls the clean-flow outcome into the
                    # testcase result using pyATS result precedence.
                    self.result += recovery_outcome.clean_flow_result

                if recovery_terminate:
                    # Recovery already decided clean cannot continue. Set the
                    # AEtest goto result/reason used to block remaining stages.
                    aetest.executer.goto_result = results.Blocked
                    msg = recovery_outcome.reason or \
                          '{} recovery requested clean termination'.format(
                              new_section.uid)
                    aetest.executer.goto = [[msg, str]]

                # If recovery did not make a continue/terminate decision, use
                # the standard clean flow driven by the original stage result.
                if not recovery_continue and not recovery_terminate:
                    pass_order = self.stages[stage]['change_order_if_pass']
                    if pass_order and new_section.result in [Passed, Passx]:
                        msg = "Due to 'change_order_if_pass' the order of clean " \
                              "is changed to:\n- " + "\n- ".join(pass_order)
                        log.warning(msg)
                        order = pass_order
                        if self.image_handler:
                            self.image_handler.update_image_references(cls)
                        break

                    fail_order = self.stages[stage]['change_order_if_fail']
                    if fail_order and new_section.result in [Failed, Errored]:
                        msg = "Due to 'change_order_if_fail' the order of clean " \
                              "is changed to:\n- " + "\n- ".join(fail_order)
                        log.warning(msg)
                        order = fail_order

                        # In this case we do not want the overall clean result to
                        # be failed. Leave the section result alone but change the
                        # parents to Passed.
                        new_section.parent.parent.result = Passed
                        new_section.parent.result = Passed
                        new_section.result = Passed
                        break

                    if new_section.result not in [Passed, Passx, Skipped]:
                        # Dont log this for every remaining stage
                        if not aetest.executer.goto:
                            log.error(banner("*** Terminating Genie Clean ***"))

                        aetest.executer.goto_result = results.Blocked
                        msg = '{} has {}'.format(new_section.uid, new_section.result)
                        aetest.executer.goto = [[msg, str]]

                # image handler updates latest image
                if self.image_handler:
                    self.image_handler.update_image_references(cls)

            else:
                # Every stage in 'order' successfully ran
                # Break from while loop to finish clean
                break

    def discover(self):
        """ Discovers and loads all clean stages defined within the clean
        yaml file. During loading validate that each stage is a TestSection.
        Once loading is complete a schema validation is executed to ensure
        the data provided is valid.
        """
        clean_schema = {}
        clean_to_validate = {}

        # pop the image_management config as its not a real stage
        image_management_config = self.device.clean.pop('image_management', {})
        if self.image_handler and image_management_config:
            self.image_handler.override_stage_images = image_management_config.get('override_stage_images', True)

        # order is mandatory so verify schema
        clean_schema['order'] = list
        if 'order' in self.device.clean:
            clean_to_validate['order'] = self.device.clean['order']

        # device_recovery is optional so verify schema only if provided
        device_recovery_data = self.device.clean.get('device_recovery')
        if device_recovery_data:
            clean_schema['device_recovery'] = recovery_processor.schema
            clean_to_validate['device_recovery'] = device_recovery_data

            # Setup and save the device recovery processor for later
            # use in __iter__()
            self.device_recovery_processor = partial(
                recovery_processor, **self.device.clean['device_recovery'])
            # To enable recovery processor report
            self.device_recovery_processor.__report__ = True

        if 'health_checks' in self.device.clean:
            clean_schema['health_checks'] = HEALTH_CHECKS_SCHEMA
            clean_to_validate['health_checks'] = self.device.clean['health_checks']

        clean_json = load_clean_json()
        # Verify schema and load each stage
        for stage in self.device.clean:
            if stage in NOT_A_STAGE:
                continue

            if self.image_handler:
                self.image_handler.update_section(stage)

            stage_data = self.device.clean[stage] or {}
            if 'source' not in stage_data:
                # Attempt to load from clean json
                stage_func = get_clean_function(stage, clean_json, self.device)
            else:
                # Attempt to load from the provided source
                stage_func = load_class(stage_data, self.device)

            if hasattr(stage_func, 'schema'):
                clean_schema[stage_func.__name__] = stage_func.schema

                # Add schema that is common to all stages
                clean_schema[stage_func.__name__].update({
                        Optional('source'): dict
                })

                clean_to_validate[stage_func.__name__] = stage_data

            # Save for use later in __iter__()
            self.stages[stage] = {
                'func': stage_func,
                'change_order_if_pass': stage_data.pop('change_order_if_pass', None),
                'change_order_if_fail': stage_data.pop('change_order_if_fail', None),
                'stage_reuse_limit': stage_data.pop('stage_reuse_limit', None),
                'args': stage_data
            }

        try:
            Schema(clean_schema).validate(clean_to_validate)
        except Exception as e:
            raise pretty_schema_exception(e)

        health_config = self.device.clean.get('health_checks', False)
        if health_config is True:
            raise ValueError('health_checks must explicitly define checks or health_file')
        if health_config is not False:
            from genie.libs.health.clean import CleanHealthIntegration
            self.clean_health = CleanHealthIntegration(self.device, health_config,
                                                       reporter=self.reporter)


class DeviceClean(BaseCleaner):
    """Adapt a pyATS device into the Genie stage-based Clean implementation.

    The inherited generated-testbed collector is forwarded to CleanTestcase so
    stage functions can publish topology changes through their normal parameter
    injection mechanism.
    """

    def clean(
            self, device: Any, reporter: TypingOptional[Any] = None,
            *args: Any, coordination_context: TypingOptional[Any] = None,
            **kwargs: Any) -> None:
        """Execute configured Genie Clean stages for one pyATS device.

        Args:
            device: pyATS device selected by the Kleenex worker.
            reporter: Optional device reporter used for stage-level results.
            *args: Reserved positional arguments retained for compatibility.
            coordination_context: Optional process-safe coordination context
                passed explicitly by Kleenex for coordinated Clean.
            **kwargs: Reserved keyword arguments retained for compatibility.

        Raises:
            CleanRetryRequest: If recovery requests another complete attempt.
            Exception: If the completed Clean testcase has a failing result.
        """

        global_stage_reuse_limit = getattr(
            self, 'global_stage_reuse_limit', GLOBAL_STAGE_REUSE_LIMIT)

        # Pass the BaseCleaner collector by identity so every stage contributes
        # to the worker's eventual generated-testbed message. ``getattr`` keeps
        # callers that bypass BaseCleaner initialization backward compatible.
        clean_testcase = CleanTestcase(
            device, global_stage_reuse_limit,
            testbed_config=getattr(self, 'testbed_config', None),
            coordination_context=coordination_context)
        if reporter:
            clean_testcase.reporter = reporter.testcase(clean_testcase)

        with clean_testcase:
            # 1. Figure out what section to run
            # 2. Run them
            result = clean_testcase()

            retry_request = clean_testcase.parameters.get(
                'clean_retry_request')

            if retry_request:
                # Reset AEtest flow state so the next worker begins at the
                # first configured stage instead of inheriting this attempt's
                # termination signal.
                aetest.executer.goto_result = results.Skipped
                aetest.executer.goto = []

                raise CleanRetryRequest(
                    retry_request.reason,
                    stage=retry_request.stage_uid)

            if not result:
                # change back to defaults so consecutive runs in a script wont
                # automatically block because of prior failure
                aetest.executer.goto_result = results.Skipped
                aetest.executer.goto = []

                raise Exception("Clean {result}.".format(result=str(result)))


class PyatsDeviceClean(DeviceClean):

    def clean(
            self, device, reporter=None, *args, coordination_context=None,
            **kwargs):
        super().clean(
            device, reporter, *args,
            coordination_context=coordination_context, **kwargs)
