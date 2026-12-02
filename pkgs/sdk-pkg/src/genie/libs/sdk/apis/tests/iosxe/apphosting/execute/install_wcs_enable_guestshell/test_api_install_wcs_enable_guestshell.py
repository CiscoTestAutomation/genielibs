from unittest import TestCase
from unittest.mock import Mock, call, patch

from genie.libs.sdk.apis.iosxe.apphosting.execute import (
    install_wcs_enable_guestshell,
)


class TestInstallWcsEnableGuestshell(TestCase):

    def test_install_wcs_enable_guestshell(self):
        device = Mock()
        device.execute.side_effect = [
            "Invalid 'install' request. wcs_docker is in RUNNING",
            'Interface will be selected if configured in app-hosting\n'
            'Please wait for completion\n\n'
            'Guestshell enabled successfully',
        ]

        with patch(
            'genie.libs.sdk.apis.iosxe.apphosting.execute.time.sleep'
        ) as sleep:
            result = install_wcs_enable_guestshell(
                device,
                'wcs_docker',
                'flash',
                'iperf3_signed.tar',
                300,
            )

        self.assertFalse(result)
        self.assertEqual(
            device.execute.call_args_list,
            [
                call(
                    'app-hosting install appid wcs_docker package '
                    'flash:iperf3_signed.tar',
                    timeout=60,
                ),
                call('guestshell enable', timeout=300),
            ],
        )
        sleep.assert_called_once_with(300)
