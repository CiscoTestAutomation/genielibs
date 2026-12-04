# Copyright (c) 2026 by Cisco Systems, Inc.
# All rights reserved.

import unittest
from unittest.mock import Mock

from unicon.core.errors import SubCommandFailure
from unicon.core.errors import TimeoutError as UniconTimeoutError

from genie.libs.sdk.apis.iosxe.pki.configure import unconfigure_pki_enforce_common_criteria


class TestUnconfigurePkiEnforceCommonCriteria(unittest.TestCase):

    def setUp(self):
        self.device = Mock(spec=["configure", "execute"])

    def test_default_timeout(self):
        result = unconfigure_pki_enforce_common_criteria(self.device)
        self.assertIsNone(result)
        self.device.configure.assert_called_once_with(
            "no crypto pki enforce common-criteria-NDcPPv4.0", timeout=30
        )
        self.device.execute.assert_not_called()

    def test_custom_timeout(self):
        unconfigure_pki_enforce_common_criteria(self.device, timeout=90)
        self.device.configure.assert_called_once_with(
            "no crypto pki enforce common-criteria-NDcPPv4.0", timeout=90
        )

    def test_device_failure_is_preserved(self):
        failure = SubCommandFailure("injected configuration failure")
        self.device.configure.side_effect = failure
        with self.assertRaises(SubCommandFailure) as caught:
            unconfigure_pki_enforce_common_criteria(self.device)
        self.assertIs(caught.exception.__cause__, failure)
        self.assertIn(str(failure), str(caught.exception))
        self.assertIn("Failed to disable", str(caught.exception))
        self.device.configure.assert_called_once()
        self.device.execute.assert_not_called()

    def test_timeout_is_propagated(self):
        failure = UniconTimeoutError("injected configuration timeout")
        self.device.configure.side_effect = failure
        with self.assertRaises(UniconTimeoutError) as caught:
            unconfigure_pki_enforce_common_criteria(self.device, timeout=5)
        self.assertIs(caught.exception, failure)
        self.device.configure.assert_called_once_with(
            "no crypto pki enforce common-criteria-NDcPPv4.0", timeout=5
        )


if __name__ == "__main__":
    unittest.main()
