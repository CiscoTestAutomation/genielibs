from unittest import TestCase
from genie.libs.sdk.apis.iosxe.aaa.configure import configure_password_encryption_aes
from unittest.mock import Mock


class TestConfigurePasswordEncryptionAes(TestCase):

    def test_configure_password_encryption_aes(self):
        self.device = Mock()
        result = configure_password_encryption_aes(self.device)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            ('password encryption aes',)
        )
