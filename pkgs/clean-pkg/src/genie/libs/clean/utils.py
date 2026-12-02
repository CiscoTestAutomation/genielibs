'''
Common Utilities for Genie Clean
'''

# Python
import time
import re
import os
import logging
import json
import importlib
from functools import wraps
from unittest.mock import patch

# Genie
from genie.libs import clean
from genie.clean.extend import ExtendClean
from genie.abstract import AbstractTree, Lookup
from genie.abstract.decorator import with_deprecation_context
from genie.harness.utils import load_class
from genie.metaparser.util.schemaengine import Schema, Optional, Any, Or
from genie.metaparser.util.exceptions import (
    SchemaMissingKeyError,
    SchemaTypeError,
    SchemaUnsupportedKeyError)
from genie.metaparser.util import merge_dict

# pyATS
from pyats.topology.loader import load as testbed_loader
from pyats.topology.loader.markup import TestbedMarkupProcessor
from pyats.utils.yaml import Loader
from pyats.utils.import_utils import get_entry_points
from pyats.utils.yaml.markup import Processor as MarkupProcessor
from pyats.utils.schemaengine import Use as PyatsUse
from pyats.utils.commands import do_lint

# Unicon
from unicon.core.errors import StateMachineError
from unicon.eal.dialogs import Dialog

# Logger
log = logging.getLogger(__name__)

CLEAN_MODULE_NAME = 'genie.libs.clean'
CLEAN_PLUGIN_ENTRYPOINT = CLEAN_MODULE_NAME

clean_json = None

NETCONF_PROCESS_STATE_COMMAND = 'show platform software yang-management process state'
NETCONF_REQUIRED_PROCESSES = ["nesd", "syncfd", "ncsshd", "dmiauthd", "ndbmand", "pubd"]


def _parse_netconf_process_state_output(output):
    """Parse NETCONF process state output for clean-stage fallback handling."""

    yang_state = {}
    processes = {}

    confd_pattern = re.compile(r".*Confd +Status: +(?P<status>.+)$")
    process_pattern = re.compile(
        r"^(?P<process>\S+) +(?P<status>(?:Running|Not +Running)) +"
        r"(?P<state>(?:Active|Not +Active|Not +Applicable|Down|Reset|Init|Failed|Invalid))$"
    )

    for line in output.splitlines():
        line = line.strip()

        match = confd_pattern.match(line)
        if match:
            yang_state["confd-status"] = match.group("status")
            continue

        match = process_pattern.match(line)
        if match:
            group = match.groupdict()
            processes[group["process"]] = {
                "status": group["status"],
                "state": group["state"],
            }

    if processes:
        yang_state["processes"] = processes

    return yang_state


def _get_netconf_process_state(device):
    """Return parsed NETCONF process state and parser fallback exception, if any."""

    try:
        return device.parse(NETCONF_PROCESS_STATE_COMMAND), None
    except Exception as exc:
        output = device.execute(NETCONF_PROCESS_STATE_COMMAND)
        return _parse_netconf_process_state_output(output), exc


def _get_netconf_not_ready_reason(yang_state, required_processes=NETCONF_REQUIRED_PROCESSES):
    """Return why NETCONF is not ready, or None when all required processes are ready."""

    confd_status = yang_state.get("confd-status")
    if confd_status != "Started":
        return f"confd-status is {confd_status!r}"

    processes = yang_state.get("processes", {})
    for process in required_processes:
        process_state = processes.get(process, {})
        status = process_state.get("status")
        state = process_state.get("state")

        if process == "ncsshd":
            ready = status == "Running" and state in ("Not Applicable", "Active")
        else:
            ready = status == "Running" and state == "Active"

        if not ready:
            return f"{process} status={status!r} state={state!r}"

    return None


def clean_schema(schema):
    """decorator for defining schema"""
    def schema_decorator(func):
        @wraps(func)
        def wrapped(section, *args, **kwargs):
            return func(section, *args, **kwargs)
        wrapped.schema = schema
        return wrapped
    return schema_decorator

def find_clean_variable(section, key):
    # a set makes sure values are unique
    found = set()
    for stage, data in section.history.items():
        if key in data.parameters:
            value = data.parameters[key]
            # todo handle dict value
            # the value could be either a string or list
            found.update(value if isinstance(value, list) else [value])

    return list(found)

def print_message(spawn, message, raise_exception=False):
    if raise_exception:
        spawn.log.error(message)
        raise Exception(message)
    else:
        spawn.log.info(message)

