from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    configure_object_list_schema_transfer_for_bulkstat,
)


class TestConfigureObjectListSchemaTransferForBulkstat(TestCase):

    def test_configure_object_list_schema_transfer_for_bulkstat(self):
        device = Mock()
        result = configure_object_list_schema_transfer_for_bulkstat(
            device,
            type_='transfer',
            schema_name='mySchema',
            transfer_name='myTransfer',
            format_='schemaASCII',
            transfer_interval='3',
            buffer_size='247483647',
            primary_url=(
                'tftp://<202.153.144.2/auto/tftpboot/logsTransfer'
            ),
            enable='enable',
            logging_on='logging on',
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            [
                'snmp mib bulkstat transfer myTransfer',
                'schema mySchema',
                'format schemaASCII',
                'transfer-interval 3',
                'buffer-size 247483647',
                'url primary '
                'tftp://<202.153.144.2/auto/tftpboot/logsTransfer',
                'enable',
                'logging on',
            ]
        )
