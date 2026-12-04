"""Common get info functions for interface"""

# Python
import os
import logging
import re
import time
from ipaddress import IPv4Network, IPv4Address

# unicon
from unicon.core.errors import SubCommandFailure

# pyATS
from pyats.easypy import runtime
from pyats.utils.objects import find, R
from pyats.datastructures.logic import Not

# Genie
from genie.utils.config import Config
from genie.libs.parser.utils.common import Common
from genie.libs.sdk.libs.utils.normalize import GroupKeys
from genie.metaparser.util.exceptions import SchemaEmptyParserError

# libs
from genie.libs.sdk.apis.utils import (
    int_to_mask,
    get_config_dict,
    question_mark_retrieve,
    get_delta_time_from_outputs,
)

from genie.libs.sdk.apis.iosxe.running_config.get import (
    get_running_config_section_dict,
)

log = logging.getLogger(__name__)


def get_inserted_interface_by_media_type(device, media_type):
    """ Get newly inserted interface by media type

        Args:
            device (`obj`): Device object
            media_type (`str`): media type

        Returns:
            interface (`str`): interface name
    """
    p = re.compile(r'TRANSCEIVER-6-INSERTED:.*transceiver +module '
                   r'+inserted +in +(?P<intf>\S+)')
    out = device.api.get_logging_logs()
    interfaces = []

    for line in out:
        m = p.search(line)
        if m:
            interfaces.append(m.groupdict()['intf'])

    if not interfaces:
        log.error("Failed to detect any newly inserted interface")
        return None

    for intf in interfaces:
        cmd = "show interfaces {intf}".format(intf=intf)
        try:
            intf_dict = device.parse(cmd)
        except Exception as e:
            log.error("Failed to parse '{cmd}': {e}".format(cmd=cmd, e=e))
            continue

        media = intf_dict.get(intf, {}).get('media_type', '')
        if media == media_type:
            log.info("Found newly inserted interface {intf} with media type "
                     "{type}".format(intf=intf, type=media_type))
            return intf
    else:
        log.error("Failed to find an interface with media type {type} in "
                  "these interfaces {intf}".format(type=media_type,
                  intf=list(interfaces)))
        return None

def get_yaml_device_interface(device):
    """Gets the interface and interfaces's alias connected to devices, as per yaml file.
        Args:
            device (`obj`): Device object

        Returns:
            alias (`str`): interface name
    """
    interface_dict={}
    for intf in device.interfaces:
        interface_dict[device.interfaces[intf].alias]=intf
    return interface_dict

def get_neighbor_interface_and_device(device, interface_alias):
    """ Get neighbor interface and device from topology

        Args:
            device (`obj`): Device object
            interface_alias (`str`): interface alias

        Returns:
            Tuple: (str: neighbor interface, obj: neighbor device)

        Raises:
            None
    """
    interface = device.interfaces[interface_alias].name
    link = device.interfaces[interface_alias].link
    interface_list = link.find_interfaces(device__name=Not(device.name))

    if interface_list:
        neighbor_interface = interface_list[0]
        log.info(
            "Found interface {intf} on {device.name} has neighbor "
            "interface {neighbor_intf.name} on {neighbor_intf.device.name}".format(
                intf=interface, device=device, neighbor_intf=neighbor_interface
            )
        )
        return neighbor_interface.name, neighbor_interface.device
    else:
        return None, None


def get_neighbor_interface_and_device_by_link(device, link_name):
    """ Get neighbor interface and device by link

        Args:
            device (`obj`): Device object
            link_name (`str`): link name

        Returns:
            Tuple: (str: neighbor interface, obj: neighbor device)

        Raises:
            None
    """
    target_link = None
    for link in device.links:
        if link.name == link_name:
            target_link = link

    if not target_link:
        log.error("Failed to get link {name}".format(name=link_name))
        return None, None

    interface_list = target_link.find_interfaces()

    if interface_list:
        for interface in interface_list:
            if interface.device == device:
                dev_interface = interface.name
            else:
                peer_interface = interface.name
                peer_device = interface.device

        log.info("Found link {link} is connected to interface {intf} on {dev} "
                 "and interface {peer_intf} on {peer}".format(
                    link=link_name, intf=dev_interface, dev=device.name,
                    peer_intf=peer_interface, peer=peer_device.name))
        return peer_interface, peer_device
    else:
        return None, None


def get_interface_mtu_size(device, interface):
    """ Get interface MTU

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name

        Returns:
            None
            mtu (`int`): mtu bytes

        Raises:
            None
    """
    try:
        out = device.parse(
            "show interfaces {interface}".format(interface=interface)
        )
    except SchemaEmptyParserError:
        return

    return out[interface]["mtu"]


def get_interface_mtu_config_range(device, interface):
    """ Get MTU config range

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name

        Returns:
            None
            range_dict (`dict`): MTU range dict
                ex: {'min':30, 'max':360, range: '30-360'}

        Raises:
            None
    """
    range_dict = {}

    cmd = "conf t\ninterface {interface}\nmtu ".format(interface=interface)
    out = question_mark_retrieve(device, cmd, state="config")

    p = re.compile(r"<(?P<min>\d+)-(?P<max>\d+)>")
    m = p.search(out)
    if m:
        range_dict.update({"range": m.group()})
        range_dict.update({"min": int(m.groupdict()["min"])})
        range_dict.update({"max": int(m.groupdict()["max"])})
        return range_dict
    else:
        return


