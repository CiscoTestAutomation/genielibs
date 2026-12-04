# Copyright (c) 2026 by Cisco Systems, Inc.
# All rights reserved.

import unittest
from unittest.mock import Mock

from unicon.core.errors import SubCommandFailure
from unicon.core.errors import TimeoutError as UniconTimeoutError

from genie.libs.sdk.apis.iosxe.key.execute import generate_crypto_mldsa_key


class TestGenerateCryptoMldsaKey(unittest.TestCase):

    def setUp(self):
        self.device = Mock(spec=["execute", "configure"])

    def test_parameter_sets(self):
        for parameter_set in (44, 65, 87):
            with self.subTest(parameter_set=parameter_set):
                self.device.reset_mock()
                result = generate_crypto_mldsa_key(
                    self.device, parameter_set, "mldsa-key"
                )
                self.assertIsNone(result)
                self.device.execute.assert_called_once_with(
                    f"crypto key generate mldsa param {parameter_set} label mldsa-key",
                    timeout=180,
                )
                self.device.configure.assert_not_called()

    def test_exportable_keys_and_custom_timeout(self):
        for parameter_set in (44, 65, 87):
            with self.subTest(parameter_set=parameter_set):
                self.device.reset_mock()
                generate_crypto_mldsa_key(
                    self.device, parameter_set, "export-key",
                    exportable=True, timeout=240,
                )
                self.device.execute.assert_called_once_with(
                    f"crypto key generate mldsa param {parameter_set} "
                    "exportable label export-key",
                    timeout=240,
                )

    def test_invalid_parameter_sets_do_not_touch_device(self):
        for parameter_set in (0, 45, 512, "44", None, 44.0, True):
            with self.subTest(parameter_set=parameter_set):
                with self.assertRaisesRegex(ValueError, "parameter_set"):
                    generate_crypto_mldsa_key(
                        self.device, parameter_set, "mldsa-key"
                    )
                self.device.execute.assert_not_called()
                self.device.configure.assert_not_called()

    def test_invalid_labels_do_not_touch_device(self):
        for label in (None, "", " ", "two words", "key\nend", "key\x1b"):
            with self.subTest(label=label):
                with self.assertRaisesRegex(ValueError, "key_label"):
                    generate_crypto_mldsa_key(self.device, 44, label)
                self.device.execute.assert_not_called()

    def test_exportable_requires_boolean(self):
        for exportable in (1, "yes", None):
            with self.subTest(exportable=exportable):
                with self.assertRaisesRegex(ValueError, "exportable"):
                    generate_crypto_mldsa_key(
                        self.device, 44, "mldsa-key", exportable=exportable
                    )
                self.device.execute.assert_not_called()

    def test_device_failure_is_preserved(self):
        failure = SubCommandFailure("device rejected key generation")
        self.device.execute.side_effect = failure
        with self.assertRaises(SubCommandFailure) as caught:
            generate_crypto_mldsa_key(self.device, 65, "mldsa-key")
        self.assertIs(caught.exception.__cause__, failure)
        self.assertIn(str(failure), str(caught.exception))

    def test_timeout_is_propagated(self):
        failure = UniconTimeoutError("key generation timed out")
        self.device.execute.side_effect = failure
        with self.assertRaises(UniconTimeoutError) as caught:
            generate_crypto_mldsa_key(self.device, 87, "mldsa-key")
        self.assertIs(caught.exception, failure)


if __name__ == "__main__":
    unittest.main()