def verify_num_images_provided(image_list, expected_images=1):
    num_images = len(image_list)
    if num_images != expected_images:
        log.warning("Expecting {} images, however {} images provided".\
                    format(expected_images, num_images))
        return False
    else:
        log.info("Provided {} image(s) as expected".format(num_images))
        return True

def _apply_configuration(device, configuration=None, configuration_from_file=None,
                         file=None, configure_replace=False, timeout=60,
                         copy_directly_to_startup=False, error_pattern=None):
    if configuration or configuration_from_file and not file:
        # Apply raw configuration using configure service

        if configuration_from_file:
            log.info("Reading configuration from '{}'"
                     .format(configuration_from_file))

            with open(configuration_from_file, 'r') as f:
                configuration = f.read()

        log.info("Applying configuration on '{}'".format(device.name))
        try:
            accept = Dialog([
                [r'ACCEPT\? \(yes/\[no\]\):', 'sendline(yes)', None, True, False]
            ])
            if error_pattern is None:
                device.configure(configuration, timeout=timeout, reply=accept)
            else:
                device.configure(configuration, timeout=timeout, error_pattern=error_pattern, reply=accept)
        except Exception as e:
            if isinstance(e, StateMachineError):
                # StateMachineError is expected as the hostname could change after
                # applying config. Reconnect to the device and learn new hostname.

                log.warning("Device hostname might have changed. Attempting to "
                            "recover...")

                try:
                    device.destroy()
                except Exception:
                    pass # This is fine as long as we can reconnect

                try:
                    device.connect(learn_hostname=True)
                except Exception as e:
                    # Cannot reconnect, stop clean
                    log.error("Failed to reconnect to device after applying "
                              "configuration on {}".format(device.name))
                    raise e from None

            else:
                # Something else went wrong, stop clean
                raise e

    elif file and not configuration:
        # Apply configuration from file

        try:
            if copy_directly_to_startup:
                log.info("Applying configuration from '{}' via "
                         "'copy to startup-config'".format(file))
                device.api.execute_copy_to_startup_config(
                    file=file, copy_config_timeout=timeout)
            elif configure_replace:
                log.info("Applying configuration from '{}' via "
                         "'configure replace'".format(file))
                device.api.restore_running_config(
                    path='', file=file, timeout=timeout)
            else:
                log.info("Applying configuration from '{}' via "
                         "'copy to running-config'".format(file))
                device.api.execute_copy_to_running_config(
                    file=file, copy_config_timeout=timeout)
        except Exception:
            # Best effort, until Unicon supports 'learn_hostname' in configure
            # and execute services.
            # ----------------------------------------------------------------

            # If the configuration API fails, we dont know if it timed out
            # due to hostname change or if the configuration failed to apply.
            # This is because the exception raised for either is the same
            # type of exception

            log.warning("The device hostname changed or the configuration "
                        "failed to apply. Attempting to recover...", exc_info=True)

            try:
                device.destroy()
            except Exception:
                pass  # This is fine as long as we can reconnect

            try:
                device.connect(learn_hostname=True)
            except Exception as e:
                log.error("Error while reconnecting to device '{}'"
                          .format(device.name))
                raise e

            # Reapply the configuration. If it passes, we know that it was
            # a hostname change that caused the exception. If it fails, we
            # know the configuration failed to apply.

            log.info("Reapplying the configuration to verify the cause of failure")

            try:
                if configure_replace:
                    device.api.restore_running_config(
                        path='', file=file, timeout=timeout)
                else:
                    device.api.execute_copy_to_running_config(
                        file=file, copy_config_timeout=timeout)
            except Exception as e:
                log.error("Configuration failed to apply on '{}'"
                          .format(device.name))
                raise e

            log.info("The configuration caused the hostname to change. "
                     "Continuing clean.")

def initialize_clean_sections(image_handler, order):
    '''Updates given section with images provided'''

    # Update section with image information if needed
    for section in order:
        getattr(image_handler, 'update_section')(section)