def get_interface_mac_address(device, interface):
    """ Get interface mac address from device

        Args:
            device (`obj`): Device object
            interface(`str`): Interface name

        Returns:
            None
            interface mac address

        Raises:
            None
    """
    log.info("Getting mac address for {} on {}".format(interface, device.name))

    try:
        out = device.parse("show interfaces {}".format(interface))
    except SchemaEmptyParserError:
        return

    return out[interface]["mac_address"]


def get_interface_without_service_policy(
    device, interface_type, virtual_interface=False
):
    """ Find a interface without service-policy

        Args:
            device (`obj`): Device object
            interface_type (`str`): Interface type
            virtual_interface ('bool'): flag for matching virtual interfaces

        Returns:
            None
            interface (`str`): Interface name

        Raises:
            None
    """
    if not virtual_interface:
        p = re.compile(r"interface +(?P<intf>(?!\S+\.\S*)\S+)")
    else:
        p = re.compile(r"interface +(?P<intf>\S+)")

    config_dict = get_running_config_section_dict(
        device, "interface"
    )
    for intf, config in config_dict.items():
        if intf.startswith("interface " + interface_type):
            cfg = "\n".join(config)
            if "service-policy" not in cfg:
                try:
                    return p.search(intf).groupdict()["intf"]
                except AttributeError:
                    continue
    else:
        return


def get_interface_qlimit_bytes(device, interface):
    """ Get interface qlimit in bytes

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name

        Returns:
            None
            qlimit_bytes (`int`): Interface qlimit_bytes

        Raises:
            None
    """
    try:
        out = device.parse(
            "show platform hardware qfp active infrastructure bqs "
            "queue output default interface {interface}".format(
                interface=interface
            )
        )
    except SchemaEmptyParserError:
        return

    reqs = R(
        [
            interface,
            "index",
            "(?P<index>.*)",
            "software_control_info",
            "qlimit_bytes",
            "(?P<qlimit>.*)",
        ]
    )
    found = find([out], reqs, filter_=False, all_keys=True)
    if found:
        keys = GroupKeys.group_keys(
            reqs=reqs.args, ret_num={}, source=found, all_keys=True
        )
        return keys[0]["qlimit"]
    else:
        return


def get_interface_ip_address(device, interface, address_family=None):
    """ Get interface ip_address from device

        Args:
            interface('str'): Interface to get address
            device ('obj'): Device object
            address_family ('str'): Used only for junos api

        Returns:
            None
            interface ip_address ('str')

        Raises:
            None
    """
    log.info(
        "Getting interface address for {interface} on {device}".format(
            interface=interface, device=device.name
        )
    )

    cmd = "show ip interface brief {i}".format(i=interface)
    try:
        out = device.parse(cmd)
    except SubCommandFailure:
        log.error("Invalid command")
    except Exception as e:
        log.error("Failed to parse '{cmd}': {e}".format(cmd=cmd, e=e))
        return

    address = out["interface"].get(interface, {}).get("ip_address", None)
    if interface not in out["interface"]:
        return
    elif (
        "ip_address" not in out["interface"][interface]
        or address == "unassigned"
    ):
        return

    return out["interface"][interface]["ip_address"]


def get_interface_loopback_ip_address(device, num=1):
    """ Gets all loopback interface ip_address' up to number specified

        Args:
            device ('obj'): device to use
            num ('int'): max number of loopback interfaces to get ip_address from

        Returns:
            list: [(interface with Loopback address, ip_address), ...]

        Raises:
            None
    """
    try:
        out = device.parse("show ip interface brief | include Loopback")
    except SchemaEmptyParserError:
        return []

    count = 0
    ip_addresses = []
    for intf in sorted(out["interface"].keys()):
        if "Loopback" in intf:
            count += 1
            ip_addresses.append((intf, out["interface"][intf]["ip_address"]))
            if count == num:
                break

    return ip_addresses


def get_unused_loopback_interface(device):
    """ Gets the first un-used loopback interface

        Args:
            device ('obj'): device to use

        returns:
            string: first unused loopback

        Raises:
            None
    """
    try:
        out = device.parse("show ip interface brief | include Loopback")
    except SchemaEmptyParserError:
        return "Loopback0"

    if out:
        # Get last used loopback address
        loopback = sorted(out["interface"].keys())[-1]

        # get loopback number and increment by 1
        return "Loopback{}".format(int(loopback[len("Loopback") :]) + 1)


def get_interface_with_mask(device, netmask="30", address_family="ipv4"):
    """ Gets interface:ip_address with specific mask

        Args:
            device('obj'): device to use
            netmask('str'): netmask the interface must have
            address_family('str'): address_family to search under

        Returns:
            (None, None)
            (interface('str'), ip_address('str'))

        Raises:
            None
    """
    try:
        out = device.parse("show interfaces")
    except SchemaEmptyParserError:
        return None, None

    for intf in out:
        if address_family in out[intf]:
            for ip in out[intf][address_family]:
                if out[intf][address_family][ip]["prefix_length"] == str(
                    netmask
                ):
                    ip_address = out[intf][address_family][ip]["ip"]
                    interface = intf
                    return interface, ip_address

    return None, None


def get_interface_with_up_state(
    device, interface_type, virtual_interface=None
):
    """ Get a interface which is up

        Args:
            device ('obj'): Device object
            interface_type ('str'): Interface type
            virtual_interface ('bool'): Flag for logical interface
                               if is None, return physical or logical
                               if is True, return only logical
                               if is False, return only physical
        Returns:
            None
            interface name ('str')

        Raises:
            None
    """
    cmd = "show ip interface | include ^{type}".format(type=interface_type)
    try:
        out = device.parse(cmd)
    except SchemaEmptyParserError:
        return

    for interface, interface_data in out.items():
        if interface_data["oper_status"] == "up":
            if virtual_interface is None:
                return interface
            elif virtual_interface == ("." in interface):
                return interface


