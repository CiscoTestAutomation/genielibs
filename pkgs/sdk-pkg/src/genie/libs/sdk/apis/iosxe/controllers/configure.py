"""Configuration APIs for IOS XE controllers."""

import logging

from unicon.core.errors import SubCommandFailure

log = logging.getLogger(__name__)


def configure_controller_t3_channel_group(
    device, controller_id, cable_length, t1_number, channel_group, timeslots
):
    """Configure a T1 channel group on a T3 controller.

    Args:
        device (obj): Device to configure.
        controller_id (str): T3 controller identifier, such as ``0/0/0``.
        cable_length (str): Cable length value for the T3 controller.
        t1_number (str): T1 number within the T3 controller.
        channel_group (str): Channel-group number to configure.
        timeslots (str): T1 timeslots to assign to the channel group.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the controller configuration fails.
    """
    commands = [
        f"controller t3 {controller_id}",
        f"cablelength {cable_length}",
        f"t1 {t1_number} channel-group {channel_group} timeslots {timeslots}",
    ]
    try:
        device.configure(commands)
    except SubCommandFailure as exc:
        raise SubCommandFailure(
            f"Failed to configure T1 channel-group {channel_group} on T3 "
            f"controller {controller_id}. Error: {exc}"
        ) from exc


def unconfigure_controller_t3_channel_group(
    device, controller_id, cable_length, t1_number, channel_group, timeslots
):
    """Remove a T1 channel group and cable-length setting from a T3 controller.

    Args:
        device (obj): Device to configure.
        controller_id (str): T3 controller identifier, such as ``0/0/0``.
        cable_length (str): Cable length value to remove from the controller.
        t1_number (str): T1 number within the T3 controller.
        channel_group (str): Channel-group number to remove.
        timeslots (str): Timeslots specified on the channel group.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the controller configuration removal fails.
    """
    commands = [
        f"controller t3 {controller_id}",
        f"no cablelength {cable_length}",
        f"no t1 {t1_number} channel-group {channel_group} timeslots {timeslots}",
    ]
    try:
        device.configure(commands)
    except SubCommandFailure as exc:
        raise SubCommandFailure(
            f"Failed to remove T1 channel-group {channel_group} from T3 "
            f"controller {controller_id}. Error: {exc}"
        ) from exc