def load_clean_json():
    """get all clean data in json file"""
    global clean_json

    if clean_json:
        return clean_json

    try:
        mod = importlib.import_module(CLEAN_MODULE_NAME)
        functions = os.path.join(mod.__path__[0], "clean.json")
    except Exception:
        functions = ""
    if not os.path.isfile(functions):
        log.warning(
            "clean.json does not exist, make sure you "
            "are running with latest version of "
            "genie.libs.clean"
        )
        clean_json = AbstractTree()
    else:
        # Open all the parsers in json file
        with open(functions) as f:
            json_data = json.load(f)

        clean_json = AbstractTree.from_json(json_data,
                                              package=CLEAN_MODULE_NAME)

    eps = get_entry_points(CLEAN_PLUGIN_ENTRYPOINT)
    for entry in eps:
        log.info('Loading clean APIs from {}'.format(entry.module))

        ext = ExtendClean(entry.module)
        ext.extend()
        log.info("{} clean API count: {}".format(
            entry.module,
            len(ext.output.keys()) - 1))
        log.debug('{} clean APIs {}'.format(
            entry.module,
            json.dumps(ext.output, indent=4)
        ))

        extend_matrix = AbstractTree.from_json(ext.output,
                                                 package=CLEAN_MODULE_NAME)
        clean_json.update(extend_matrix)

    return clean_json

def get_clean_function(clean_name, clean_data, device):
    """From a clean function and device, return the function object"""

    # Support calling multiple time the same section
    name = clean_name.split('__')[0]

    # For legacy reasons support calling stage by camelcase or snakecase.
    # Example: ChangeBootVariable or change_boot_variable
    if '_' in name or name == name.lower():
        name = ''.join(word.title() for word in name.split('_'))

    if name == "Powercycle":
        # if 'powercycle' is passed for 'clean_name' argument, rather than
        # 'power_cycle', then resulting name is 'Powercycle'. It should be
        # 'PowerCycle'. Fix it here
        name = "PowerCycle"
        data = clean_data.get(name)
        
    if not name in clean_data:
        raise AttributeError(f"The clean stage '{name}' does not exist in the "
                             f"json file") from None

    # Load abstraction tokens
    tokens = Lookup.tokens_from_device(device, clean_data.order,
                                       package=CLEAN_MODULE_NAME)

    for matrix_ptr in clean_data.iter_lookup(tokens=tokens,
                                             top=name):
        try:
            clean_function = matrix_ptr.load_ptr()
            return with_deprecation_context(
                clean_function,
                matrix_ptr=matrix_ptr,
                abstract_tree=clean_data,
                tokens=tokens,
                top=name)
            # found clean stage, no need to check fallbacks
        except Exception:
            pass

    raise AttributeError(f"The clean stage '{name}' does not exist under the "
                         f"following abstraction tokens: {tokens}") from None

def format_missing_key_msg(missing_list):
    """Beautifully populate missing keys in to human readable format
    i.e
    """
    # indentation for each nested level
    indent = 4
    # find horizontal position of the arrow by using max missing path len plus
    # max missing key len
    max_path_len = max(map(len, missing_list))
    max_key_len = max(map(len, [l[-1] for l in missing_list]))

    missing_dict = {}
    for missing_key in missing_list:
        d = missing_dict
        for path in missing_key:
            d = d.setdefault(path, {})

    return _pprint_missing_key(missing_dict, max_path_len, max_key_len, indent)

def _pprint_missing_key(missing_dict, max_path_len, max_key_len, indent):
    """format missing key dict into a yaml-like human readable output"""

    def __pprint_missing_key(missing_dict, lines, level=0):

        for key, value in missing_dict.items():
            line = []
            # indentation
            line.extend([' '] * indent * level)
            # key and colon
            line.extend([key, ':'])
            if value:

                lines.append(''.join(line))
                __pprint_missing_key(value, lines, level=level + 1)

            else:
                key_len = len(key)
                line.extend([' '] * (
                        indent * (max_path_len - level) + (max_key_len - key_len)))
                line.append('   <<<')
                lines.append(''.join(line))

    lines = []
    __pprint_missing_key(missing_dict, lines)
    return '\n'.join(lines)

def pretty_schema_exception(e):
    if isinstance(e, SchemaMissingKeyError):
        # proto type
        return ValueError(
            "Clean schema check failed. The following keys are missing from clean yaml file:\n\n{}".format(
                format_missing_key_msg(e.missing_list)))
    elif isinstance(e, SchemaTypeError):
        return TypeError(
            "Clean schema check failed. Incorrect value type was provided for the "
            "following key:\n\n{}\n\nExpected type {} but got type {}".format(
                format_missing_key_msg([e.path]), str(e.type),
                type(e.data)))
    if isinstance(e, SchemaUnsupportedKeyError):
        return ValueError(
            "Clean schema check failed. The following keys are not supported:\n\n{}".format(
                format_missing_key_msg(e.unsupported_keys)))
    else:
        return e

