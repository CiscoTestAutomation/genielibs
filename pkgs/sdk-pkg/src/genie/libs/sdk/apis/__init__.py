from genie import abstract

SDK_API_ABSTRACT_ORDER = [
    'origin', 'os', 'type', 'platform', 'model', 'submodel', 'pid',
    'chassis_type', 'version', 'os_flavor', 'revision',
]

abstract.declare_package(order=SDK_API_ABSTRACT_ORDER)
