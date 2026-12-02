# Copyright (c) 2026 by Cisco Systems, Inc.
# All rights reserved.

import unittest
from unittest.mock import Mock

from unicon.core.errors import SubCommandFailure

from genie.libs.sdk.apis.iosxe.pki.configure import configure_pki_mldsa_keypair


class TestConfigurePkiMldsaKeypair(unittest.TestCase):

    def setUp(self):
        self.device = Mock(spec=["execute", "configure"])

    def test_parameter_sets(self):
        for parameter_set in (44, 65, 87):
            with self.subTest(parameter_set=parameter_set):
                self.device.reset_mock()
                result = configure_pki_mldsa_keypair(
                    self.device, "mldsa-tp", "mldsa-key", parameter_set
                )
                self.assertIsNone(result)
                self.device.configure.assert_called_once_with(
                    [
                        "crypto pki trustpoint mldsa-tp",
                        f"mldsakeypair mldsa-key {parameter_set}",
                        "exit",
                    ],
                    timeout=30,
                )
                self.device.execute.assert_not_called()

    def test_custom_timeout(self):
        configure_pki_mldsa_keypair(
            self.device, "mldsa-tp", "mldsa-key", 65, timeout=90
        )
        self.assertEqual(self.device.configure.call_args.kwargs["timeout"], 90)

    def test_invalid_parameter_sets_do_not_touch_device(self):
        for parameter_set in (0, 45, 512, "44", None, 44.0, True):
            with self.subTest(parameter_set=parameter_set):
                with self.assertRaisesRegex(ValueError, "parameter_set"):
                    configure_pki_mldsa_keypair(
                        self.device, "mldsa-tp", "mldsa-key", parameter_set
                    )
                self.device.configure.assert_not_called()
                self.device.execute.assert_not_called()

    def test_invalid_trustpoints_do_not_touch_device(self):
        for trustpoint in (None, "", " ", "two words", "tp\nend", "tp\x1b"):
            with self.subTest(trustpoint=trustpoint):
                with self.assertRaisesRegex(ValueError, "trustpoint"):
                    configure_pki_mldsa_keypair(
                        self.device, trustpoint, "mldsa-key", 44
                    )
                self.device.configure.assert_not_called()

    def test_invalid_labels_do_not_touch_device(self):
        for label in (None, "", " ", "two words", "key\nend", "key\x1b"):
            with self.subTest(label=label):
                with self.assertRaisesRegex(ValueError, "key_label"):
                    configure_pki_mldsa_keypair(
                        self.device, "mldsa-tp", label, 44
                    )
                self.device.configure.assert_not_called()

    def test_device_failure_is_preserved(self):
        failure = SubCommandFailure("device rejected keypair binding")
        self.device.configure.side_effect = failure
        with self.assertRaises(SubCommandFailure) as caught:
            configure_pki_mldsa_keypair(
                self.device, "mldsa-tp", "mldsa-key", 87
            )
        self.assertIs(caught.exception.__cause__, failure)
        self.assertIn(str(failure), str(caught.exception))


if __name__ == "__main__":
    unittest.main()