def validate_clean(clean_file, testbed_file, lint=True):
    """ Validates the clean yaml using device abstraction to collect
        the proper schemas

        Args:
            clean_file (str/dict): clean datafile
            testbed_file (str/dict): testbed datafile
            lint (bool, optional): Do yaml linting on the clean_file

        Returns:
            {
                'warnings' ['Warning example', ...],
                'exceptions: [ValueError, ...]
            }
    """
    warnings = []
    exceptions = []
    validation_results = {'warnings': warnings, 'exceptions': exceptions}

    if lint:
        lint_messages = do_lint(clean_file)
        for message in lint_messages:
            # we want to use the str representation not the object
            warnings.append(str(message))

    # these sections are not true stages and therefore cant be loaded
    sections_to_ignore = [
        'images',
        'order',
        'image_management',
        'health_checks'
    ]

    base_schema = {
        Optional('clean_devices'): list,
        'cleaners': {
            Any(): {
                'module': str,
                Optional('devices'): list,
                Optional('platforms'): list,
                Optional('groups'): list,
                Any(): Any()
            }
        },
        'devices': {

        }
    }

    try:
        # Load yaml without parsing markup
        # Mock the use validate to prevent calling functions like
        # translate_host or import_from_name
        with patch.object(PyatsUse, 'validate') as mockvalid:
            # return data on Use.validate
            mockvalid.side_effect = lambda *x, **y: x[1]
            loaded_tb = testbed_loader(testbed_file,
                                       locations={},
                                       markupprocessor=TestbedMarkupProcessor(
                                           reference=True,
                                           callable=False,
                                           env_var=False,
                                           include_file=False,
                                           ask=False,
                                           encode=False))
    except Exception:
        exceptions.append(
            Exception("Could not load the testbed file. Use "
                      "'pyats validate testbed <file>' to validate "
                      "the testbed file.")
        )
        loaded_tb = testbed_loader({})

    loader = Loader(enable_extensions=True,
                    markupprocessor=MarkupProcessor(reference=True,
                                                    callable=False,
                                                    env_var=False,
                                                    include_file=False,
                                                    ask=False,
                                                    encode=False))

    try:
        clean_dict = loader.load(clean_file, locations={})
    except Exception as e:
        exceptions.append(e)
        return validation_results

    loader = Loader(enable_extensions=True,
                    markupprocessor=MarkupProcessor(reference=True,
                                                    callable=False,
                                                    env_var=False,
                                                    include_file=False,
                                                    ask=False,
                                                    encode=False))

    try:
        clean_dict = loader.load(clean_file, locations={})
    except Exception as e:
        exceptions.append(e)
        return validation_results

    try:
        clean_json = load_clean_json()
    except Exception as e:
        exceptions.append(e)

    from genie.libs.clean.recovery import recovery_processor
    from genie.libs.clean.health import HEALTH_CHECKS_SCHEMA

    for dev in clean_dict.get('devices', {}):
        schema = base_schema.setdefault('devices', {}).setdefault(dev, {})
        schema.update({Optional('order'): list})
        schema.update({Optional('device_recovery'): dict})
        schema.update({Optional('health_checks'): HEALTH_CHECKS_SCHEMA})
        schema.update({Optional('images'): Or(list, dict)})
        schema.update({Optional('image_management'): dict})

        clean_data = clean_dict["devices"][dev]

        try:
            dev = loaded_tb.devices[dev]
        except KeyError as e:
            warnings.append(
                "The device {dev} specified in the clean yaml does "
                "not exist in the testbed.".format(dev=e))
            # cant validate schema so allow anything under dev
            schema.update({Any(): Any()})
            continue
        except Exception as e:
            exceptions.append(e)
            schema.update({Any(): Any()})
            continue

        # update stages with image
        if clean_data.get('images'):
            setattr(dev, 'clean', clean_data)
            try:
                # Get abstracted ImageHandler class
                abstract = Lookup.from_device(dev, package=clean)
                ImageHandler = abstract.stages.image_handler.ImageHandler
                image_handler = ImageHandler(dev, dev.clean['images'])
                initialize_clean_sections(image_handler, clean_data['order'])
            except Exception as e:
                # If the device does not have custom.abstraction defined
                # then we cannot load the correct stages to test the
                # correct schema. Skip this device.
                exceptions.append(Exception(dev.name + ': ' + str(e)))
                schema.update({Any(): Any()})
                continue

        for section in clean_data:

            # ignore sections that aren't true stages
            if section in sections_to_ignore:
                continue

            if section == 'device_recovery':
                schema.update({'device_recovery': recovery_processor.schema})
                continue

            # when no data is provided under stage, change None to dict
            # this is needed for schema validation
            if clean_data[section] is None:
                clean_data[section] = {}

            clean_data[section].pop('change_order_if_fail', None)
            clean_data[section].pop('change_order_if_pass', None)

            # Load it up so we can grab the schema from the stage
            # If source isnt provided then check if it is inside the clean json
            try:
                if 'source' not in clean_data:
                    task = get_clean_function(section, clean_json, dev)
                else:
                    task = load_class(clean_data, dev)
            except Exception as e:
                # Stage cannot be found. Allow any schema to prevent schema error
                # and skip this stage
                exceptions.append(str(e))
                schema.update({section: Any()})
                continue

            # Add the stage schema to the base schema
            if hasattr(task, 'schema'):
                snake_case_class = re.sub(r"([A-Z])", r"_\1", task.__name__) \
                    .strip('_').lower()
                schema.update({Or(snake_case_class, task.__name__): task.schema})
    try:
        Schema(base_schema).validate(clean_dict)
    except Exception as e:
        exceptions.append(pretty_schema_exception(e))

    return validation_results