def get_interface_carrier_delay(device, interface, delay_type):
    """ Get interface carrier delay

        Args:
            device ('obj'): Device object
            interface ('str'): Interface name
            delay_type ('str'): Carrier delay type: 'up', 'down'

        Returns:
            None
            delay in seconds ('str')

        Raises:
            None
    """
    try:
        out = device.parse("show interfaces {intf}".format(intf=interface))
    except SchemaEmptyParserError:
        return

    intf_dict = out[interface]
    key = "carrier_delay_" + delay_type
    if key in intf_dict:
        return intf_dict[key]


def get_interface_ip_and_mask(device, interface, prefix=False):
    """ Get interface ip address and mask

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name
            prefix (`bool`): return ip with prefix if True
                             otherwise return ip and mask

        Returns:
            Tuple: (None, None)
            Tuple: (str: interface ip address, str: interface mask)

        Raises:
            None
    """
    ip = mask = None
    try:
        out = device.parse("show interfaces {}".format(interface))
    except SchemaEmptyParserError:
        return None, None

    for interface, interface_data in out.items():
        if "ipv4" in interface_data.keys():
            for ipv4, ip_data in interface_data["ipv4"].items():
                if prefix:
                    ip = ipv4
                else:
                    ip = ip_data["ip"]
                mask = int_to_mask(ip_data["prefix_length"])
                break

    return ip, mask


def get_interface_interfaces(device, link_name=None, opposite=False, num=0):
    """ Get interface and device

        Args:
            device ('obj'): Device object
            link_name ('str'): link name
            opposite ('bool'): find opposite device interface
            num ('int'): num of interface to return

        Returns:
            topology dictionary

        Raises:
            None
    """
    if link_name:
        link = device.interfaces[link_name].link
        intf_list = link.find_interfaces(
            device__name=Not(device.name) if opposite else device.name
        )
    else:
        intf_list = device.find_interfaces()

    if intf_list:
        intf_list.sort()

        if num > 0 and num <= len(intf_list):
            return intf_list[num - 1]

        return intf_list
    else:
        return {}


def get_interface_interfaces_under_vrf(device, vrf):
    """ Get interfaces configured under specific Vrf

        Args:
            device (`obj`): Device object
            vrf (`str`): Vrf name

        Returns:
            interfaces (`list`): List of interfaces

        Raises:
            None
    """

    try:
        out = device.parse("show vrf {}".format(vrf))
    except SchemaEmptyParserError:
        return []

    if (
        out
        and "vrf" in out
        and vrf in out["vrf"]
        and "interfaces" in out["vrf"][vrf]
    ):
        interfaces = out["vrf"][vrf]["interfaces"]
        return interfaces

    return []


def get_interface_running_config(device, interface):
    """ Get interface configuration from show running-config interface {interface}

        Args:
            device ('obj'): Device object
            interface ('str'): interface name

        Return:
            Dictionary with running interface configuration

        Raises:
            None
    """

    interface = Common.convert_intf_name(interface)

    try:
        output = device.execute(
            "show running-config interface {interface}".format(
                interface=interface
            )
        )
    except SubCommandFailure:
        return {}

    return get_config_dict(output)


def get_interface_packet_counter(
    device, interface, counter_field, output=None
):
    """ Returns packet counters for given interface

        Args:
            device ('obj') : Device object
            interface ('str'): Interface name
            output ('dict'): Parsed output from 'show interfaces' command

        Returns
            counter: number of output packet

            if any error or no counter_field was found return None
            - to separate 0 packet and None value

        Raises:
            None
    """
    if not output:
        try:
            output = device.parse(
                "show interfaces {intf}".format(intf=interface)
            )
        except SchemaEmptyParserError:
            return

    counter = output[interface].get("counters", {}).get(counter_field, None)
    return counter


def get_interface_packet_counters(device, interface):
    """Get input and output packet counters for an interface.

    The IOS XE ``show interfaces <interface>`` parser normally provides
    ``counters.in_pkts`` and ``counters.out_pkts``. Some Pagent images return
    valid interface output that the installed parser cannot parse or whose
    parsed counter keys differ. For those images, this API falls back to the
    CLI lines ``<count> packets input`` and ``<count> packets output``.

    Args:
        device (obj): Device from which to retrieve interface counters.
        interface (str): Interface name to query.

    Returns:
        dict: Packet counts with integer ``input`` and ``output`` keys.

    Raises:
        RuntimeError: If the CLI output does not include both packet counters.
    """
    command = "show interfaces {interface}".format(interface=interface)

    def find_counter(value, accepted_keys):
        if isinstance(value, dict):
            for key, item in value.items():
                normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
                if (normalized in accepted_keys and isinstance(item, int)
                        and not isinstance(item, bool)):
                    return item
                result = find_counter(item, accepted_keys)
                if result is not None:
                    return result
        elif isinstance(value, list):
            for item in value:
                result = find_counter(item, accepted_keys)
                if result is not None:
                    return result
        return None

    try:
        parsed = device.parse(command)
    except Exception as exc:
        log.debug(
            "Genie could not parse interface counters on %s: %s",
            device.name, exc
        )
        parsed = None

    input_count = find_counter(parsed, {
        "inpkts", "inputpkts", "packetsinput", "inputpackets"
    })
    output_count = find_counter(parsed, {
        "outpkts", "outputpkts", "packetsoutput", "outputpackets"
    })
    if input_count is not None and output_count is not None:
        return {"input": input_count, "output": output_count}

    # Pagent images may expose these counters in CLI output without a parser
    # schema. Keep this compatibility fallback inside the reusable SDK API.
    output = str(device.execute(command))
    input_match = re.search(r"(?im)([\d,]+)\s+packets\s+input\b", output)
    output_match = re.search(r"(?im)([\d,]+)\s+packets\s+output\b", output)
    if not input_match or not output_match:
        raise RuntimeError(
            "Could not read input/output packet counters for {} on {}".format(
                interface, device.name
            )
        )
    return {
        "input": int(input_match.group(1).replace(",", "")),
        "output": int(output_match.group(1).replace(",", "")),
    }


