"""IOS XE NHRP configuration APIs."""

from unicon.core.errors import SubCommandFailure


def configure_ip_nhrp_server_only(device, interface):
    """Enable an interface as an NHRP server-only interface.

    Args:
        device (obj): Device to configure.
        interface (str): Tunnel interface to configure.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure([f"interface {interface}", "ip nhrp server-only"])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not enable NHRP server-only on {interface}: {e}"
        )


def configure_ip_nhrp_shortcut(device, interface):
    """Enable IPv4 NHRP shortcut on an interface.

    Args:
        device (obj): Device to configure.
        interface (str): Tunnel interface to configure.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    try:
        device.configure([f"interface {interface}", "ip nhrp shortcut"])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not enable NHRP shortcut on {interface}: {e}"
        )
