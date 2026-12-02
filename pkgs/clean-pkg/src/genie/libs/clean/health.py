"""Schema for the optional Clean Health configuration."""

from genie.metaparser.util.schemaengine import Any, ListOf, Optional, Or

HEALTH_CHECKS_SCHEMA = Or(bool, {
    Optional('checks'): Or(ListOf(str), {Any(): bool}),
    Optional('health_file'): str,
    Optional('health_settings'): dict,
    Optional('health_tc_sections'): Or(str, ListOf(str)),
    Optional('health_tc_uids'): Or(str, ListOf(str)),
    Optional('health_tc_groups'): Or(str, ListOf(str)),
})