def get_neighboring_device_interface(device, testbed, interface):
    """ Get neighbor device interface

        Args:
            device ('obj'): Device object
            testbed ('obj'): Testbed object
            interface ('str'): interface name

        Returns:
            Dictionary: topology

        Raises:
            None
    """
    log.info(
        "Finding the neighbor device of the uplink interface : {interface}".format(
            interface=interface
        )
    )

    topology_devices = {}
    link = testbed.find_links().pop()
    for it in link.find_interfaces():
        if it.device == device:
            uplink_var = "uplink1"
        else:
            uplink_var = "uplink2"
        topology_devices.setdefault(uplink_var, {}).setdefault("name", it.name)
        topology_devices[uplink_var]["device"] = it.device

    if topology_devices["uplink2"]["name"]:
        log.info(
            "Successfully found neighbor device : {neighbor_device} "
            "for interface : {interface}".format(
                neighbor_device=topology_devices["uplink2"]["name"],
                interface=topology_devices["uplink2"]["device"],
            )
        )
    else:
        return {}
    return topology_devices


def get_interface_connected_adjacent_router_interfaces(
    device, link_name, num=1
):
    """ Get list of connected interfaces from adjacents routers

        Args:
            device ('obj'): Device object
            link_name ('str'): Interface alias in topology
            num ('int'): Number of interfaces to return

        Returns:
            List: EthernetInterface objects

        Raises:
            None
    """

    try:
        interface = device.interfaces[link_name]
    except KeyError:
        return

    remote_interfaces = list(interface.remote_interfaces)

    if not remote_interfaces:
        return

    return remote_interfaces[0:num]


def get_bundled_interface(device, port_channel, exclude_interface=None):
    """ Pick up Port channel bundled interface

        Args:
            device (`obj`): Device object
            port_channel (`str`): Port Channel Interface
            exclude_interface ('str'): interface to skip

        Returns:
            String: Interface

        Raises:
            None
    """
    out = device.parse("show etherchannel summary")

    if (
        out
        and "interfaces" in out
        and port_channel.capitalize() in out["interfaces"]
        and "members" in out["interfaces"][port_channel.capitalize()]
    ):
        for intf in out["interfaces"][port_channel.capitalize()]["members"]:
            if out["interfaces"][port_channel.capitalize()]["members"][intf][
                "bundled"
            ]:
                if exclude_interface and intf == exclude_interface:
                    continue
                return intf


def get_interface_address_mask_running_config(device, interface, address_family=None):
    """ Get interface address and mask from show running-config interface {interface}
        Args:
            device ('obj'): Device object
            interface ('str'): Interface name
            address_family ('str'): Not used in IOSXE. Address family

        Returns:
            (Interface IP address, Interface Mask)

        Raise:
            None
    """

    # ip address 192.168.10.254 255.255.255.0
    r1 = re.compile(r"ip\s+address\s+(?P<address>\S+)\s+(?P<mask>\S+)")

    interface = Common.convert_intf_name(interface)

    try:
        output = device.execute(
            "show running-config interface {interface}".format(
                interface=interface
            )
        )
    except SubCommandFailure:
        return None, None

    if not output:
        return None, None

    for line in output.splitlines():
        line = line.strip()

        result = r1.match(line)
        if result:
            group = result.groupdict()
            ip_address = group["address"]
            mask = group["mask"]
            return ip_address, mask


def get_interface_packet_output_rate(device, interface, seconds=60, field='out_pkts'):
    """ Get rate from out_pkts by taking average across the defined seconds

        Args:
            device ('obj'): Device object
            interface ('str'): Interface name
            seconds ('int'): Seconds to wait between show commands
            field ('str'): Used for get_interface_packet_input_rate

        Returns:
            Traffic rate

            if any error return None
            - to separate rate 0.0 and None value

        Raises:
            None
    """

    if seconds <= 0:
        return

    try:

        before_time = int(time.time())
        output_before = device.execute(
            "show interfaces {intf}".format(intf=interface)
        )

        log.info("Waiting {secs} seconds".format(secs=seconds))
        time.sleep(seconds)

        after_time = int(time.time())
        output_after = device.execute(
            "show interfaces {intf}".format(intf=interface)
        )

        parsed_output_before = device.parse(
            "show interfaces {intf}".format(intf=interface),
            output=output_before,
        )
        parsed_output_after = device.parse(
            "show interfaces {intf}".format(intf=interface),
            output=output_after,
        )

        delta_time = after_time - before_time

        counter_before = get_interface_packet_counter(
            device=device,
            interface=interface,
            counter_field=field,
            output=parsed_output_before,
        )
        if counter_before is None:
            return

        counter_after = get_interface_packet_counter(
            device=device,
            interface=interface,
            counter_field=field,
            output=parsed_output_after,
        )
        if counter_after is None:
            return

        rate = round((counter_after - counter_before) / delta_time, 2)

    except SchemaEmptyParserError as e:
        return
    except ValueError as e:
        return

    if 'out_pkts' in field:
        log.info(
            "Packet output rate for interface {intf} is {count}".format(
                intf=interface, count=rate
            )
        )
    elif 'in_pkts' in field:
        log.info(
            "Packet input rate for interface {intf} is {count}".format(
                intf=interface, count=rate
            )
        )

    return rate


