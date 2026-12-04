"""Execution APIs for IOS-XE Pagent devices."""

from unicon.core.errors import SubCommandFailure


def execute_tcpse_commands(device, commands):
    """Execute an ordered sequence of TCPSE commands on a Pagent device.

    Args:
        device (obj): Connected Pagent device represented in an IOS-XE testbed.
        commands (list[str]): Ordered, single-line commands beginning with
            ``tcpse``. Each command is sent separately to preserve TCPSE CLI
            state and command ordering.

    Returns:
        list[str]: Output returned for each command, in the same order.

    Raises:
        ValueError: If the command list is empty or contains a non-TCPSE or
            multi-line command.
        SubCommandFailure: If any command fails. Execution stops at the first
            failed command.
    """
    if not isinstance(commands, (list, tuple)) or not commands:
        raise ValueError("commands must be a non-empty list or tuple")

    for command in commands:
        if not isinstance(command, str) or not command.startswith("tcpse "):
            raise ValueError(f"Only tcpse commands are supported: {command!r}")
        if "\n" in command or "\r" in command:
            raise ValueError("Each tcpse command must be a single line")

    output = []
    for command in commands:
        try:
            output.append(device.execute(command))
        except SubCommandFailure as error:
            raise SubCommandFailure(
                f"Failed to execute TCPSE command {command!r} on "
                f"{device.name}. Error: {error}"
            ) from error

    return output
