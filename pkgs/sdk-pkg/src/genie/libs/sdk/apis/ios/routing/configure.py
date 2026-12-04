"""Common routing configuration APIs for IOS."""

from unicon.core.errors import SubCommandFailure


def disable_ip_routing(device):
    """Disable IPv4 routing on an IOS device.

    Args:
        device (`obj`): Device object.

    Raises:
        SubCommandFailure: Failed to disable IP routing.
    """
    try:
        device.configure(["no ip routing"])
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to disable IP routing: {e}")
