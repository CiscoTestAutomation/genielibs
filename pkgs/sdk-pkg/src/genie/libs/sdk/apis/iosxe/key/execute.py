# Copyright (c) 2026 by Cisco Systems, Inc.
# All rights reserved.

"""Execute crypto key commands."""

from unicon.core.errors import SubCommandFailure


def generate_crypto_mldsa_key(device, parameter_set, key_label,
                              exportable=False, timeout=180):
    """Generate a labeled ML-DSA key pair in EXEC mode.

    Args:
        device ('obj'): Device object.
        parameter_set ('int'): ML-DSA parameter set: 44, 65, or 87.
        key_label ('str'): Nonempty, single-token key-pair label.
        exportable ('bool', optional): Allow private-key export. Default False.
        timeout ('int', optional): Command timeout in seconds. Default 180.

    Returns:
        None

    Raises:
        ValueError: An argument is invalid.
        SubCommandFailure: The device rejects key generation.

    This API does not automatically confirm replacement of an existing key.
    """
    if not isinstance(parameter_set, int) or parameter_set not in (44, 65, 87):
        raise ValueError("parameter_set must be one of the integers 44, 65, or 87")
    if (not isinstance(key_label, str) or not key_label
            or not key_label.isprintable()
            or any(character.isspace() for character in key_label)):
        raise ValueError("key_label must be a nonempty, single CLI token")
    if not isinstance(exportable, bool):
        raise ValueError("exportable must be a boolean")

    command = f"crypto key generate mldsa param {parameter_set}"
    if exportable:
        command += " exportable"
    command += f" label {key_label}"
    try:
        device.execute(command, timeout=timeout)
    except SubCommandFailure as error:
        raise SubCommandFailure(
            f"Failed to generate ML-DSA key {key_label}: {error}"
        ) from error
