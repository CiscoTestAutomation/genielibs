"""IOS XE OTV configuration APIs."""

from unicon.core.errors import SubCommandFailure


def configure_otv_site(device, site_identifier, bridge_domain):
    """Configure an OTV site identifier and its site bridge-domain.

    Args:
        device (`obj`): Device object.
        site_identifier (`str`): OTV site identifier.
        bridge_domain (`int` or `str`): Site bridge-domain number.

    Raises:
        SubCommandFailure: Failed to configure the OTV site.
    """
    commands = [
        f"otv site bridge-domain {bridge_domain}",
        f"otv site-identifier {site_identifier}",
    ]
    try:
        device.configure(commands)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure OTV site: {e}")


def unconfigure_otv_site(device, site_identifier, bridge_domain):
    """Remove an OTV site identifier and its site bridge-domain.

    Args:
        device (`obj`): Device object.
        site_identifier (`str`): OTV site identifier.
        bridge_domain (`int` or `str`): Site bridge-domain number.

    Raises:
        SubCommandFailure: Failed to remove the OTV site configuration.
    """
    commands = [
        f"no otv site bridge-domain {bridge_domain}",
        f"no otv site-identifier {site_identifier}",
    ]
    try:
        device.configure(commands)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not unconfigure OTV site: {e}")


def configure_otv_overlay(
    device,
    overlay_id,
    join_interface,
    mode,
    adjacency_server=False,
    adjacency_server_ip=None,
    control_group=None,
    data_group=None,
    data_group_prefix=24,
):
    """Configure an OTV overlay in unicast or multicast mode.

    Args:
        device (`obj`): Device object.
        overlay_id (`int` or `str`): Overlay interface number.
        join_interface (`str`): OTV join interface.
        mode (`str`): OTV mode, either ``unicast`` or ``multicast``.
        adjacency_server (`bool`): Configure this site as the unicast
            adjacency server.
        adjacency_server_ip (`str`, optional): Remote unicast adjacency server.
        control_group (`str`, optional): Multicast control group.
        data_group (`str`, optional): Multicast data group.
        data_group_prefix (`int`): Data-group prefix length.

    Raises:
        ValueError: Invalid or incomplete mode-specific parameters.
        SubCommandFailure: Failed to configure the OTV overlay.
    """
    if mode not in ("unicast", "multicast"):
        raise ValueError("mode must be 'unicast' or 'multicast'")

    commands = [
        f"interface Overlay {overlay_id}",
        f"otv join-interface {join_interface}",
    ]
    if mode == "unicast":
        if adjacency_server:
            commands.append("otv adjacency-server unicast-only")
        elif adjacency_server_ip:
            commands.append(
                f"otv use-adjacency-server {adjacency_server_ip} unicast-only"
            )
        else:
            raise ValueError(
                "adjacency_server or adjacency_server_ip is required in unicast mode"
            )
    else:
        if not control_group or not data_group:
            raise ValueError(
                "control_group and data_group are required in multicast mode"
            )
        commands.extend(
            [
                f"otv control-group {control_group}",
                f"otv data-group {data_group}/{data_group_prefix}",
            ]
        )

    try:
        device.configure(commands)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure OTV overlay {overlay_id}: {e}"
        )


def configure_otv_bridge_domain(device, age_time, overlay, delayed_deletion_interval):
    """Configure OTV bridge-domain aging and overlay ISIS deletion behavior.

    Args:
        device (`obj`): Device object.
        age_time (`int` or `str`): OTV bridge-domain MAC aging time.
        overlay (`str`): OTV overlay name used by ISIS.
        delayed_deletion_interval (`int` or `str`): ISIS delayed deletion time.

    Raises:
        SubCommandFailure: Failed to configure OTV bridge-domain behavior.
    """
    commands = [
        f"bridge-domain otv default age-time {age_time}",
        f"otv isis {overlay}",
        f" delayed-deletion-interval {delayed_deletion_interval}",
    ]
    try:
        device.configure(commands)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure OTV bridge-domain behavior: {e}"
        )
