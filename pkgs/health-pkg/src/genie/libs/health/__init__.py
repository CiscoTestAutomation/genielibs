'''
    Module:
        genie.libs.health

    Description:
        This is the sub-component of Genie for `genie.libs.health`.

'''

# metadata
__version__ = "26.11"
__author__ = 'Cisco Systems Inc.'
__contact__ = ['asg-genie-support@cisco.com', 'pyats-support-ext@cisco.com']
__copyright__ = 'Copyright (c) 2020, Cisco Systems Inc.'

from genie import abstract
abstract.declare_package(feature="health")

__all__ = ['__version__', '__author__', '__contact__', '__copyright__',
           'abstract', 'DEFAULT_TOKENS', 'Health']


def __getattr__(name):
    if name == 'Health':
        from .health import Health
        globals()['Health'] = Health
        return Health
    raise AttributeError("module {!r} has no attribute {!r}".format(
        __name__, name))


def __dir__():
    return sorted(set(globals()) | set(__all__))