def get_interface_packet_input_rate(device, interface, seconds=60):
    """ Get rate from in_pkts by taking average across the defined seconds

        Args:
            device ('obj'): Device object
            interface ('str'): Interface name
            seconds ('int'): Seconds to wait between show commands

        Returns:
            Traffic rate

            if any error return None
            - to separate rate 0.0 and None value

        Raises:
            None
    """
    return get_interface_packet_output_rate(
        device=device, interface=interface, seconds=seconds, field='in_pkts')


def get_interface_switchport_access_vlan(device, interface):
    """ Returns access_vlan id for interface on device

        Args:
            device ('obj'): device to run on
            interface ('str'): interface to search under

        Returns:
            str access_vlan

        Raise:
            None
    """
    log.info("Getting access_vlan under {}".format(interface))

    try:
        out = device.parse("show interfaces switchport")
    except SchemaEmptyParserError:
        return None

    if out and interface in out and "access_vlan" in out[interface]:
        return out[interface]["access_vlan"]


def get_interface_netmask(ip_address):
    """ Get netmask of ip address' class

        Args:
            ip_address ('str'): ipv4 address

        Returns:
            ip address mask

        Raises:
            None
    """

    class_a = IPv4Address("127.0.0.0")
    class_b = IPv4Address("191.255.0.0")
    class_c = IPv4Address("223.255.255.0")
    ip_addr = IPv4Address(ip_address)
    ip_class = [("/8", class_a), ("/16", class_b), ("/24", class_c)]

    for e in ip_class:
        if ip_addr < e[1]:
            return e[0]


def get_interface_port_channel_members(device, interface):
    """ Get interface members

        Args:
            device ('obj'): Device object
            interface ('str'): interface to search member for

        Returns:
            interface members

        Raises:
            None
    """
    try:
        out = device.parse("show interfaces {}".format(interface))
    except SchemaEmptyParserError:
        return

    try:
        return out[interface]["port_channel"]["port_channel_member_intfs"]
    except KeyError:
        return

def get_interface_information(device, interface_list):
    """ Get interface information from device for a list of interfaces

        Args:
            List['string']: Interfaces to query information on
            device ('obj'): Device object
        Returns:
            List containing Dictionaries for sucesses
    """
    results = {}
    empty_ints = []

    for interface in interface_list:
        try:
            data = device.parse('show interfaces ' + interface)
        except SchemaEmptyParserError:
            empty_ints.append(interface)
            data = None
        results.update({interface: data[interface]})
    if empty_ints:
        log.error('No interface information found for {}'.format(empty_ints))

    return results

def get_interface_ipv4_address(device, interface):
    """Get the ip address for an interface on target device

        Args:
            interface ('string'): interface to get address for
            device: ('obj'): Device Object
        Returns:
            None
            String with interface ip address
    """

    try:
        data = device.parse('show interfaces ' + interface)
    except SchemaEmptyParserError as e:
        log.error('No interface information found for {}: {}'.format(interface, e))
        return None

    interface = Common.convert_intf_name(interface)

    ip_dict = data[interface].get('ipv4')
    ip = None
    if ip_dict:
        ip = list(ip_dict)[0]
    return ip

def get_interface_secondary_ipv4_address(device, interface):
    """ Get the secondary ip address for an interface on target device

        Args:
            interface('string'): interface to get address for
            device ('obj'): Device Object

        Returns:
            None
            String with interface secondary ip address

        Raises:
            SubCommandFailure
            Exception
    """
    log.info(
        "Getting interface secondary address for {interface} on {device}".format(
            interface=interface, device=device.name
        )
    )

    cmd = "show ip interface {i}".format(i=interface)
    try:
        out = device.parse(cmd)
    except SubCommandFailure:
        raise SubCommandFailure(
            "Invalid command '{cmd}'".format(cmd=cmd)
        )
    except Exception as e:
        raise Exception(
            "Failed to parse command '{cmd}'".format(cmd=cmd)
        ) from e

    secondary_addr = None
    addresses = out.get(interface, {}).get('ipv4', {})
    for a in addresses:
        if addresses[a]['secondary'] is True:
            secondary_addr = a
            break

    return secondary_addr

def get_interface_names(device):
    """Gets the names of all interfaces on the device

    Args:
        device (obj): Device object

    Returns:
        list: List of interface names
    """

    try:
        out = device.parse('show ip interface brief').get('interface', {})
    except Exception:
        try:
            out = device.parse('show interfaces')
        except SchemaEmptyParserError as e:
            log.error('No interface information found')
            return None

    return [name for name in out.keys()]

