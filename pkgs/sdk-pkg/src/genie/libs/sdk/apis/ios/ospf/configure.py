"""Common IOS OSPF configure APIs."""

from unicon.core.errors import SubCommandFailure


def configure_ospf_networks(device, ospf_process_id, ip_address, netmask, area):
    """Configure one or more IPv4 network statements under an OSPF process.

    Args:
        device (obj): Device to configure.
        ospf_process_id (str or int): OSPF process identifier.
        ip_address (str or list): IPv4 network address or list of addresses.
        netmask (str): Wildcard mask associated with each address.
        area (str or int): OSPF area identifier.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    if isinstance(ip_address, str):
        ip_address = [ip_address]
    commands = ["router ospf {}".format(ospf_process_id)]
    commands.extend(
        " network {} {} area {}".format(address, netmask, area)
        for address in ip_address
    )
    try:
        device.configure(commands)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure OSPF process {} networks. Error:\n{}".format(
                ospf_process_id, e))


def unconfigure_ospf_on_device(device, ospf_process_id):
    """Remove an OSPF process from the device.

    Args:
        device (obj): Device to configure.
        ospf_process_id (str or int): OSPF process identifier to remove.

    Returns:
        None.

    Raises:
        SubCommandFailure: If the configuration fails.
    """
    command = "no router ospf {}".format(ospf_process_id)
    try:
        device.configure(command)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not unconfigure OSPF process {}. Error:\n{}".format(
                ospf_process_id, e))
