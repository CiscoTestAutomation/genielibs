from unittest import TestCase
from genie.libs.sdk.apis.iosxe.aaa.configure import unconfigure_password_encryption_aes
from unittest.mock import Mock


class TestUnconfigurePasswordEncryptionAes(TestCase):

    def test_unconfigure_password_encryption_aes(self):
        self.device = Mock()
        result = unconfigure_password_encryption_aes(self.device)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            ('no password encryption aes',)
        )
