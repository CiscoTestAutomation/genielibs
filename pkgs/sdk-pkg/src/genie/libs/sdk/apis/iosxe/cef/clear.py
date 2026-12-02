"""Common CEF clear APIs."""

from unicon.core.errors import SubCommandFailure


def clear_cef_table(device, address_family='ipv4'):
    """Clear the CEF table for an address family.

    Args:
        device (`obj`): Device object
        address_family (`str`): Address family to clear: ``ipv4`` or ``ipv6``.
            Defaults to ``ipv4``.

    Returns:
        None

    Raises:
        ValueError: If address_family is not ``ipv4`` or ``ipv6``
        SubCommandFailure: If the clear command fails
    """
    address_family = address_family.lower()
    if address_family not in ('ipv4', 'ipv6'):
        raise ValueError("address_family must be 'ipv4' or 'ipv6'")

    command = f'clear cef table {address_family}'
    try:
        device.execute(command)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not clear the {address_family} CEF table. Error:\n{e}'
        )