def get_ipv6_interface_ip_address(device, interface, link_local=False, as_list=False):
    """ Get interface ip address from device

        Args:
            interface('str'): Interface to get address
            device ('obj'): Device object
            link_local ('bool'): Link local address Default: False
            as_list ('bool'): If True, return all IP addresses as a list.
                              Default: False
        Returns:
            None
            ip_address ('str'): If has multiple addresses
                                will return the first one.
            ip_address ('list'): If as_list=True specified, all found IP
                                 addresses are returned as a list (including
                                 link local addresses). If no IP addresses are
                                 found, None is returned.

        Raises:
            None
    """
    try:
        if '.' in interface and interface.split('.')[1]=='0':
            interface = interface.split('.')[0]
        out=device.parse('show ipv6 interface {interface}'.format(interface=interface))
    except SchemaEmptyParserError as e:
        log.error('No interface information found for {}: {}'.format(interface, e))
        return None

    # Example output
    # {
    #     'GigabitEthernet2': {
    #         'joined_group_addresses': ['FF02::1', 'FF02::1:FF00:1', 'FF02::1:FF8D:EF3D'],
    #         'oper_status': 'up',
    #         'mtu': 1500,
    #         'enabled': True,
    #         'ipv6': {
    #             'nd': {
    #                 'dad_attempts': 1,
    #                 'using_time': 30000,
    #                 'suppress': False,
    #                 'dad_enabled': True,
    #                 'ns_retransmit_interval': 1000,
    #                 'reachable_time': 30000,
    #             },
    #             '2001:111::1/64': {
    #                 'status': 'valid',
    #                 'ip': '2001:111::1',
    #                 'prefix_length': '64',
    #             },
    #             'icmp': {
    #                 'unreachables': 'sent',
    #                 'redirects': True,
    #                 'error_messages_limited': 100,
    #             },
    #             'enabled': True,
    #             'FE80::250:56FF:FE8D:EF3D': {
    #                 'origin': 'link_layer',
    #                 'ip': 'FE80::250:56FF:FE8D:EF3D', <------------ link local ip address
    #                 'status': 'valid',
    #             },
    #         },
    #     },
    # }

    # get the interface
    intf = list(out.keys())[0]

    if as_list:
        ips = []

    for sub_key, sub_value in out[intf]['ipv6'].items():

        # 'enabled': True,
        if type(sub_value) == dict:
            sub_value_keys = list(sub_value.keys())
            if link_local and 'origin' in sub_value_keys:
                if as_list:
                    ips.append(sub_value['ip'])
                else:
                    return sub_value['ip']

            if 'origin' not in sub_value_keys and 'ip' in sub_value_keys:
                if as_list:
                    ips.append(sub_value['ip'])
                else:
                    return sub_value['ip']

    if as_list:
        return ips
    else:
        return None


def get_interfaces_status(device):
    """Get up/down status of all interfaces

    Args:
        device (obj): device object
    """

    try:
        out=device.parse('show ip interface brief')
    except SchemaEmptyParserError as e:
        log.error('No interface information found')
        return None

    # {'interface': {'GigabitEthernet1': {'interface_is_ok': 'YES',
    #           'ip_address': '172.16.1.210',
    #           'method': 'DHCP',
    #           'protocol': 'up',
    #           'status': 'up'},

    return {key:val.get('status') for key, val in out.get('interface', {}).items()}

def get_interface_description(device,interface):
    """Get description of an interface

    Args:
        device ('obj'): device object
        interface ('str'): Interface name

    Returns:
        Interface description string

    Raises:
        None
    """

    try:
        out = device.parse("show interfaces " + interface + " description")
    except SchemaEmptyParserError:
        log.info("Command has not returned any results")
        return {}
    desc = out["interfaces"][interface]["description"]
    return desc

def get_interface_type(device,interface):
    """Get type of an interface

    Args:
        device ('obj'): device object
        interface ('str'): Interface name

    Returns:
        Interface type string

    Raises:
        None
    """

    mapping = {
    'FastEthernet': 'ianaift:ethernetCsmacd',
    'GigabitEthernet': 'ianaift:EthernetCsmacd',
    'TwoGigabitEthernet': 'ianaift:ethernetCsmacd',
    'FiveGigabitEthernet': 'ianaift:ethernetCsmacd',
    'TenGigabitEthernet': 'ianaift:ethernetCsmacd',
    'TwentyFiveGigE': 'ianaift:ethernetCsmacd',
    'FortyGigabitEthernet': 'ianaift:ethernetCsmacd',
    'HundredGigE': 'ianaift:ethernetCsmacd',
    'LISP': 'ianaift:propVirtual',
    'Loopback': 'ianaift:softwareLoopback',
    'Port-channel': 'ianaift:propVirtual',
    'Tunnel': 'ianaift:tunnel',
    'Vlan': 'ianaift:l3ipvla',
    'VirtualPortGroup': 'ianaift:propVirtual'
    }

    for k, v in mapping.items():
        if k in interface:
            return mapping[k]

    return 'ianaift:other'

def get_interface_oper_yang_status(device, interface):
    """Get the current operational state of the interface

    Args:
        device ('obj'): device object
        interface ('str'): Interface name

    Returns:
        Interface type string

    Raises:
        None
    """

    out = device.parse("show interfaces {}".format(interface))
    out_detail = device.execute("show interfaces {}".format(interface))
    operStatus = out[interface]["oper_status"]
    if operStatus == "down":
        if re.search(r"Hardware is not present", out_detail):
            operStatus = "NOT_PRESENT"
        elif out[interface]["line_protocol"] == "down"  and re.search(
        r"(notconnect)", out_detail):
            operStatus = "LOWER_LAYER_DOWN"
        else:
            operStatus = "DOWN"
    return operStatus.upper()