def remove_string_from_image(images, string):
    ''' Removes user given string from any provided image path

        Args:
            images (dict): List of image files to remove the user provided string from
            string (str): String to remove from the image path
    '''

    regex = re.compile(r'.*{}.*'.format(string))

    if not string or string == "/":
        return images
    else:
        return [item.replace(string, "") if regex.match(item) else item for item in images]

def get_image_handler(device):
    if device.clean.get('images'):
        # Get abstracted ImageHandler class
        abstract = Lookup.from_device(device, package=clean)
        ImageHandler = abstract.stages.image_handler.ImageHandler
        return ImageHandler(device, device.clean['images'])
    else:
        return None

def deprecate_stage(deprecated_in, removed_in=None, details=None):
    """ Used to deprecate pyATS clean stages.

    Args:
        deprecated_in (float): The pkg version when the stage was deprecated.
            Format is 'year.month'.

        removed_in (float, optional): The pkg version when the stage will
            be removed from the codebase. Format is 'year.month'.

        details (str): Any extra details to log. For example a replacement stage
            to use.
    """
    def wrapper(cls):

        msg = f"Clean stage '{cls.__name__}' deprecated in v{deprecated_in}."
        if removed_in:
            msg += f" Scheduled to be removed in v{removed_in}."
        if details:
            msg += f"\n{details}"

        def deprecate_msg(self):
            log.warning(msg)

            log.warning(f"\nSleeping for 15 seconds.")
            time.sleep(15)

        setattr(cls, 'deprecate_msg', deprecate_msg)
        cls.exec_order.insert(0, 'deprecate_msg')
        cls.__doc__ = msg

        return cls

    return wrapper

def get_clean_template(device, template='DEFAULT'):
    """API to return the clean template as a loaded dictionary."""

    # Check for other clean packages, if not fall back to generic clean
    eps = get_entry_points(CLEAN_PLUGIN_ENTRYPOINT)
    for entrypoint in eps:
        try:
            # Load the clean entry point
            clean_entry = entrypoint.load()
            if clean_entry:
                abstract = Lookup.from_device(device, packages={'entry': clean_entry})
                return getattr(abstract.entry.templates.templates, template)
        except Exception as e:
            continue
    else:
        abstract = Lookup.from_device(device, packages={'clean': clean})
        return getattr(abstract.clean.templates.templates, template)

def raise_(ex):
    """ General purpose raiser.
        Args:
        ex(exception): the exeption to be raised.
    """
    raise ex


def get_protected_files(device, image):
    '''
    Get a list of protected files from the packages.conf file.
    '''
    protected_image = image.split(":")[1]
    if protected_image.startswith("/"):
        protected_image = protected_image[1:]
    protected_files = [protected_image]
    try:
        output = device.execute(f"more bootflash:packages.conf")
    except Exception as e:
        log.error(
            f"Failed to check contents of packages.conf because of {e}"
        )
        return None
    for line in output.splitlines():
        if line.startswith("boot") or line.startswith("iso"):
            package = line.split()[-1]
            if package not in protected_files:
                protected_files.append(package)
    return protected_files