def get_interface_admin_status(device, interface):
    """Get admin status of an interface

    Args:
        device ('obj'): device object
        interface ('str'): Interface name

    Returns:
        Interface type string

    Raises:
        None
    """

    out = device.parse("show interfaces {}".format(interface))
    out_detail = device.execute("show interfaces {}".format(interface))
    status = out[interface]["oper_status"]
    if status == "down":
        if re.search(r"administratively down", out_detail):
            log.info("### Interface is administratively down ###")
        else:
            log.info("### Interface is up ###")
            status = "up"
    return status.upper()

def get_interface_last_state_timestamp(device, interface):
    """Get interface last state up/down time value in nanosecond using 'show log'

    Args:
        device ('obj'): device object
        interface ('str'): Interface name

    Returns:
        Interface timestamp integer value

    Raises:
        None
    """

    MAX_TIME_VARIATION = 2000000000
    out = device.execute(
    "show log last 10 | inc UPDOWN: Interface {}, changed s"
    "tate to up".format(interface))
    if out:
        log.info("Interface {} is  up".format(interface))
    else:
        out = device.execute(
        "show log last 10 | inc CHANGED: Interface {}, changed state to a"
        "dministratively down".format(interface))

    if out == '':
        log.info("## Log is empty for {}".format(interface))
        return
    my_clock = device.execute("show clock")
    sys_date = my_clock.split()[-1]
    if out[0].isalpha():
        new_str = sys_date + '-' + out[0:]
    else:
        new_str = sys_date + '-' + out[1:]
    date_time = new_str.split('.')[0]
    pattern = '%Y-%b %d %H:%M:%S'
    epoch = int(time.mktime(time.strptime(date_time, pattern)))
    if re.search(r"UTC", my_clock):
        TIME_UTC_DIFF = 19800*1000000000 + 55000000000
    else:
        TIME_UTC_DIFF = 0 #it is local time
    time_count = epoch*1000000000 + MAX_TIME_VARIATION + TIME_UTC_DIFF
    return time_count

def get_interface_ifindex(device, interface):
    """Get  snmp ifindex of an interface

    Args:
        device ('obj'): device object
        interface ('str'): Interface name

    Returns:
        Interface ifindex integer value

    Raises:
        None
    """
    out = device.execute("show snmp mib ifmib ifindex {}".format(interface))
    ifIndex = out.split('Ifindex =')[1]
    return ifIndex

def get_interface_counter(device, interface, counter_name,
    variation=20):
    """Get interface counters and status

    Args:
        device ('obj'): device object
        interface ('str'): Interface name
        counter_name('str'): Counter/status parameter

    Returns:
        Counter parameter value of an interface

    Raises:
        None
    """

    out = device.parse("show interfaces {}".format(interface))

    if re.search(r"total_output_drop", counter_name):
        my_count = out[interface]["queues"]["total_output_drop"]
    elif re.search(r"input_queue_drops", counter_name):
        my_count = out[interface]["queues"]["input_queue_drops"]
    else:
        my_count = get_interface_packet_counter(device, interface, counter_name, None)
        if re.search(r"in_pkts", counter_name) or re.search(
        r"out_pkts", counter_name):
            my_count = my_count + variation

    return int(my_count)

def get_trunk_interfaces_encapsulation(device, interfaces):
    """Get trunk interfaces encapsulation

    Args:
        device ('obj'): device object
        interfaces ('list'): interface names

    Returns:
        dictonary with interface as the key and encapsulation as the value

    Raises:
        None
    """
    try:
        output = {}
        parsed_out = device.parse('show interfaces trunk')

        for interface in interfaces:
            res = parsed_out['interface'].get(interface)
            if res is not None:
                output[interface] = res['encapsulation']

    except SchemaEmptyParserError:
         log.error("No trunk interfaces configured on the device")

    return output

def get_switch_qos_queue_config_on_interface(device, interface, switch_num):
    """ Get platform hardware fed on switch and qos queue config on Interface

        Args:
            device ('obj'): Device object
            interface ('str'): interface name
            switch_num ('str'): switch number
        Return:
            Dictionary with running interface configuration
        Raises:
            None
    """
    log.debug(f"show platform hardware fed switch {switch_num} qos queue config interface {interface}")

    try:
        output = device.execute(f"show platform hardware fed switch {switch_num} qos queue config interface {interface}")
    except SubCommandFailure:
        return {}

    return get_config_dict(output)

def get_interface_media_types(device, interface):
    """ Get interface media types

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name

        Returns:
            None
            media types (`str`): Example: '10/100/1000BaseTX' , '100/1000/2.5GBaseTX' ,'100/1000/10GBaseTX - interface media
                                 type supporting copper connection.
                                 Example: '1000BaseSX', '1000BaseEX'- interface media type is supporting fiber connection.
                                 'unknown' - interface type is unknown.
        Raises:
            None
    """
    try:
        out = device.parse(
            "show interfaces {interface}".format(interface=interface)
        )
    except SchemaEmptyParserError:
        return

    return out[interface].get('media_type')

def get_interface_capabilities_multiple_media_types(device, interface):
    """ Get interface capabilities multiple media types

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name

        Returns:
            None
            multiple media types (`str`): 'rj45 - interface type supporting copper connection.
                                          'sfp, - interface type supporting fiber connection.
                                          'rj45 , 'sfp', 'auto-select' - interface type supporting both fiber and copper connection.
        Raises:
            None
    """
    try:
        out = device.parse(
            "show interfaces {interface} capabilities".format(interface=interface)
        )
    except SchemaEmptyParserError:
        return

    return out['interface'][interface].get('multiple_media_types')


def get_interfaces_transceiver_supported_dom(device, transceivers_list):
    """Get the corresponding DOM type for the list of transceivers

        Args:
            device (`obj`): Device object
            transceivers_list (`list`): List of transceivers to get the DOM type

        Returns:
            dom_value ('dict'): Digital Optical Monitoring value of the supported transceiver
    """
    try:
        out = device.parse("show interfaces transceiver supported-list")
        dom_value = {t: out['transceiver_type'][t]['cisco_pin_min_version_supporting_dom'] for t in transceivers_list}
    except Exception as e:
        log.error(f"Not able to get output for show interfaces transceiver supported-list. Error:\n{e}")
        return False

    return dom_value


def get_interfaces_switchport_state(device, interface):
    """ Get interface switchport state of an interface

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name

        Returns:
            None
            switchport_enable state:  (`bool`): if switchport is enabled return True
                                                   switchport is disabled return False

        Raises:
            None
    """
    cmd = f"show interfaces {interface} switchport"
    try:
        out = device.parse(cmd)
    except SchemaEmptyParserError:
        return

    return out[interface].get('switchport_enable')


def get_interface_traffic_packet_counters(device, interface, counter_fields):
    """ Get interface traffic packet counters

        Args:
            api (`obj`): Device object
            interface (`str`): Interface name
            counter_fields (`list`): List of counter fields to get

        Returns:
            packet_counters (`dict`): Dictionary containing packet counters

        Raises:
            None
    """
    packet_counters = {}
    for counter_field in counter_fields:
        packet_counters[counter_field] = device.api.get_interface_packet_counter(interface=interface, counter_field=counter_field, output=None)
    return packet_counters


def get_interfaces_connect_status(device):
    """ Get interfaces with unknown status

        Args:
            device ('obj'): Device object
            
        Returns:
            interface_status : A dictionary where keys are interface names and values are their statuses.
              Returns an empty dictionary if no interfaces are found.

        Raises:
            exception: If no interface status information is found on the device.
    """
    # Return True for connected, False for notconnected
    interface_status = {}
    try:
        out = device.parse("show interfaces status")
        if "interfaces" in out and isinstance(out["interfaces"], dict):
            for interface_name, details in out["interfaces"].items():
                status = details.get("status", "unknown")
                interface_status[interface_name] = True if status == "connected" else False

    except SchemaEmptyParserError as e:
        log.error("No interface status information found on the device.")
        raise e        

    return interface_status


def get_interface_switchport_output(device, interface):
    """ Get interface switchport output

        Args:
            device ('obj'): Device object
            interface ('str'): interface name
        Return:
            String with interface switchport output
        Raises:
            None
    """
    try:
        return device.execute(f"show interfaces {interface} switchport")
    except SubCommandFailure as e:
        log.error("Could not get device show interface switchport: {e}".format(e=e))
        return None


def get_interface_controller_output(device, interface):
    """ Get interface controller output

        Args:
            device ('obj'): Device object
            interface ('str'): interface name
        Return:
            String with interface controller output
        Raises:
            None
    """
    try:
        return device.execute(f"show interface {interface} controller")
    except SubCommandFailure as e:
        log.error("Could not get device show interface controller: {e}".format(e=e))
        return None


def get_interface_speed_config_range(device, interface):
    """ Get speed config range

        Args:
            device (`obj`): Device object
            interface (`str`): Interface name

        Returns:
            speed_config_range (`list`): speed config range

    """
    speed_config_range = []

    cmd = "conf t\ninterface {interface}\nspeed ".format(interface=interface)
    out = device.api.question_mark_retrieve(cmd, state="config")

    # 10    Force 10 Mbps operation
    # auto  Enable AUTO speed configuration
    p = re.compile(r"(?P<speed_value>\d+|auto) +.+")
    for line in out.splitlines():
        line = line.strip()
        # 10    Force 10 Mbps operation
        # auto  Enable AUTO speed configuration
        m = p.search(line)
        if m:
            speed_config_range.append(m.groupdict()['speed_value'])

    return speed_config_range


def get_interface_type_name(interface):
    """
    Get interface type by interface
    Args:
        interface(`str`): Interface name, example GigabitEthernet0/0/0
    Returns:
        intf_type(`str`): Interface type, example GigabitEthernet
        None
    """
    # GigabitEthernet0/0/0
    pattern = re.compile(r'\d+')
    match = pattern.search(interface)
    intf_type = interface[:match.start()] if match and interface[:match.start()] else None
    return intf_type

def get_object_manager_error_object(device, sw_num):
    """ Get object-manager error objects

        Args:
            device ('obj'): Device object
            sw_num ('str' or 'int'): Switch number

        Return:
            Raw CLI output (str)

        Raises:
            SubCommandFailure
    """

    try:
        output = device.execute(
            "show platform software object-manager switch {sw_num} FP active error-object".format(
                sw_num=sw_num
            )
        )
    except SubCommandFailure as e:
        log.error(
            f"Failed to execute object-manager error-object command "
            f"on switch {sw_num}: {str(e)}"
        )
        return ""
    return output


def get_show_interface_output(device, interface):
    """Get show interface output

        Args:
            device ('obj'): Device object
            interface ('str'): Interface name
        Returns:
            Dictionary with show interface output
        Raises:
            None
    """
    try:
        intf_output_raw = device.execute(
            f'show interfaces {interface}')
    except SubCommandFailure as e:
        log.debug(f"Could not execute show interface: {e}")
        return None

    try:
        intf_output = device.parse(
            f'show interfaces {interface}', output=intf_output_raw)
    except SchemaEmptyParserError as e:
        log.debug(f"Could not parse show interface: {e}")
        return None

    return intf_output
