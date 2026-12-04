# Python
import logging

# Unicon
from unicon.eal.dialogs import Statement, Dialog
from unicon.core.errors import SubCommandFailure

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
import re

def configure_eap_method(device, server_config):

    """ configure EAP method

        Args:
            device ('obj'): Device object
            server_config ('dict'): Dict object
              dictionary contains following keys:
                key_name_compliance ('bool'): eap Key-name (attr 102)
                profile_word ('str'): specify a profile name (max 63 characters)
                description ('str'): provide a description for the EAP profile
                method ('str'): add an allowed method like gtc,fast,leap,md5,mschapv2,peap,tls
                fast_profile_word ('str'): specify the method profile (max 63 characters)
                pki_trustpoint ('str'): set the default pki trustpoint
                exit_eap_profiles ('bool'): exit EAP profiles configuration submode
        Returns:
            None
        Raises:
           Failed configuring EAP method
        Example:
            server_config = {
                     key_name_compliance = True,
                     profile_word = "word1",
                     description = "des1",
                     method = "grc",
                     fast_profile_word = "w1",
                     pki_trustpoint = "pki_word",
                     exit_eap_profiles = True,

                    },
    """
    # initialize list variable
    config_commands = []

    # eap key-name compliance
    if server_config.get("key_name_compliance", False):
        config_commands.append("eap key-name compliance")

    # eap profile p1
    # description des1
    # method gtc
    # method fast profile s1
    # pki-trustpoint pki_word
    # exit
    if "profile_word" in server_config:
        config_commands.append("eap profile {0}".format(server_config["profile_word"]))
        if "description" in server_config:
            config_commands.append("description {0}".format(server_config["description"]))
        if "method" in server_config:
            if "fast_profile_word" not in server_config:
                config_commands.append("method {0}".format(server_config["method"]))
            elif "fast_profile_word" in server_config and server_config["method"] == 'fast':
                config_commands.append("method fast profile {0}".format(server_config["fast_profile_word"]))
        if "pki_trustpoint" in server_config:
            config_commands.append("pki-trustpoint {0}".format(server_config["pki_trustpoint"]))
        if server_config.get("exit_eap_profiles", False):
           config_commands.append("exit")
    try:
        device.configure(config_commands)
        return config_commands
    except SubCommandFailure:
        logger.error('Failed configuring EAP method')
        raise


def configure_tacacs_group(device, server_config):
    """
    Configure aaa tacacs server group
    Args:
        device ('obj'): Device object
        server_config('dict'): Dictionary of configurations for server
            dictionary contains following keys:
                server_group ('str'): Tacacs server group name
                server_name ('str'): Tacacs server name
                vrf('str'):  vrf name
                mgmt_intf('str'):  Management interface
                timeout('int'): <1-1000>  Wait time (default 5 seconds)
    Returns:
        configurations list
    Raises:
        SubCommandFailure
    Example:
        server_config = {
                    server_group = "sg1",
                    server_name = "sname1",
                    vrf = "vrf1",
                    mgmt_intf = "GigabitEthernet0/0",
                    timeout = 10,
                },
    """
    #initialize list variable
    config_list = []

    # aaa group server tacacs sg1
    if 'server_group' in server_config:
        config_list.append("aaa group server tacacs {}".format(server_config['server_group']))

    # server name sname1
    if 'server_name' in server_config:
        config_list.append("server name {}".format(server_config['server_name']))

    # ip vrf forwarding vrf1
    if 'vrf' in server_config:
        config_list.append("ip vrf forwarding {}".format(server_config['vrf']))

    # ip tacacs source-interface GigabitEthernet0/0
    if 'mgmt_intf' in server_config:
        config_list.append("ip tacacs source-interface {}".format(server_config['mgmt_intf']))

    # timeout 10
    if 'timeout' in server_config:
        config_list.append("timeout {}".format(server_config['timeout']))

    try:
        device.configure(config_list)
        return config_list
    except SubCommandFailure:
        logger.error('Failed configuring aaa tacacs server group')
        raise

def configure_radius_group(device, server_config):
    """
    Configure aaa radius server group
    Args:
        device ('obj'): Device object
        server_config('dict'): Dictionary of configurations for server
            dictionary contains following keys:
                server_group ('str'): Radius server group name
                server_name ('str'): Radius server name
                vrf('str'):  vrf name
                mgmt_intf('str'):  Management interface
                ipv6_intf('str'):  IPv6 interface
                retransmit('int'):  <1-100>  Number of retries for a transaction (default is 3)
                timeout('int'): <1-1000>  Wait time (default 5 seconds)
                ip_addr ('str'): ISE IP
                ipv6_addr ('str'): ISE IPv6 address
                key('str'): Server key
                dscp_auth (<1-63>): Radius DSCP (Differentiated Services Code Point) marking value for Authentication
                dscp_acct (<1-63>): Radius DSCP (Differentiated Services Code Point) marking value for Accounting
    Returns:
        configurations list
    Raises:
        SubCommandFailure
    Example:
        server_config = {
                    server_group = "sg1",
                    server_name = "sname1",
                    vrf = "vrf1",
                    mgmt_intf = "GigabitEthernet0/0",
                    ipv6_intf = "vlan999",
                    retransmit = 0,
                    timeout = 10,
                    ip_addr = "11.19.99.99",
                    ipv6_addr = "2001::1",
                    key = "cisco123',
                    dscp_auth = '20',
                    dscp_acct = '10'
                },
    """
    #initialize list variable
    config_list = []

    # aaa group server radius sg1
    if 'server_group' in server_config:
        config_list.append("aaa group server radius {}".format(server_config['server_group']))

    # server name sname1
    if 'server_name' in server_config:
        config_list.append("server name {}".format(server_config['server_name']))

    # ip vrf forwarding vrf1
    if 'vrf' in server_config:
        config_list.append("ip vrf forwarding {}".format(server_config['vrf']))

    # ip radius source-interface GigabitEthernet0/0
    if 'mgmt_intf' in server_config:
        config_list.append("ip radius source-interface {}".format(server_config['mgmt_intf']))

    # ipv6 radius source-interface vlan999
    if 'ipv6_intf' in server_config:
        config_list.append("ipv6 radius source-interface {}".format(server_config['ipv6_intf']))

    # radius server sname1
    if 'server_name' in server_config:
        config_list.append("radius server {}".format(server_config['server_name']))

    # address ipv4 11.19.99.99 auth-port 1812 acct-port 1813
    if 'ip_addr' in server_config:
       config_list.append("address ipv4 {} auth-port 1812 acct-port 1813".format(server_config['ip_addr']))

    # address ipv6 2001::1 auth-port 1812 acct-port 1813
    if 'ipv6_addr' in server_config:
        config_list.append("address ipv6 {} auth-port 1812 acct-port 1813".format(server_config['ipv6_addr']))
        
    # key cisco123
    if 'key' in server_config:
       config_list.append("key {}".format(server_config['key']))

    # retransmit 0
    if 'retransmit' in server_config:
        config_list.append("retransmit {}".format(server_config['retransmit']))

    # timeout 10
    if 'timeout' in server_config:
        config_list.append("timeout {}".format(server_config['timeout']))

    # dscp auth 20
    if 'dscp_auth' in server_config:
        config_list.append(f"dscp auth {server_config['dscp_auth']}")

    # dscp acct 10
    if 'dscp_acct' in server_config:
        config_list.append(f"dscp acct {server_config['dscp_acct']}")


    try:
        device.configure(config_list)
        return config_list
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed configuring aaa radius server group. Error:\n{e}')


def configure_radius_group_load_balance_method(device,group,batch_size = None):
    """
    Configure aaa radius server group
    Args:
        device ('obj'): Device object
        group ('str'): Radius server group name
        batch_size ('int'): batch size
    Returns:
        None
    Raises:
        SubCommandFailure        
    """
    config_list = [f"aaa group server radius {group}"]
    if batch_size:
        config_list.append(f"load-balance method least-outstanding batch-size {batch_size}")
    else:            
        config_list.append("load-balance method least-outstanding ignore-preferred-server")

    try:
        device.configure(config_list)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed configuring aaa radius server group load balance method. Error:\n{e}')


def configure_coa(device, config_dict):
    """
    COA Configuration for dot1x and mab
    Args:
        device ('obj'): Device object
        config_dict ('dict'): Dictionary of interface configuration details
            dictionary contains following keys:
                auth_type(all, any, session-key) : all(Matches when all attributes match)
                                                    any(Matches when all sent attributes match)
                                                    session-key(Matches with session key attribute only)
                hostname(hostname/ipv4/ipv6) : Ip/ipv6 or hostname of the RADIUS client
                vrf : VRF name
                encryption_type(0,6,7): 0(UNENCRYPTED), 6(ENCRYPTED), 7(HIDDEN)
                server_key(str) : Specify a RADIUS client server-key
                ignore_retransmission(bool) : Drop packets using same radius id
                ignore_server-key(bool) : Ignore shared secret
                ignore_session-key(bool) : Ignore attr 151

    Returns:
        None

    Example: {
                'auth_type': 'all',
                'hostname': 'hostname',
                'vrf': 'vrf1',
                'encryption_type' : 0,
                'server_key' : 'secretkey',
                'ignore_retransmission': True,
                'ignore_server_key': True,
                'ignore_session_key': True
                }

    """
    config_list = ["aaa server radius dynamic-author"]

    '''
    auth-type <auth_type>
    '''
    if 'auth_type' in config_dict:
        config_list.append("auth-type {}".format(config_dict['auth_type']))

    '''
    client <hostname> server-key <server_key>
    client <hostname> server-key <encryption_type> <server_key>
    '''
    if 'hostname' in config_dict:
        if 'encryption_type' in config_dict:
            config_list.append("client {} server-key {} {}".
                               format(config_dict['hostname'], config_dict['encryption_type'],
                                      config_dict['server_key']))
        elif 'vrf' in config_dict:
            config_list.append("client {} vrf {} server-key {}".format(config_dict['hostname'],
                                                                       config_dict['vrf'],
                                                                       config_dict['server_key']))

        elif 'server_key' in config_dict:
            config_list.append("client {} server-key {}".format(config_dict['hostname'],
                                                                config_dict['server_key']))

    # ignore retransmission
    # ignore server-key
    # ignore session-key
    if 'ignore_retransmission' in config_dict and config_dict['ignore_retransmission']:
        config_list.append("ignore retransmission")
    if 'ignore_server_key' in config_dict and config_dict['ignore_server_key']:
        config_list.append("ignore server-key")
    if 'ignore_session_key' in config_dict and config_dict['ignore_session_key']:
        config_list.append("ignore session-key")

    try:
        device.configure(config_list)
    except SubCommandFailure:
        logger.error('Failed configuring COA on device {}'.format(device))
        raise

def configure_enable_aes_encryption(device, master_key, old_key=None, proceed_without_old_key=False):
    """
        enables aes password encryption
        Args:
            device ('obj'): Device object
            master_key ('str'): Master key(New key with minimum length of 8 chars)
            old_key ('str', optional): Existing key already configured on device.
            proceed_without_old_key ('bool', optional): Proceed without providing old key if bool is True
        Returns:
            None
        Raises:
            SubCommandError
    """
    dialog = Dialog(
        [
            Statement(
                pattern=r".*New\s*key.*",
                action=f"sendline({master_key})",
                loop_continue=True,
                continue_timer=False,
            ),

            Statement(
                pattern=r".*Confirm\s*key.*",
                action=f"sendline({master_key})",
                loop_continue=True,
                continue_timer=False,
            ),

            Statement(
                pattern=r"Old\s*key.*",
                action=lambda spawn: spawn.sendline(old_key if old_key else ''),
                loop_continue=True,
                continue_timer=False,
            ),

            Statement(
                pattern=r".*Do you want to proceed without providing old key\?.*",
                action=lambda spawn: spawn.sendline('yes' if proceed_without_old_key else 'no'),
                loop_continue=True,
                continue_timer=False,
            )
        ]
    )
    try:
        device.configure("key config-key password-encrypt", reply=dialog)
        device.configure("password encryption aes")
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not enables aes password encryption on device {device}.\nError:"
            " {e}".format(device=device.name, e=str(e))
        )


def configure_username_secure(device,
                              master_key=None,
                              old_master_key=None,
                              username=None,
                              pwd=None,
                              enable_secret=None,
                              algorithm_type='type6'):
    """Configure username/enable secret with Type 6 (AES) or Type 9 (scrypt).

    Type 6 (AES):
        Step 1: key config-key password-encrypt   (sets AES master key)
        Step 2: password encryption aes           (enables AES globally)
        Step 3: username / enable secret          (auto-converts to Type 6)
        Requires 'master_key'.

    Type 9 (scrypt):
        Uses 'algorithm-type scrypt' keyword — no master key needed.

    Args:
        device          ('obj'):           Device object
        master_key      ('str', optional): AES master key (min 8 chars).
                                           Required for Type 6. Ignored for Type 9.
        old_master_key  ('str', optional): Existing master key for key rotation (Type 6 only).
                                           Default None.
        username        ('str', optional): Username to configure.
                                           Must be provided together with 'pwd'.
                                           Default None (skip username config).
        pwd             ('str', optional): Secret for the username.
                                           Required when username is provided.
        enable_secret   ('str', optional): Enable secret password.
                                           Default None (skip enable secret config).
        algorithm_type  ('str', optional): 'type6' for AES or 'type9' for scrypt.
                                           Default 'type6'.
    Returns:
        None
    Raises:
        ValueError: If invalid arguments are provided (bad algorithm_type, missing pwd for username, or missing master_key for Type 6).
        SubCommandFailure: If configuration fails on the device.
    """
    config_list = []

    if algorithm_type not in ('type6', 'type9'):
        raise ValueError(
            "Invalid algorithm_type '{alg}'. Use 'type6' or 'type9'.".format(
                alg=algorithm_type)
        )

    if username and not pwd:
        raise ValueError(
            "'username' requires 'pwd'. "
            "Provide the secret password for username '{username}'.".format(
                username=username)
        )

    if algorithm_type == 'type6':
        if not master_key:
            raise ValueError(
                "Type 6 (AES) requires 'master_key'. "
                "Provide the AES master key for encryption."
            )
        if username and pwd:
            logger.debug(
                "Configuring username '{username}' secret (Type 6 AES) "
                "on {name}".format(username=username, name=device.name)
            )
            config_list.append(
                'username {username} secret {pwd}'.format(
                    username=username, pwd=pwd)
            )
        if enable_secret:
            logger.debug(
                "Configuring enable secret (Type 6 AES) "
                "on {name}".format(name=device.name)
            )
            config_list.append(
                'enable secret {enable_secret}'.format(
                    enable_secret=enable_secret)
            )
        if config_list:
            try:
                configure_enable_aes_encryption(device, master_key, old_master_key)
                device.configure(config_list)
            except SubCommandFailure as e:
                raise SubCommandFailure(
                    "Type 6 (AES) credential configuration failed on device "
                    "'{name}'. Error: {error}".format(
                        name=device.name, error=e)
                )

    elif algorithm_type == 'type9':
        if username and pwd:
            logger.debug(
                "Removing existing password for username '{username}' before "
                "configuring Type 9 (scrypt) secret on {name}".format(
                    username=username, name=device.name)
            )
            try:
                device.configure(
                    'no username {username} password'.format(username=username))
            except SubCommandFailure:
                pass  # OK if no password was configured
            logger.debug(
                "Configuring username '{username}' with Type 9 (scrypt) secret "
                "on {name}".format(username=username, name=device.name)
            )
            config_list.append(
                'username {username} algorithm-type scrypt secret {pwd}'.format(
                    username=username, pwd=pwd)
            )
        if enable_secret:
            logger.debug(
                "Configuring enable secret with Type 9 (scrypt) "
                "on {name}".format(name=device.name)
            )
            config_list.append(
                'enable algorithm-type scrypt secret {enable_secret}'.format(
                    enable_secret=enable_secret)
            )
        if config_list:
            try:
                device.configure(config_list)
            except SubCommandFailure as e:
                raise SubCommandFailure(
                    "Type 9 (scrypt) credential configuration failed on device "
                    "'{name}'. Error: {error}".format(
                        name=device.name, error=e)
                )


def configure_disable_aes_encryption(device, new_key=None):
    """
        removes aes password encryption
        Args:
            device ('obj'): Device object
            new_key ('str'): Optional new master key to set 
        Returns:
            None
        Raises:
            SubCommandError
    """
    dialog = Dialog(
        [
            Statement(
                pattern=r".*Continue\s*with\s*master\s*key\s*deletion.*",
                action="sendline(yes)",
                loop_continue=True,
                continue_timer=False,
            ),
            
             Statement(
                pattern=r".*Do you want to proceed with setting a new master key.*",
                action="sendline(yes)",
                loop_continue=True,
                continue_timer=False,
            ),
            
            Statement(
                pattern=r".*New\s*key.*",
                action=f"sendline({new_key})",
                loop_continue=True,
                continue_timer=False,
            ),
            
            Statement(
                pattern=r".*Confirm\s*key.*",
                action=f"sendline({new_key})",
                loop_continue=True,
                continue_timer=False,
            )
        
        ]
    )
    try:
        device.configure("no key config-key password-encrypt", reply=dialog)
        device.configure("no password encryption aes")
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not remove aes password encryption on {device}.\nError: {e}".format(
                device=device.name, e=str(e))
        )


def configure_radius_attribute_6(device):

    """
    Configure radius attribute 6 on-for-login-auth
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "radius-server attribute 6 on-for-login-auth"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure radius attribute 6 on-for-login-auth'
        )

def unconfigure_radius_attribute_6(device):

    """
    Unconfigure radius attribute 6 on-for-login-auth
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "no radius-server attribute 6 on-for-login-auth"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure radius attribute 6 on-for-login-auth'
        )


def configure_any_radius_server(device, server_name, addr_type, address, authport, acctport, secret, non_standard=False):

    """ Configure radius server on device
    Args:
        device (`obj`): Device object
        server_name (`str`): Radius server name
        addr_type (`str`): Address type v4 or v6
        address (`str`): ISE Ip
        authport (`int`): Auth port
        acctport (`int`): Acct port
        secret (`str`): ISE Secret key
        non_standard (`bool`, optional): Configure non-standard attribute support.
            Defaults to False.
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd = [
        "radius server {server_name}".format(server_name=server_name),
        "address {addr_type} {address} auth-port {authport} acct-port {acctport}".\
            format(addr_type=addr_type,address=address,authport=authport,acctport=acctport),
    ]
    if non_standard:
        cmd.append("non-standard")
    cmd.append("key {secret}".format(secret=secret))
    try:
        device.configure(cmd)
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure radius server {server_name}'.format(server_name=server_name)
        )

def unconfigure_any_radius_server(device, server_name):

    """ Unconfigure radius server on device
    Args:
        device (`obj`): Device object
        server_name (`str`): Radius server name
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "no radius server {server_name}".format(server_name=server_name)
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure radius server {server_name}'.format(server_name=server_name)
        )

def configure_radius_server_group(device, servergrp, rad_server):

    """ Configure aaa radius server group
    Args:
        device (`obj`): Device object
        servergrp (`str`): Radius Server Grp name
        rad_server (`str`): Radius Server
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "aaa group server radius {servergrp}".format(servergrp=servergrp),
            "server name {rad_server}".format(rad_server=rad_server)
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA radius server group {servergrp}'.format(servergrp=servergrp)
        )

def unconfigure_radius_server_group(device, servergrp):

    """ unconfigure aaa radius server group
    Args:
        device (`obj`): Device object
        servergrp (`str`): Radius Server Grp name
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "no aaa group server radius {servergrp}".format(servergrp=servergrp)
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA radius server group {servergrp}'.format(servergrp=servergrp)
        )

def configure_aaa_new_model(device):

    """ configure aaa new-model
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "aaa new-model"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA new-model'
        )

def configure_aaa_default_dot1x_methods(device,server_grp,group_type='group',group_type2=None,server_grp2=None):
    """ configure aaa default dot1x methods
        Args:
            device (`obj`): Device object
            server_grp (`str`): Radius Server Grp name
            group_type ('str'): Group type. Options are 'group','cache','local'
            server_grp2 (`str`, optional): 2nd Radius Server Grp name. i.e aaa cache feature (Default is None)
            group_type2 ('str', optional): 2nd Group type. Options are 'group','cache','local' (Default is None)
        Return:
            None
        Raise:
            SubCommandFailure: Failed configuring
        Examples:
            configure_aaa_default_dot1x_methods(switch1,'testRadiusGrp')
            configure_aaa_default_dot1x_methods(switch1,'radiusGroup',group_type='cache',
                group_type2='group',server_grp2='radiusGroup')
    """
    if group_type2 is None:
        group_type2 = ""
    if server_grp2 is None:
        server_grp2 = ""

    try:
        device.configure([
            "aaa authentication dot1x default {group_type} {server_grp} {group_type2} {server_grp2}".format(
                group_type=group_type,server_grp=server_grp,group_type2=group_type2,server_grp2=server_grp2),
            "aaa authorization network default {group_type} {server_grp} {group_type2} {server_grp2}".format(
                group_type=group_type,server_grp=server_grp,group_type2=group_type2,server_grp2=server_grp2),
            "aaa accounting dot1x default start-stop group {server_grp}".format(server_grp=server_grp),
            "aaa accounting network default start-stop group {server_grp}".format(server_grp=server_grp)
            ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA dot1x default method {server_grp}'.format(server_grp=server_grp)
        )

def unconfigure_aaa_default_dot1x_methods(device):

    """ configure aaa default dot1x methods
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "no aaa authentication dot1x default",
            "no aaa authorization network default",
            "no aaa accounting dot1x default",
            "no aaa accounting network default"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure AAA dot1x default method'
        )

def configure_aaa_login_method_local(device, servergrp, auth_method='local', fallback_method=None):

    """ Configure AAA login with proper authentication for line and vty
    (SECURE replacement for configure_aaa_login_method_none)
    
    Example:
            device.api.configure_aaa_login_method_local(servergrp='SECURE_LOGIN', auth_method='local')
            
            aaa authentication login SECURE_LOGIN local
            line con 0
            login authentication SECURE_LOGIN
            line vty 0 4
            login authentication SECURE_LOGIN
            transport input ssh
            line vty 5 15
            login authentication SECURE_LOGIN
            transport input ssh
    Args:
        device (`obj`): Device object
        servergrp (`str`): Authentication list name
        auth_method (`str`, optional): Primary auth method - 'local', 'group radius', 
                                       'group tacacs+'. Default: 'local'
        fallback_method (`str`, optional): Fallback auth method (e.g., 'local'). Default: None
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
        ValueError: If invalid parameters provided
    """
    # Input validation to prevent command injection
    if not servergrp or not re.match(r'^[a-zA-Z0-9_\-]+$', servergrp):
        raise ValueError(f"Invalid servergrp name: {servergrp}")

    valid_methods = ['local', 'group radius', 'group tacacs+', 'enable']
    if auth_method not in valid_methods:
        raise ValueError(
            f"Invalid auth_method: {auth_method}. Must be one of {valid_methods}"
        )

    if fallback_method and fallback_method not in valid_methods:
        raise ValueError(
            f"Invalid fallback_method: {fallback_method}. Must be one of {valid_methods}"
        )

    auth_cmd = f"aaa authentication login {servergrp} {auth_method}"
    if fallback_method:
        auth_cmd += f" {fallback_method}"

    try:
        device.configure([
            auth_cmd,
            "line con 0",
            f"login authentication {servergrp}",
            "line vty 0 4",
            f"login authentication {servergrp}",
            "transport input ssh",
            "line vty 5 15",
            f"login authentication {servergrp}",
            "transport input ssh"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            f'Could not configure AAA login method for {servergrp}'
        )

def configure_aaa_login_method_none(device,servergrp):

    """ This configure will enable login method none that is applicable for line and vty
    from getting locked for password
    Args:
        device (`obj`): Device object
        servergrp (`str`): Radius Server Grp name
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "aaa authentication login {servergrp} none".format(servergrp=servergrp),
            "line con 0",
            "login authentication {servergrp}".format(servergrp=servergrp),
            "line vty 0 4",
            "login authentication {servergrp}".format(servergrp=servergrp),
            "line vty 5 15",
            "login authentication {servergrp}".format(servergrp=servergrp)
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA login  method none {servergrp}'.format(servergrp=servergrp)
        )

def unconfigure_aaa_login_method_none(device,servergrp):

    """ This configure will enable login method none that is applicable for line and vty
        from getting locked for password
    Args:
        device (`obj`): Device object
        servergrp (`str`): Radius Server Grp name
    Return:
        None
    Raise:
        ValueError: If input parameters contain invalid characters
        SubCommandFailure: Failed configuring
    """
    if not re.match(r'^[\w\-\.]+$', servergrp):
        raise ValueError("Invalid characters in servergrp: must be alphanumeric, hyphen, underscore, or dot")

    try:
        device.configure([
            "line con 0",
            "no login authentication {servergrp}".format(servergrp=servergrp),
            "line vty 0 4",
            "no login authentication {servergrp}".format(servergrp=servergrp),
            "line vty 5 15",
            "no login authentication {servergrp}".format(servergrp=servergrp),
            "no aaa authentication login {servergrp} none".format(servergrp=servergrp)
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure AAA login  method none {servergrp}'.format(servergrp=servergrp)
    )

def configure_wired_radius_attribute_44(device):

    """ To configure radius attribute 44 for wired
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "radius-server attribute 44 extend-with-addr"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure wired radius attribute 44'
        )


def unconfigure_wired_radius_attribute_44(device):

    """ To unconfigure radius attribute 44 for wired
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "no radius-server attribute 44 extend-with-addr"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure wired radius attribute 44'
        )

def configure_radius_interface(device, interface, protocol='ipv4'):

    """ Configure Radius Interface
    Args:
        device ('obj'): device to use
        interface('str'): Interface to be configured
        protocol ('str',optional): Protocol type. Default 'ipv4

    Returns:
        None
    Raises:
        SubCommandFailure: Failed configuring Radius Interface
    """
    try:
        if protocol == 'ipv4':
            device.configure(["ip radius source-interface {interface}".format(interface=interface)])
        else:
            device.configure(["ipv6 radius source-interface {interface}".format(interface=interface)])

    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not Configure Radius Interface"
        )

def unconfigure_radius_interface(device, interface, protocol='ipv4'):

    """ Configure Radius Interface
    Args:
        device ('obj'): device to use
        interface('str'): Interface to be configured
        protocol ('str',optional): Protocol type. Default 'ipv4
    Returns:
        None
    Raises:
        SubCommandFailure: Failed configuring Radius Interface
    """
    try:
        if protocol == 'ipv4':
            device.configure(["no ip radius source-interface {interface}".format(interface=interface)])
        else:
            device.configure(["no ipv6 radius source-interface {interface}".format(interface=interface)])
    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not Configure Radius Interface"
        )


def clear_aaa_cache(device, server_grp, profile='all'):
    """ Clear AAA Cache
        Args:
            device (`obj`): Device object
            server_grp (`str`): Radius Server Grp name
            profile ('str',optional): Profile name to clear. Default 'all.'
        Return:
            None
        Raise:
            SubCommandFailure: Failed configuring
        Examples:
            switch1.api.clear_aaa_cache('radiusGroup')
    """
    try:
        device.execute('clear aaa cache group {server_grp} {profile}'.format(
            server_grp=server_grp,
            profile=profile))
    except SubCommandFailure:
        raise SubCommandFailure(
            "Failed to execute clear aaa cache"
        )


def configure_username(device, username, pwd, encryption=0, privilege=''):
    """ Configure a user with a password
        Args:
            device ('obj'): Device object
            username ('str'): User name
            pwd ('str'): Password for the user
            encryption ('int',optional): Encryption level (Default 0 for cleartext)
            privilege ('int',optional): User privilege level (0-15)
        Return:
            None
        Raise:
            SubCommandFailure: Failed configuring
        Examples:
            dut1.api.configure_username(username='testUser', pwd='secretPwd')
            -->username testUser password 0 secretPwd
            dut1.api.configure_username(username='testUser', pwd='secretPwd', privilege='1')
            -->username testUser privilege 1 password secretPwd
    """
    try:
        # Update str with password encryption level
        if encryption:
            pwd = '{encryption} {pwd}'.format(encryption=encryption,pwd=pwd)
        if privilege:
            username = '{username} privilege {privilege}'.format(username=username,privilege=privilege)
        device.configure('username {username} password {pwd}'.format(username=username,pwd=pwd))
    except SubCommandFailure:
        raise SubCommandFailure(
            "Failed to configure user {username}".format(username=username)
        )


def unconfigure_username(device, username):
    """ Configure a user with a password
        Args:
            device (`obj`): Device object
            username (`str`): User name
        Return:
            None
        Raise:
            SubCommandFailure: Failed configuring
        Examples:
            dut1.api.unconfigure_username(username='testUser')
    """
    try:
        device.configure('no username {username}'.format(username=username))
    except SubCommandFailure:
        raise SubCommandFailure(
            "Failed to unconfigure user {username}".format(username=username)
        )


def configure_radius_automate_tester(device, server_name, username, idle_time=None):
    """ configure Radius Automate Tester. It polls the radius to make sure it is alive.
    Args:
        device (`obj`): Device object
        server_name ('str'): Radius server name
        username ('str'): Identity Username to query radius server
        idle_time ('int',optional): Radius polling interval in min.
                                  Default: None. Device will add idle time depending on IOS version
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    if idle_time is None:
        optCfg = ""
    else:
        optCfg = "idle-time {idle_time}".format(idle_time=str(idle_time))
    try:
        device.configure([
            "radius server {server_name}".format(server_name=server_name),
            "automate-tester username {username} {optCfg}".format(username=username,optCfg=optCfg)
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not configure radius automate tester"
        )

def unconfigure_radius_automate_tester(device, server_name, username):
    """ Unconfigure Radius Automate Tester.
    Args:
        device (`obj`): Device object
        server_name ('str'): Radius server name
        username ('str'): Identity Username to query radius server
    Return:
        None
    Raise:
        ValueError: If input parameters contain invalid characters
        SubCommandFailure: Failed configuring
    """
    safe_pattern = re.compile(r'^[\w\-\.]+$')
    if not safe_pattern.match(server_name):
        raise ValueError("Invalid characters in server_name")
    if not safe_pattern.match(username):
        raise ValueError("Invalid characters in username")

    try:
        device.configure([
            "radius server {server_name}".format(server_name=server_name),
            "no automate-tester username {username}".format(username=username)
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not unconfigure Radius automate tester"
        )

def configure_radius_interface_vrf(device, interface, vrf, protocol='ip'):

    """ Configure Radius Interface via vrf
    Args:
        device ('obj'): device to use
        interface('str'): Interface to be configured
        vrf('str'): VRF name
        protocol ('str',optional): Protocol type. Default 'ip'

    Returns:
        None

    Raises:
        SubCommandFailure: Failed configuring Radius Interface via vrf

    """

    try:
        device.configure(["{protocol} radius source-interface {interface} vrf {vrf}".format(protocol=protocol,interface=interface, vrf=vrf)])
    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not Configure Radius Interface via vrf"
        )

def unconfigure_radius_interface_vrf(device, interface, vrf, protocol='ip'):

    """ Unconfigure Radius Interface via vrf
    Args:
        device ('obj'): device to use
        interface('str'): Interface to be configured
        vrf('str'): VRF name
        protocol ('str',optional): Protocol type. Default 'ip'

    Returns:
        None

    Raises:
        SubCommandFailure: Failed unconfiguring Radius Interface via vrf

    """

    try:
        device.configure(["no {protocol} radius source-interface {interface} vrf {vrf}".format(protocol=protocol, interface=interface, vrf=vrf)])
    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not Unconfigure Radius Interface via vrf"
        )

def configure_common_criteria_policy(device,
                                     policy_name,
                                     char_changes=None,
                                     copy=None,
                                     lifetime=None,
                                     lower_case=None,
                                     upper_case=None,
                                     max_len=None,
                                     min_len=1,
                                     no_value=None,
                                     num_count=None,
									 char_rep=None,
									 restrict=False,
                                     special_case=None):

    """ Configure aaa common criteria policy
    Args:
        device (`obj`):                 Device object
        policy_name (`str`):            Policy name
        char_changes (`str`, optional): Number of change characters between old and new passwords
        copy (`str`, optional):         Copy from policy
        lifetime (`dict`, optional):    lifetime configuration
        lower_case (`str`, optional):   Number of lower-case characters
        upper_case (`str`, optional):   Number of upper-case characters
        max_len (`str`, optional):      Specify the maximum length of the password
        min_len (`str`, optional):      Specify the minimum length of the password
        no_value (`dict`, optional):    value to unconfigure
        num_count (`str`, optional):    Number of numeric characters
        char_rep (`str`, optional):     Maximum number of times a character can repeat consecutively in password
        restrict (`bool`, optional):     Prohibit consecutive 4 characters or numbers from the keyboard
        special_case (`str`, optional): Number of special characters

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    configs = ["aaa common-criteria policy {pol}".format(pol=policy_name)]
    if char_changes:
        configs.append("char-changes {char}".format(char=char_changes))
    if copy:
        configs.append("copy {copy_pol}".format(copy_pol=copy))
    if lifetime:
       for key in lifetime:
           configs.append("lifetime {attr} {val}".format(attr=key, val=lifetime[key]))
    if lower_case and int(lower_case) > 0:
        configs.append("lower-case {low}".format(low=lower_case))
    if upper_case and int(upper_case) > 0:
        configs.append("upper-case {up}".format(up=upper_case))
    if max_len:
        configs.append("max-length {maxl}".format(maxl=max_len))
    if int(min_len) > 1:
        configs.append("min-length {minl}".format(minl=min_len))
    if no_value:
        if 'lifetime' in no_value:
            configs.append("no lifetime {val1} {val2}".format(
                val1=no_value["lifetime"][0],
                val2=no_value["lifetime"][1]))
        else:
            for key in no_value:
                configs.append("no {attr} {val}".format(attr=key,
                    val=no_value[key]))
    if num_count and int(num_count) > 0:
        configs.append("numeric-count {num}".format(num=num_count))
    if special_case:
        configs.append("special-case {spcl}".format(spcl=special_case))
    if char_rep:
        configs.append("character-repetition {rep}".format(rep=char_rep))
    if restrict:
        configs.append("restrict-consecutive-letters")

    try:
        device.configure(configs)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure aaa common criteria policy {pol} "
            "Error: {error}".format(pol=policy_name, error=e
            )
        )

def unconfigure_common_criteria_policy(device,
                                       policy_name):

    """ Unconfigure aaa common criteria policy
    Args:
        device (`obj`):      Device object
        policy_name (`str`): Policy name

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    try:
        out = device.configure("no aaa common-criteria policy {pol}".format(
                               pol=policy_name))
        if '% Policy {pol} cannot be deleted'.format(pol=policy_name) in out:
            raise SubCommandFailure(out)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not unconfigure aaa common criteria policy {pol} "
            "Error: {error}".format(pol=policy_name, error=e
            )
        )

def configure_enable_policy_password(device,
                                     password,
                                     policy_name=None,
                                     password_type=None):

    """ Configure enable password with policy
    Args:
        device (`obj`):                  Device object
        password (`str`):                Password
        policy_name (`str`, optional):   Policy name
        password_type ('str', optional): Password type
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    if policy_name:
        config = "enable common-criteria-policy {pol} password {ptype} {pwd}".format(
                            pol=policy_name, ptype=password_type, pwd=password)
    else:
        config = "enable password {pwd}".format(pwd=password)

    try:
        out = device.configure(config)
        if '% Password' in out:
            raise SubCommandFailure(out)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure enable password with policy {pwd} "
            "Error: {error}".format(pwd=password, error=e
            )
        )

def configure_enable_policy_password_secure(device,
                                            password,
                                            master_key=None,
                                            old_master_key=None,
                                            algorithm_type='type6'):
    """Configure enable password with policy using Type 6 (AES) or Type 9 (scrypt).

    Type 6 (AES):
        Step 1: key config-key password-encrypt  (sets AES master key)
        Step 2: password encryption aes          (enables AES globally)
        Step 3: enable password / enable common-criteria-policy (auto-converts to Type 6)
        Requires 'master_key'.

    Type 9 (scrypt):
        Uses 'enable algorithm-type scrypt secret' — no master key needed.

    Args:
        device          ('obj'):           Device object
        password        ('str'):           Password/secret value
        master_key      ('str', optional): AES master key (min 8 chars).
                                           Required for Type 6. Ignored for Type 9.
        old_master_key  ('str', optional): Existing master key for key rotation (Type 6 only).
                                           Default None.
        algorithm_type  ('str', optional): 'type6' for AES or 'type9' for scrypt.
                                           Default 'type6'.
    Return:
        None
    Raise:
        ValueError: If invalid algorithm_type or missing master_key for Type 6.
        SubCommandFailure: If configuration fails on the device.
    """
    if algorithm_type not in ('type6', 'type9'):
        raise ValueError(
            "Invalid algorithm_type '{alg}'. Use 'type6' or 'type9'.".format(
                alg=algorithm_type)
        )

    if algorithm_type == 'type6':
        if not master_key:
            raise ValueError(
                "Type 6 (AES) requires 'master_key'. "
                "Provide the AES master key for encryption."
            )
        configure_enable_aes_encryption(device, master_key, old_master_key)
        config = "enable password {pwd}".format(pwd=password)

    elif algorithm_type == 'type9':
        config = "enable algorithm-type scrypt secret {pwd}".format(pwd=password)
    
    try:
        device.configure(
            config,
            error_patterns=[r".*%\s*[Pp]assword.*"]
        )
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure enable password ({alg}). "
            "Error: {error}".format(alg=algorithm_type, error=e)
        )

def unconfigure_enable_policy_password(device,
                                       password,
                                       policy_name=None,
                                       password_type=None):

    """ Unconfigure enable password with policy
    Args:
        device (`obj`):                   Device object
        password (`str`):                 Password
        policy (`str`, optional):         Policy name
        password_type ('str', optional) : Password type

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    if policy_name:
        config = "no enable common-criteria-policy {pol} password {ptype} {pwd}".format(
                            pol=policy_name, ptype=password_type, pwd=password)
    else:
        config = "no enable password {pwd}".format(pwd=password)

    try:
        device.configure(config)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure enable password with policy {pwd} "
            "Error: {error}".format(pwd=password, error=e
            )
        )

def unconfigure_enable_policy_password_secure(device, password):
    """Unconfigure enable secret/password (with or without policy).

    Args:
        device        ('obj'):           Device object
        policy_name   ('str', optional): Common criteria policy name. Default None.
        password_type ('str', optional): Encryption type '0', '7', or '6'. Default None.
        password      ('str', optional): Password value (required when policy_name set).
        secret        ('bool', optional): If True, removes 'enable secret'.
                                          If False, removes 'enable password'. Default True.
    Return:
        None
    Raise:
        SubCommandFailure: Failed unconfiguring
    """
    if password:
        config = "no enable password {passw}".format(passw=password)
    else:
        config = "no enable password"

    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not unconfigure enable password. "
            "Error: {error}".format(error=e)
        )

def configure_service_password_encryption(device):

    """ Configures service password encryption
    Args:
        device ('obj'): device to use

    Returns:
        None

    Raises:
        SubCommandFailure: Failed configuring service password encryption

    """

    try:
        device.configure("service password-encryption")
    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not configure service password encryption"
        )

def unconfigure_service_password_encryption(device):

    """ Unconfigures service password encryption
    Args:
        device ('obj'): device to use

    Returns:
        None

    Raises:
        SubCommandFailure: Failed unconfiguring service password encryption

    """

    try:
        device.configure("no service password-encryption")
    except SubCommandFailure:
        raise SubCommandFailure(
            "Could not unconfigure service password encryption"
        )

def configure_aaa_auth_proxy(device, server_grp):

    """
    Configure AAA auth proxy
    Args:
        device (`obj`): Device object
        server_grp ('str'): Name of the server group

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring AAA auth proxy
    """
    try:
        device.configure([
            f"aaa authorization auth-proxy default group {server_grp}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA auth proxy'
        )

def unconfigure_aaa_auth_proxy(device, server_grp):

    """
    Unconfigure AAA auth proxy
    Args:
        device (`obj`): Device object
        server_grp ('str'): Name of the server group

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring AAA auth proxy
    """
    try:
        device.configure([
            f"no aaa authorization auth-proxy default group {server_grp}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure AAA auth proxy'
        )

def configure_wired_radius_attribute(device, attr_num, attr_profile):

    """ To configure radius attribute
    Args:
        device (`obj`): Device object
        attr_num ('str'): Attribute number to be configured
        attr_profile ('str'): Attribute profile to be configured

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring radius attribute
    """
    try:
        device.configure([
            f"radius-server attribute {attr_num} {attr_profile}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure wired radius attribute'
        )

def unconfigure_wired_radius_attribute(device, attr_num, attr_profile):

    """ To unconfigure radius attribute
    Args:
        device (`obj`): Device object
        attr_num ('int'): Attribute number to be configured
        attr_profile ('str'): Attribute profile to be configured

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring radius attribute
    """
    try:
        device.configure([
            f"no radius-server attribute {attr_num} {attr_profile}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure wired radius attribute'
        )

def configure_radius_server_dead_criteria(device, server_time, tries=1):

    """ To configure radius server dead criteria
    Args:
        device (`obj`): Device object
        server_time ('int'): time during which no response must be recieved from the server
        tries ('int',optional): Number of transmits to server without responses before marking it as dead. Defaults to 1

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring radius server dead criteria
    """
    try:
        device.configure([
            f"radius-server dead-criteria time {server_time} tries {tries}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure radius server dead criteria'
        )

def unconfigure_radius_server_dead_criteria(device, server_time, tries):

    """ To unconfigure radius server dead criteria
    Args:
        device (`obj`): Device object
        server_time ('int'): time during which no response must be recieved from the server
        tries ('int',optional): Number of transmits to server without responses before marking it as dead. Defaults to 1

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring radius server dead criteria
    """
    try:
        device.configure([
            f"no radius-server dead-criteria time {server_time} tries {tries}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure radius server dead criteria'
        )

def configure_radius_server_deadtime(device, server_time):

    """ To configure radius server deadtime
    Args:
        device (`obj`): Device object
        server_time ('int'): Time to stop using a server that doesn't respond

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring radius server deadtime
    """
    try:
        device.configure([
            f"radius-server deadtime {server_time} "
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure radius server deadtime'
        )

def unconfigure_radius_server_deadtime(device, server_time):

    """ To unconfigure radius server deadtime
    Args:
        device (`obj`): Device object
        server_time ('int'): time during which no response must be recieved from the server

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring radius server deadtime
    """
    try:
        device.configure([
            f"no radius-server deadtime {server_time}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure radius server deadtime'
        )


def configure_aaa_session_id(device, type):

    """ configure aaa session id
    Args:
        device (`obj`): Device object
        type ('str'): Type of the session ID to be configured

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring AAA session ID
    """
    try:
        device.configure([
            f"aaa session-id {type}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA session ID'
        )

def unconfigure_aaa_session_id(device, type):

    """ unconfigure aaa session id
    Args:
        device (`obj`): Device object
        type ('str'): Type of the session ID to be unconfigured

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring AAA session ID
    """
    try:
        device.configure([
            f"no aaa session-id {type}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure AAA session ID'
        )

def configure_aaa_auth_cred_download(device):

    """ configure aaa authorization credential-download default local
    Args:
        device (`obj`): Device object

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring AAA auth credential download
    """
    try:
        device.configure([
            "aaa authorization credential-download default local"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure AAA auth credential download'
        )

def unconfigure_aaa_auth_cred_download(device):

    """ unconfigure aaa authorization credential-download default local
    Args:
        device (`obj`): Device object

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring AAA auth credential download
    """
    try:
        device.configure([
            "no aaa authorization credential-download default local"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure AAA auth credential download'
        )

def configure_username_aaa_attr_list(device, username, attr_list_name):

    """ configure username <username> aaa attribute list <attr_list_name>
    Args:
        device (`obj`): Device object
        username ('str'): Username
        attr_list_name ('str'): Attribute list name

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring Username with attribute list name
    """
    try:
        device.configure([
               f"username {username} aaa attribute list {attr_list_name}"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure Username with attribute list name'
        )

def configure_aaa_attr_list(device, attr_list_name, attr_type, secure_type):

    """ configure Attribute list with type
    Args:
        device (`obj`): Device object
        attr_list_name ('str'): Attribute list name
        attr_type ('str'): Attribute type
        secure_type ('str'): Secure type

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring Attribute list with type

    """
    try:
        device.configure([
               f"aaa attribute list {attr_list_name}",
               f"attribute type {attr_type} {secure_type}"
               ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not configure Attribute list with type'
        )


def unconfigure_aaa_attr_list(device, attr_list_name):

    """ Unconfigure Attribute list with type
    Args:
        device (`obj`): Device object
        attr_list_name ('str'): Attribute list name

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring Attribute list with type

    """
    try:
        device.configure([
               f"no aaa attribute list {attr_list_name}"
               ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure Attribute list with type'
        )

def configure_aaa_local_auth(device, method=None, credential_download=None):

    """ configure aaa local authentication default authorization default
    Args:
        device (`obj`): Device object
        method ('str', optional): Method list name to be configured
        credential_download ('str or Obj', optional): Set flag to configure credential-download using the given method name

    Return:
        None

    Raise:
        SubCommandFailure: Failed configuring AAA local auth
    """
    if method is not None:
        cmd = [
            "aaa authentication dot1x {method} local".format(method=method),
            "aaa local authentication {method} authorization {method}".format(method=method),
            "aaa authorization network {method} local".format(method=method)
        ]
        if credential_download is not None: #Flag to enable or disable
            cmd.append("aaa authorization credential-download {method} local".format(method=method))
    else:
        cmd = [
            "aaa authentication dot1x default local",
            "aaa local authentication default authorization default",
            "aaa authorization network default local"
        ]

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not unconfigure aaa on device. Error:\n{e}")

def unconfigure_aaa_local_auth(device):

    """ unconfigure aaa local authentication default authorization default
    Args:
        device (`obj`): Device object

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring AAA local auth
    """
    try:
        device.configure([
            "no aaa authorization network default local",
            "no aaa local authentication default authorization default",
            "no aaa authentication dot1x default local"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure AAA local auth'
        )

def unconfigure_aaa_new_model(device):

    """ unconfigure aaa new-model
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "no aaa new-model"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure AAA new-model'
        )

def unconfigure_coa(device):

    """ unconfigure COA Configuration
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    try:
        device.configure([
            "no aaa server radius dynamic-author"
        ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not remove dynamic-author config'
        )



def enable_aaa_password_restriction(device):

    """ configure 'aaa password restriction'
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd="aaa password restriction"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure aaa password restriction:\n{e}'
        )

def disable_aaa_password_restriction(device):

    """ configure 'no aaa password restriction'
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd="no aaa password restriction"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure no aaa password restriction:\n{e}'
        )


def enable_login_password_reuse_interval(device,interval):

    """ configure 'login password-reuse-interval 5'
    Args:
        device (`obj`)  : Device object
        interval('int') : days ranging from 1 to 365.
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd = f"login password-reuse-interval {interval}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure login password-reuse-interval:\n{e}'
        )


def disable_login_password_reuse_interval(device):

    """ configure 'no login password-reuse-interval'
    Args:
        device (`obj`)  : Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd="no login password-reuse-interval"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure no login password-reuse-interval:\n{e}'
        )



def enable_aaa_authentication_login(device,auth_list,auth_db1,auth_db2=None):

    """ configure 'aaa authentication login default local tacacs+'
    Args:
        device (`obj`)   : Device object
        auth_list('str') : authentication list(default or named)
        auth_db1('str')  : database local or radius or tacacs+
        auth_db2('str')  : fall back database local or radius or tacacs+

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'aaa authentication login {auth_list} {auth_db1}'
    if auth_db2:
        cmd += f' {auth_db2}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure aaa authentication login:\n{e}'
        )


def disable_aaa_authentication_login(device,auth_list,auth_db1,auth_db2=None):

    """ configure 'no aaa authentication login default local tacacs+'
    Args:
        device (`obj`)   : Device object
        auth_list('str') : authentication list(default or named)
        auth_db1('str')  : database local or radius or tacacs+
        auth_db2('str')  : fall back database local or radius or tacacs+

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd = f'no aaa authentication login {auth_list} {auth_db1}'
    if auth_db2:
        cmd += f' {auth_db2}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure no aaa authentication login:\n{e}'
        )

def enable_radius_automate_tester_probe_on(device,server_name,user_name,vrf=None):
    """configure automate-tester username <name> probe-on vrf <vrf> under radius server
    Args:
        device (`obj`): Device object
        server_name ('str'): Radius server name
        user_name ('str'): Identity Username
        vrf('str'): vrf name
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd1=f"radius server {server_name}"
    cmd2=f"automate-tester username {user_name} probe-on"
    if vrf:
        cmd2+=f" vrf {vrf}"
    try:
        device.configure([cmd1,cmd2])
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure radius automate tester probe on:\n{e}"
        )


def configure_masked_unmasked_credentials (device,
                                  username,
                                  password,
                                  privilege=None,
                                  ccp_name=None,
                                  algorithm_type=None,
                                  masked=True,
                                  secret=True,
                                  view=None,):

    """ Configure masked or unmasked credentials with privilege,common criteria policy
        and encryption algorithm type.

    Args:
        device (`obj`):                   Device object
        username (`str`):                 username
        password (`str`):                 Password
        privilege('int',optional):        specified privilege num else None
        ccp_name (`str`, optional):       specified Common Criteria Policy else None
        algorithm_type ('str', optional): specified algorithm type else None
        masked ('bool'):                  masked secret if True else unmasked.
        secret ('bool'):                  secret if True else plain-text
        view ('str', optional):           specified CLI view else None
    Return :
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd=f"username {username}"
    if privilege :
        cmd+=f" privilege {privilege}"
    if view:
        cmd+=f" view {view}"
    if ccp_name :
        cmd+=f" common-criteria-policy {ccp_name}"
    if algorithm_type :
        cmd+=f" algorithm-type {algorithm_type}"
    if masked :
        cmd+=" masked-secret"
    elif secret :
        cmd+=f" secret {password}"
    else :
        cmd+=f" password {password}"

    masked_secret_dialog = Dialog(
        [
            Statement(
                pattern=r".*Enter secret:.*",
                action=f"sendline({password})",
                loop_continue=True,
                continue_timer=False,
            ),
            Statement(
                pattern=r".*Confirm secret:.*",
                action=f"sendline({password})",
                loop_continue=True,
                continue_timer=False,
            ),
        ]
    )

    try:
       out=device.configure(cmd,reply=masked_secret_dialog)
       if  re.search(r'[p|P]assword',out) and not(re.search(r'migrate',out)) :
           raise SubCommandFailure(out)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure credentials for user {usr}"
            "Error: {error}".format(usr=username,error=e)
        )


def configure_masked_unmasked_enable_secret_password(device,
                                  password,
                                  privilege=None,
                                  ccp_name=None,
                                  algorithm_type=None,
                                  masked=True,
                                  secret=True):

    """ Configure masked/unmasked enable password with the given encryption
    algorithm type,privilege level and common criteria policy


    Args:
        device (`obj`):                   Device object
        password (`str`):                 Password
        privilege('int',optional):        specified privilege num (0-15) else None
        ccp_name (`str`, optional):       specified Common Criteria Policy else None
        algorithm_type ('str', optional): specified algorithm type (md5/sha256/scrypt) else None
        masked ('bool'):                  masked secret if True else unmasked.
        secret ('bool'):                  secret if True else plain-text
    Return :
        None
    Raise:
        ValueError: If password is empty/non-string, privilege is not 0-15,
                    algorithm_type is not md5/sha256/scrypt, or ccp_name
                    contains invalid characters.
        SubCommandFailure: If configuration fails on the device.
    """
    # --- Input validation ---
    if not isinstance(password, str) or not password:
        raise ValueError("password must be a non-empty string")

    if privilege is not None:
        if not isinstance(privilege, int) or not (0 <= privilege <= 15):
            raise ValueError("privilege must be an integer between 0 and 15")

    _VALID_ALGORITHM_TYPES = {'md5', 'sha256', 'scrypt'}
    if algorithm_type is not None:
        if algorithm_type.lower() not in _VALID_ALGORITHM_TYPES:
            raise ValueError(
                "algorithm_type must be one of: {0}".format(
                    ', '.join(sorted(_VALID_ALGORITHM_TYPES)))
            )
        algorithm_type = algorithm_type.lower()

    # ccp_name: allow only alphanumeric, underscore, hyphen to prevent CLI injection
    if ccp_name is not None:
        if not re.match(r'^[A-Za-z0-9_-]+$', ccp_name):
            raise ValueError(
                "ccp_name contains invalid characters; "
                "only alphanumeric, underscore, and hyphen are permitted"
            )

    # --- Build command ---
    cmd = "enable"
    if ccp_name:
        cmd += " common-criteria-policy {0}".format(ccp_name)
    if algorithm_type:
        cmd += " algorithm-type {0}".format(algorithm_type)
    if masked:
        cmd += " masked-secret"
    elif secret:
        cmd += " secret"
    else:
        cmd += " password"
    if privilege is not None:
        cmd += " level {0}".format(privilege)
    if not masked:
        cmd += " {0}".format(password)

    # Use lambdas to avoid embedding the password string inside an evaluated
    # action expression, which would allow injection if the password contains
    # parentheses, quotes, or other Python-significant characters.
    masked_secret_dialog = Dialog(
        [
            Statement(
                pattern=r".*Enter secret:.*",
                action=lambda spawn, pw=password: spawn.sendline(pw),
                loop_continue=True,
                continue_timer=False,
            ),
            Statement(
                pattern=r".*Confirm secret:.*",
                action=lambda spawn, pw=password: spawn.sendline(pw),
                loop_continue=True,
                continue_timer=False,
            ),
        ]
    )

    try:
        device.configure(
            cmd,
            reply=masked_secret_dialog,
            error_pattern=[r".*%\s*[Pp]assword.*"]
        )

    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not configure enable password."
            "Error: {error}".format(error=e)
        )


def unconfigure_enable_password(device,secret=True,privilege=None):

    """Unconfigures enable password or secret

    Args:
        device (`obj`):                  Device object
        secret (`bool`):                 'secret' if True else 'password'
        privilege ('int'):               specified privilege level else None

    Return :
        None
    Raise:
        SubCommandFailure: Failed unconfiguring enable password or secret
    """
    cmd="no enable"
    if secret :
        cmd+=" secret"
    else :
        cmd+=" password"
    if privilege :
        cmd+=f" level {privilege}"

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not unconfigure enable password or secret:\n{e}'
        )

def configure_aaa_authentication_login(device,auth_list,auth_type, group_name=''):
    """ configure aaa authentication login
        Args:
            device ('obj'): Device object
            auth_list ('str'): Authentication list (default/Named authentication list)
            auth_type ('str'): Authentication type (local/none)
            group_name ('str',optional): Server-group name
            None
        Raise:
            SubCommandFailure: Failed configuring aaa authentication login
    """
    logger.info(f"Configuring aaa authentication login")

    configs=f"aaa authentication login {auth_list} {auth_type}"

    if group_name:
        configs+=f' group {group_name}'
    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa authentication login. Error:\n{e}")

def configure_aaa_authorization_exec(device,auth_list,auth_type, group_name=''):
    """ configure aaa authorization exec
        Args:
            device ('obj'): Device object
            auth_list ('str'): authorization list (default/Named authorization list)
            auth_type ('str'): authorization type (local/none)
            group_name ('str',optional): Server-group name
            None
        Raise:
            SubCommandFailure: Failed configuring aaa authorization exec
    """
    logger.debug(f"aaa authorization exec")

    configs=f"aaa authorization exec {auth_list} {auth_type}"

    if group_name:
        configs+=f' group {group_name}'
    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa authorization exec. Error:\n{e}")

def unconfigure_aaa_authorization_exec(device,auth_list):
    """ unconfigure aaa authorization exec
        Args:
            device ('obj'): Device object
            auth_list ('str'): authorization list (default/Named authorization list)
        Raise:
            SubCommandFailure: Failed configuring aaa authorization exec
    """
    logger.debug(f"no aaa authorization exec")

    configs= f"no aaa authorization exec {auth_list}"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa authorization exec. Error:\n{e}")
    

def configure_aaa_authorization_console(device):
      """configure authorization console
         Args:
           device ('obj'): Device object
           None
         Raise:
           SubCommandFailure: Failed aaa authorization console
      """
      logger.debug(f"aaa authorization console")

      configs= f"aaa authorization console"

      try:
         device.configure(configs)
      except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa authorization console. Error:\n{e}")


def unconfigure_aaa_authorization_console(device):
      """configure authorization console
         Args:
           device ('obj'): Device object
           None
         Raise:
           SubCommandFailure: Failed aaa authorization console
      """
      logger.debug(f"aaa authorization console")

      configs= f"no aaa authorization console"

      try:
         device.configure(configs)
      except SubCommandFailure as e:
         raise SubCommandFailure(f"Could not configure aaa authorization console. Error:\n{e}")
       

def configure_aaa_default_group_methods(device,server_grp,server_grp_name):
    """ configure aaa default group methods
        Args:
            device (`obj`): Device object
            server_grp (`str`): Server-group (i.e group)
            server_grp_name ('str'): Server-group name
            None
        Raise:
            SubCommandFailure: Failed configuring aaa default group methods
    """
    logger.info(f"Configuring aaa default group methods")

    configs=[
	    f"aaa authentication dot1x default {server_grp} {server_grp_name}",
		f"aaa authorization network default {server_grp} {server_grp_name}",
		f"aaa authorization network MLIST {server_grp} {server_grp_name}",
		f"aaa authorization auth-proxy default {server_grp} {server_grp_name}",
		f"aaa accounting network default start-stop {server_grp} {server_grp_name}"
	]
    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa default group methods. Error:\n{e}")

def configure_aaa_authorization_exec_default(device,auth_type,group_name=''):
    """ configure aaa authorization exec default
        Args:
            device (`obj`): Device object
            auth_type (`str`): authentication type (i.e group/local/none)
            None
        Raise:
            SubCommandFailure: Failed configuring aaa authentication login
    """
    logger.info(f"Configuring aaa authorization exec default")

    configs=f"aaa authorization exec default {auth_type}"
    if group_name:
        configs+=f' group {group_name}'
    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa authorization exec default. Error:\n{e}")

def configure_aaa_accounting_exec_default_start_stop(device,server_grp_name):
    """ configure aaa accounting exec default start-stop
        Args:
            device (`obj`): Device object
            server_grp_name ('str'): Server-group name
            None
        Raise:
            SubCommandFailure: Failed configuring aaa accounting exec default start-stop
    """
    logger.debug(f"aaa accounting exec default start-stop")

    configs= f"aaa accounting exec default start-stop group {server_grp_name}"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa accounting exec default start-stop. Error:\n{e}")

def unconfigure_aaa_accounting_exec_default_start_stop(device):
    """ unconfigure aaa accounting exec default start-stop
        Args:
            device (`obj`): Device object
            None
        Raise:
            SubCommandFailure: Failed configuring aaa accounting exec default start-stop
    """
    logger.debug(f"no aaa accounting exec default start-stop")

    configs= f"no aaa accounting exec default start-stop group"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not unconfigure aaa accounting exec default start-stop. Error:\n{e}")


def enable_ssh_on_vty(device):
      """enable ssh on vty
        Args:
           device (`obj`): Device object
           None
        Raise:
            SubCommandFailure: enable ssh on vty
      """
      logger.debug(f"enable ssh on vty")

      config_list = ["line vty 0 15","transport input ssh"]

      try:
         device.configure(config_list)
      except SubCommandFailure as e:
         raise SubCommandFailure(f"Could not enable ssh on vty\n{e}")


def disable_ssh_on_vty(device):
     """configure aaa enable ssh on vty
        Args:
           device (`obj`): Device object
           None
        Raise:
            SubCommandFailure:  disable ssh on vty
     """
     config_list = ["line vty 0 15","no transport input"]

     try:
         device.configure(config_list)
     except SubCommandFailure as e:
         raise SubCommandFailure(f"Could not disable ssh on vty\n{e}")

def configure_login_authentication_on_vty(device,authentication_list):
     """configure login authentication on vty
        Args:
          device (`obj`): Device object
          None
        Raise:
           SubCommandFailure:  configure login authentication on vty
     """

     config_list = ["line vty 0 15",f"login authentication {authentication_list}"]
     try:
         device.configure(config_list)
     except SubCommandFailure as e:
         raise SubCommandFailure(f"configure login authentication on vty")


def configure_authorization_exec_on_vty(device,authorization_list):
     """configure authorization exec on vty
        Args:
          device (`obj`): Device object
          None
        Raise:
           SubCommandFailure:  configure authorization exec on vty
     """

     config_list = ["line vty 0 15",f'authorization exec {authorization_list}']
     try:
         device.configure(config_list)
     except SubCommandFailure as e:
         raise SubCommandFailure(f"configure authorization exec on vty")


def unconfigure_login_authentication_on_vty(device):
     """unconfigure login authentication on vty
        Args:
          device (`obj`): Device object
          None
        Raise:
           SubCommandFailure:  unconfigure login authentication on vty
     """

     config_list = ["line vty 0 15","no login authentication"]
     try:
         device.configure(config_list)
     except SubCommandFailure as e:
         raise SubCommandFailure(f"configure login authentication on vty")


def unconfigure_authorization_exec_on_vty(device):
     """configure authorization exec on vty
        Args:
          device (`obj`): Device object
          None
        Raise:
           SubCommandFailure: unconfigure authorization exec on vty
     """

     config_list = ["line vty 0 15","no authorization exec"]
     try:
         device.configure(config_list)
     except SubCommandFailure as e:
         raise SubCommandFailure(f"unconfigure authorization exec on vty")


def configure_aaa_accounting_update_periodic(device,interval):
    """ configure aaa accounting update newinfo periodic
            device (`obj`): Device object
            interval (`str`): intervals in minutes
            None
        Raise:
            SubCommandFailure: Failed configuring aaa accounting update newinfo periodic
    """
    logger.info(f"Configuring aaa accounting update newinfo periodic")

    configs=f"aaa accounting update newinfo periodic {interval}"
    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa accounting update newinfo periodic. Error:\n{e}")

def configure_aaa_accounting_identity_default_start_stop(device,server_grp,server_grp_name):
    """ configure aaa accounting identity default start-stop
        Args:
            device (`obj`): Device object
            server_grp (`str`): Server-group (i.e group)
            server_grp_name ('str'): Server-group name
            None
        Raise:
            SubCommandFailure: Failed configuring aaa accounting identity default start-stop
    """
    logger.info(f"Configuring acls under ipv6 access-list")

    configs=f"aaa accounting identity default start-stop {server_grp} {server_grp_name}"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa accounting identity default start-stop. Error:\n{e}")

def configure_radius_attribute_8(device):

    """
    Configure radius-server attribute 8 include-in-access-req
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius-server attribute 8 include-in-access-req
    """
    logger.info(f"Configuring acls under ipv6 access-list")

    configs= "radius-server attribute 8 include-in-access-req"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure radius-server attribute 8 include-in-access-req . Error:\n{e}")

def configure_radius_attribute_25(device):

    """
    Configure radius-server attribute 25 access-request include
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius-server attribute 25 access-request include
    """
    logger.info(f"Configuring radius-server attribute 25 access-request include")

    configs= "radius-server attribute 25 access-request include"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure radius-server attribute 25 access-request include . Error:\n{e}")

def configure_radius_attribute_31_mac_format(device):

    """
    Configure radius-server attribute 31 mac format ietf upper-case
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius-server attribute 31 mac format ietf upper-case
    """
    logger.info(f"Configuring radius-server attribute 31 mac format ietf upper-case")

    configs= "radius-server attribute 31 mac format ietf upper-case"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure radius-server attribute 31 mac format ietf upper-case. Error:\n{e}")

def configure_radius_attribute_31_send_mac(device):

    """
    Configure radius-server attribute 31 send nas-port-detail mac-only
    Args:
        device (`obj`): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius-server attribute 31 send nas-port-detail mac-only
    """
    logger.info(f"Configuring radius-server attribute 31 send nas-port-detail mac-only")

    configs= "radius-server attribute 31 send nas-port-detail mac-only"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure radius-server attribute 31 send nas-port-detail mac-only. Error:\n{e}")




def configure_aaa_authentication_enable(device, group, group_name, group_action):

    """ configure 'aaa authentication enable default {group} {group_name} {group_action="enable"}'
    Args:
        device (`obj`)   : Device object
        group('str') : Use Server-group
        group_name('str')  : Below are the possible options
            WORD     Server-group name
            ldap     Use list of all LDAP hosts.
            radius   Use list of all Radius hosts.
            tacacs+  Use list of all Tacacs+ hosts.

        group_action('str')  : Below are the possible options
            cache    Use Cached-group
            enable   Use enable password for authentication.
            line     Use line password for authentication.
            none     NO authentication.
            radius   Use RADIUS authentication.
            tacacs+  Use TACACS+ authentication.
            <cr>     <cr>

            Example:
            code: uut.api.configure_aaa_authentication_enable(group="group", group_name="DATANET", group_action="enable")
            Output: aaa authentication enable default group DATANET enable

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'aaa authentication enable default {group} {group_name} {group_action}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure aaa authentication enable:\n{e}'
        )

def configure_aaa_authentication_enable_none(device):

    """ configure 'aaa authentication enable default none'
    Args:
        device (`obj`)   : Device object

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'aaa authentication enable default none'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure aaa authentication enable:\n{e}'
        )

        

def unconfigure_aaa_authentication_enable(device):

    """ unconfigure 'aaa authentication enable default'
    Args:
        device (`obj`)   : Device object
    Example:
        code: uut.api.unconfigure_aaa_authentication_enable()
        Output: aaa authentication enable default group DATANET enable

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'no aaa authentication enable default'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not unconfigure aaa authentication enable:\n{e}'
        )

def configure_aaa_authorization_commands(device, level, level_name, level_action, group_name=None):

    """ configure 'aaa authorization commands {level=15} {level_name="default"} {level_action="none"}'
    Args:
        device (`obj`)   : Device object
        level('str') : <0-15> Enable level
        level_name('str')  : Below are the possible options
            WORD     Named authorization list (max 255 characters, longer will be rejected).
            default  The default authorization list

        level_action('str')  : Below are the possible options
            cache             Use Cached-group
            if-authenticated  Succeed if user has authenticated.
            local             Use local database.
            none              No authorization (always succeeds).
            radius            Use RADIUS data for authorization
            tacacs+           Use TACACS+.

        group_name('str): Group name
            Example:
            code: uut.api.configure_aaa_authorization_commands(level="15", level_name="test", level_action="local")
            Output: aaa authorization commands 15 test local
            code: uut.api.configure_aaa_authorization_commands(level="15", level_name="default", group_name="Test", level_action="if-authenticated")
            Output: aaa authorization commands 15 default group Test if-authenticated
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'aaa authorization commands {level} {level_name} {level_action}'
    if group_name:
        cmd = f'aaa authorization commands {level} {level_name} group {group_name} {level_action}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure aaa authorization commands:\n{e}'
        )
def unconfigure_aaa_authorization_commands(device, level,level_name="", level_action="", group_name=None):

    """ unconfigure 'aaa authorization commands {level=15} {level_name="default"} {level_action="none"}'
    Args:
        device (`obj`)   : Device object
        level('str') : <0-15> Enable level
        level_name('str')  : Below are the possible options
            WORD     Named authorization list (max 255 characters, longer will be rejected).
            default  The default authorization list

        level_action('str')  : Below are the possible options
            cache             Use Cached-group
            if-authenticated  Succeed if user has authenticated.
            local             Use local database.
            none              No authorization (always succeeds).
            radius            Use RADIUS data for authorization
            tacacs+           Use TACACS+.

            Example:
            code: uut.api.unconfigure_aaa_authorization_commands(level="15", level_name="test", level_action="local")
            Output: no aaa authorization commands 15 test local
            code: uut.api.unconfigure_aaa_authorization_commands(level="15", level_name="default", group_name="Test", level_action="if-authenticated")
            Output: no aaa authorization commands 15 default group Test if-authenticated
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'no aaa authorization commands {level} {level_name} {level_action}'
    if group_name:
        cmd = f'no aaa authorization commands {level} {level_name} group {group_name} {level_action}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not unconfigure aaa authorization commands:\n{e}'
        )


def configure_aaa_accounting_commands(device, accounting_level, accounting_name, accounting_action, group,group_name=None):

    """ configure 'aaa accounting commands {level=15} {level_name="default"} {level_action="none"}'
    Args:
        device (`obj`)   : Device object
        accounting_level('str') : <0-15> Enable level
        accounting_name('str')  : Below are the possible options
            WORD     Named Accounting list (max 255 characters, longer will be rejected).
            default  The default accounting list.
        accounting_action('str')  : Below are the possible options
            none        No accounting.
            start-stop  Record start and stop without waiting
            stop-only   Record stop when service terminates.
            wait-start  Same as start-stop but wait for start-record commit.
            <cr>        <cr>
        group ('str')  : Below are the possible options
            broadcast  Use Broadcast for Accounting
            group      Use Server-group
            logger     Use system logger for Accounting
            tacacs+    Use TACACS+.
        group_name ('str')  :  Server-group name
            Example:
            code: uut.api.configure_aaa_accounting_commands(accounting_level="15",accounting_name="test",accounting_action="none")
            Output: aaa accounting commands 15 test none
            code: uut.api.configure_aaa_accounting_commands(accounting_level="1",accounting_name="default",accounting_action="start-stop",group="broadcast",group_name="DATANET")
            Output: aaa accounting commands 1 default start-stop group DATANET

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'aaa accounting commands {accounting_level} {accounting_name} {accounting_action}'
    if accounting_action != "none" and group_name:
        if group == "broadcast" or group == "tacacs+":
            cmd = f'aaa accounting commands {accounting_level} {accounting_name} {accounting_action} {group} group {group_name}'
        elif group == "group":
            cmd = f'aaa accounting commands {accounting_level} {accounting_name} {accounting_action} {group} {group_name}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not configure aaa accounting commands:\n{e}'
        )


def unconfigure_aaa_accounting_commands(device,accounting_level,accounting_name="",accounting_action="",group="",group_name=None):

    """ configure 'aaa accounting commands {level=15} {level_name="default"} {level_action="none"}'
    Args:
        device (`obj`)   : Device object
        accounting_level('str') : <0-15> Enable level
        accounting_name('str')  : Below are the possible options
            WORD     Named Accounting list (max 255 characters, longer will be rejected).
            default  The default accounting list.
        accounting_action('str')  : Below are the possible options
            none        No accounting.
            start-stop  Record start and stop without waiting
            stop-only   Record stop when service terminates.
            wait-start  Same as start-stop but wait for start-record commit.
            <cr>        <cr>
        group ('str')  : Below are the possible options
            broadcast  Use Broadcast for Accounting
            group      Use Server-group
            logger     Use system logger for Accounting
            tacacs+    Use TACACS+.
        group_name ('str')  :  Server-group name
            Example:
            code: uut.api.configure_aaa_accounting_commands(accounting_level="15",accounting_name="test",accounting_action="none")
            Output: aaa accounting commands 15 test none
            code: uut.api.configure_aaa_accounting_commands(accounting_level="1",accounting_name="default",accounting_action="start-stop",group="broadcast",group_name="DATANET")
            Output: aaa accounting commands 1 default start-stop group DATANET

    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """

    cmd = f'no aaa accounting commands {accounting_level} {accounting_name} {accounting_action}'
    if accounting_action != "none" and group_name:
        if group == "broadcast" or group == "tacacs+":
            cmd = f'no aaa accounting commands {accounting_level} {accounting_name} {accounting_action} {group} group {group_name}'
        elif group == "group":
            cmd = f'no aaa accounting commands {accounting_level} {accounting_name} {accounting_action} {group} {group_name}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could not unconfigure aaa accounting commands:\n{e}'
        )

def unconfigure_tacacs_server(device, server):
    """ unconfigure tacacs server
        Args:
            device ('obj'): Device object
            server('str'): Name for the tacacs server
        Returns:
            None
        Raises:
            SubCommandFailure: Failed configuring tacacs server
    """

    cmd = f'no tacacs server {server}'

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could remove tacacs server :\n{e}'
        )
def unconfigure_tacacs_group(device, server_group):
    """  Unconfigure aaa tacacs server group
        Args:
            device ('obj'): Device object
            server_group('str'): Name for the tacacs group
        Returns:
            None
        Raises:
            SubCommandFailure: Failed configuring tacacs server
    """

    cmd = f'no aaa group server tacacs {server_group}'

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f'Could remove tacacs group server:\n{e}'
        )

def configure_aaa_authorization_network(device, server_grp, server_grp_name):
    """ configure aaa authorization network group methods
        Args:
            device ('obj'): Device object
            server_grp ('str'): Server-group (i.e group)
            server_grp_name ('str'): Server-group name
            None
        Raise:
            SubCommandFailure: Failed configuring aaa authorization network
    """
    logger.info(f"Configuring aaa authorization network group")

    configs= f"aaa authorization network {server_grp} group {server_grp_name}"

    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa authorization group methods. Error:\n{e}")

def configure_dscp_global(device, auth=None, acct=None):
    """ Configure radius dscp values globally
        Args:
            device ('obj'): Device object
            auth ('str', optional): Authentication value (Optional value)
            acct ('str', optional): Accounting value (Optional value)
        Return:
            None
        Raise:
            SubCommandFailure: Failed configuring aaa radius dscp.
    """
    config_list = []
    if auth :
        config_list.append('radius-server dscp auth {auth}'.format(auth=auth))
    if acct :
        config_list.append('radius-server dscp acct {acct}'.format(acct=acct))

    logger.info(f"Configuring dscp global")

    try:
        device.configure(config_list)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure dscp authentication {auth} and accounting {acct}. Error:\n {e}"
        )

def unconfigure_dscp_global(device, auth=None, acct=None):
    """ Unconfigure radius dscp values globally
        Args:
            device ('obj'): Device object
            auth ('str', optional): Authentication value (Optional value)
            acct ('str', optional): Accounting value (Optional value)
        Return:
            None
        Raise:
            SubCommandFailure: Failed unconfiguring aaa radius dscp
    """
    config_list = []
    if auth :
        config_list.append('no radius-server dscp auth {auth}'.format(auth=auth))
    if acct :
        config_list.append('no radius-server dscp acct {acct}'.format(acct=acct))

    logger.info(f"Unconfiguring dscp global")

    try:
        device.configure(config_list)

    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure dscp authentication {auth} and accounting {acct}. Error:\n {e}"
        )
def configure_aaa_accounting_exec_default_start_stop_group(device, server_grp):
    """ configure aaa accounting exec default start-stop group
        Args:
            device ('obj'): Device object
            server_grp ('str'): Server-group name
        Raise:
            SubCommandFailure: Failed configuring aaa accounting exec default start-stop group
    """

    cmd=f'aaa accounting exec default start-stop group {server_grp}'

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa accounting exec default start-stop group. Error:\n{e}")

def unconfigure_aaa_accounting_exec_default_start_stop_group(device, server_grp):
    """ unconfigure aaa accounting exec default start-stop group
        Args:
            device ('obj'): Device object
            server_grp ('str'): Server-group name
        Raise:
            SubCommandFailure: Failed unconfiguring aaa accounting exec default start-stop group
    """

    cmd=f'no aaa accounting exec default start-stop group {server_grp}'

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not unconfigure aaa accounting exec default start-stop group. Error:\n{e}")

def unconfigure_dscp_radius_server(device, server_name, dscp_auth=None, dscp_acct=None):
    """ Unconfigure Radius Server DSCP Configuration
    Args:
        device ('obj'): Device object
        server_name ('str'): Radius server name
        dscp_auth (<1-63>, optional): Radius DSCP (Differentiated Services Code Point) marking value for Authentication (Default is None)
        dscp_acct (<1-63>, optional): Radius DSCP (Differentiated Services Code Point) marking value for Accounting (Default is None)
    Return:
        None
    Raise:
        ValueError: If input parameters contain invalid values
        SubCommandFailure: Failed unconfiguring radius server dscp configuration
    """
    if not re.match(r'^[\w\-\.]+$', server_name):
        raise ValueError("Invalid characters in server_name")
    if dscp_auth is not None:
        if not str(dscp_auth).isdigit() or not (1 <= int(dscp_auth) <= 63):
            raise ValueError("dscp_auth must be an integer between 1 and 63")
    if dscp_acct is not None:
        if not str(dscp_acct).isdigit() or not (1 <= int(dscp_acct) <= 63):
            raise ValueError("dscp_acct must be an integer between 1 and 63")

    config = [f'radius server {server_name}']
    if dscp_auth:
        config.append(f'no dscp auth {dscp_auth}')
    if dscp_acct:
        config.append(f'no dscp acct {dscp_acct}')
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed to unconfigure DSCP Authentication {dscp_auth} and Accouting {dscp_acct} in Radius Server {server_name} configuration. Error:\n{e}')

def unconfigure_dscp_radius_server_group(device, server_group, dscp_auth=None, dscp_acct=None):
    """ Unconfigure AAA Radius Server Group DSCP Configuration
    Args:
        device ('obj'): Device object
        server_group ('str'): AAA Radius Server Group name
        dscp_auth (<1-63>, optional): Radius DSCP (Differentiated Services Code Point) marking value for Authentication (Default is None)
        dscp_acct (<1-63>, optional): Radius DSCP (Differentiated Services Code Point) marking value for Accounting (Default is None)
    Return:
        None
    Raise:
        ValueError: If input parameters contain invalid values
        SubCommandFailure: Failed unconfiguring aaa radius server group dscp configuration
    """
    if not re.match(r'^[\w\-\.]+$', server_group):
        raise ValueError("Invalid characters in server_group")
    if dscp_auth is not None:
        if not str(dscp_auth).isdigit() or not (1 <= int(dscp_auth) <= 63):
            raise ValueError("dscp_auth must be an integer between 1 and 63")
    if dscp_acct is not None:
        if not str(dscp_acct).isdigit() or not (1 <= int(dscp_acct) <= 63):
            raise ValueError("dscp_acct must be an integer between 1 and 63")

    config = [f'aaa group server radius {server_group}']
    if dscp_auth:
        config.append(f'no dscp auth {dscp_auth}')
    if dscp_acct:
        config.append(f'no dscp acct {dscp_acct}')
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed to unconfigure DSCP Authentication {dscp_auth} and Accouting {dscp_acct} in AAA Radius Server Group {server_group} configuration. Error:\n{e}')


def configure_disable_config_key_encryption(device):
    """
        removes aes password encryption
        Args:
            device ('obj'): Device object
        Returns:
            None
        Raises:
            SubCommandError
    """
    dialog = Dialog(
        [
            Statement(
                pattern=r".*Continue\s*with\s*master\s*key\s*deletion.*",
                action="sendline(yes)",
                loop_continue=True,
                continue_timer=False,
            )
        ]
    )
    try:
        device.configure("no key config-key password-encrypt", reply=dialog)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Could not remove config-key password encryption on {device}.\nError: {e}".format(
                device=device.name, e=str(e))
        )

def config_access_session_auth_attr_filter_spec_include_list(device, filter_list_name):

    """ access-session authentication attr filter-spec include list with
    Args:
        device (`obj`): Device object
        filter_list_nam ('str'): Attribute filter-list name

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring Attribute list with type

    """
    try:
        device.configure([
               f"access-session authentication attributes filter-spec include list {filter_list_name}"
               ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure Attribute list with type'
        )

def unconfig_access_session_auth_attr_filter_spec_include_list(device, filter_list_name):

    """ access-session authentication attr filter-spec include list with
    Args:
        device (`obj`): Device object
        filter_list_nam ('str'): Attribute filter-list name

    Return:
        None

    Raise:
        SubCommandFailure: Failed unconfiguring Attribute list with type

    """
    try:
        device.configure([
               f"no access-session authentication attributes filter-spec include list {filter_list_name}"
               ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure Attribute list with type'
        )


def configure_radius_server_source_ports_extended(device):
    """ configure radius-server source-ports extended
    Args:
        device ('obj'): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius-server source-ports extended
    """
    configs=['radius-server source-ports extended']
    try:
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not configure radius-server source-ports extended. Error:\n{e}')

def config_access_session_accnt_attr_filter_spec_include_list(device, filter_list_name):

    """ access-session accounting attr filter-spec include list with
    Args:
        device (`obj`): Device object
        filter_list_nam ('str'): Attribute filter-list name
    Return:
        None
    Raise:
        SubCommandFailure: Failed unconfiguring Attribute list with type
    """
    try:
        device.configure([
               f"access-session accounting attributes filter-spec include list {filter_list_name}"
               ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure Attribute list with type'
        )

def unconfig_access_session_accnt_attr_filter_spec_include_list(device, filter_list_name):

    """ access-session accounting attr filter-spec include list with
    Args:
        device (`obj`): Device object
        filter_list_nam ('str'): Attribute filter-list name
    Return:
        None
    Raise:
        SubCommandFailure: Failed unconfiguring Attribute list with type
    """
    try:
        device.configure([
               f"no access-session accounting attributes filter-spec include list {filter_list_name}"
               ])
    except SubCommandFailure:
        raise SubCommandFailure(
            'Could not unconfigure Attribute list with type'
        )


def configure_access_session_attr_filter_list(device, filter_list_name, vlan_id=None, cdp=None,
                                        dhcp=None, lldp=None, dhcpv6=None, http=None):
    """ Configure access-session filter list
    Args:
        device ('obj'): device to use
        filter_list_name ('str'): Filter list name.
        vlan-id ('str', optional):  Default is None.
        cdp ('int', optional):  Default is None.
        dhcp ('str', optional):  Default is None.
        lldp ('str', optional):  Default is None.
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to configure access session filter list
    """

    cmd = [f'access-session attributes filter-list list {filter_list_name}']
    if vlan_id:
        cmd.append(f'{vlan_id}')
    if cdp:
        cmd.append(f'{cdp}')
    if dhcp:
        cmd.append(f'{dhcp}')
    if lldp:
        cmd.append(f'{lldp}')
    if dhcpv6:
        cmd.append(f'{dhcpv6}')
    if http:
        cmd.append(f'{http}')
    try:
        device.configure(cmd)

    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure device sensor filter list. Error:\n{e}")

def unconfigure_access_session_attr_filter_list(device, filter_list_name):
    """ Unconfigure access-session filter list
    Args:
        device ('obj'): device to use
        filter_list_name ('str'): Filter list name.
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to configure access session filter list
    """

    cmd = [f'no access-session attributes filter-list list {filter_list_name}']

    try:
        device.configure(cmd)

    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure device sensor filter list. Error:\n{e}")

def unconfigure_access_session_attr_filter_list_protocol(device, filter_list_name, vlan_id=None, cdp=None,
                                        dhcp=None, lldp=None, dhcpv6=None, http=None):
    """ Configure access-session filter list
    Args:
        device ('obj'): device to use
        filter_list_name ('str'): Filter list name.
        vlan-id ('str', optional):  Default is None.
        cdp ('int', optional):  Default is None.
        dhcp ('str', optional):  Default is None.
        lldp ('str', optional):  Default is None.
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to configure access session filter list
    """

    cmd = [f'access-session attributes filter-list list {filter_list_name}']
    if vlan_id:
        cmd.append(f'no {vlan_id}')
    if cdp:
        cmd.append(f'no {cdp}')
    if dhcp:
        cmd.append(f'no {dhcp}')
    if lldp:
        cmd.append(f'no {lldp}')
    if dhcpv6:
        cmd.append(f'no {dhcpv6}')
    if http:
        cmd.append(f'no {http}')
    try:
        device.configure(cmd)

    except SubCommandFailure as e:
        raise SubCommandFailure(f"Failed to configure device sensor filter list. Error:\n{e}")

def configure_aaa_accounting_update(device, action_type, periodic_interval):
    """configure aaa accounting update periodic
    Args:
        device (`obj`): Device object
        action_type('str'): newinfo   Only send accounting update records when we have new acct info.
                            periodic  Send accounting update records at regular intervals.
	    periodic_interval('str'): <1-71582>  Periodic intervals to send accounting update records(in minutes)
    Returns:
        None
    Raise:
        SubCommandFailure: Failed configure aaa accounting update periodic
    """
    config =f"aaa accounting update {action_type} {periodic_interval}"
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not configure aaa accounting update periodic. Error:\n{e}")

def unconfigure_aaa_accounting_update(device, action_type, periodic_interval):
    """Unconfigure aaa accounting update periodic
    Args:
        device (`obj`): Device object
        action_type('str'): newinfo   Only send accounting update records when we have new acct info.
                            periodic  Send accounting update records at regular intervals.
	    periodic_interval('str'): <1-71582>  Periodic intervals to send accounting update records(in minutes)
    Returns:
        None
    Raise:
        SubCommandFailure: Failed unconfigure aaa accounting update periodic
    """
    config =f"no aaa accounting update {action_type} {periodic_interval}"
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not unconfigure aaa accounting update periodic. Error:\n{e}")

def unconfigure_aaa_accounting_identity_default_start_stop(device,server_grp,server_grp_name):
    """Unconfigure aaa accounting identity default start-stop
    Args:
        device (`obj`): Device object
        server_grp (`str`): Server-group (i.e group)
        server_grp_name ('str'): Server-group name
    Returns:
        None
    Raise:
        SubCommandFailure: Failed unconfiguring aaa accounting identity default start-stop
    """
    config = f"no aaa accounting identity default start-stop {server_grp} {server_grp_name}"
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"Could not unconfigure aaa accounting identity default start-stop. Error:\n{e}")


def configure_aaa_accounting_update_periodic_interval(device, interval):
    """Configure aaa accounting update periodic {interval}
    Args:
        device ('obj'): Device object
        interval('int'): <1-71582>  Periodic intervals
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring aaa accounting update periodic
    """
    cmd= f'aaa accounting update periodic {interval}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not configure aaa accounting update periodic {interval}. Error:\n{e}')


def unconfigure_aaa_accounting_update_periodic_interval(device, interval):
    """Unconfigure aaa accounting update periodic {interval}
    Args:
        device ('obj'): Device object
        interval('int'): <1-71582>  Periodic intervals
    Return:
        None
    Raise:
        SubCommandFailure: Failed unconfiguring aaa accounting update periodic
    """
    cmd= f'no aaa accounting update periodic {interval}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Could not unconfigure aaa accounting update periodic {interval}. Error:\n{e}')


def configure_aaa_accounting_network_default_start_stop_group(device , server_group_name):
    '''api for aaa accounting network default start-stop group <NAME>

    Args:
        device ('obj') : Device object
        server_group_name ('str') : Server-group name [Command accounting supports only tacacs group]
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa accounting network default start-stop group <NAME>
    '''

    cmd = f"aaa accounting network default start-stop group {server_group_name}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa accounting network default start-stop group {server_group_name}")

def unconfigure_aaa_accounting_network_default_group(device, group_name):
    '''api for no aaa accounting network default group <group_name>

    Args:
        device ('obj') : Device object
        group_name ('str') : Group name required to unconfigure
    Return:
        None
    Raise:
        SubCommandFailure: failed to unconfigure aaa accounting network default group <group_name>
    '''

    cmd = f"no aaa accounting network default group {group_name}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to unconfigure aaa accounting network default group {group_name}")

def unconfigure_aaa_accounting_network_default_start_stop_group(device , server_group_name):
    '''api for no aaa accounting network default start-stop group <NAME>

    Args:
        device ('obj') : Device object
        server_group_name ('str') : Server-group name [Command accounting supports only tacacs group]
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa accounting network default start-stop group <NAME>
    '''

    cmd = f"no aaa accounting network default start-stop group {server_group_name}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to unconfigure aaa accounting network default start-stop group {server_group_name}")

def configure_aaa_accounting_identity_default_start_stop_group(device , server_group_name):
    '''api for aaa accounting identity default start-stop group<NAME>

    Args:
        device ('obj') : Device object
        server_group_name ('str') : Server-group name [Command accounting supports only tacacs group]
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa accounting identity default start-stop group<NAME>
    '''
    cmd = f"aaa accounting identity default start-stop group {server_group_name}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa accounting identity default start-stop group {server_group_name}")


def unconfigure_mab_on_switchport_mode_access_interface(device , interface):
    '''api for configuring no mab on switchport mode access interface

    Args:
        device ('obj') : Device object
        interface ('str') : switchport mode access interface name
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure no mab on switchport mode access interface
    '''

    cmd = [f"interface {interface}" , "no mab"]

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to unconfigure mab on switchport mode access {interface}")

def configure_mab_eap_on_switchport_mode_access_interface(device , interface):
    '''api for configuring mab eap on switchport mode access interface

    Args:
        device ('obj') : Device object
        interface ('str') : switchport mode access interface name
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure mab eap on switchport mode access interface
    '''
    cmd = [f"interface {interface}" , "mab eap"]

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure mab eap on switchport mode access interface {interface}")

def configure_aaa_authentication_login_default_group_local(device, group_name):
    '''api for configuring aaa authentication login default group <group_name> local

    Args:
        device ('obj') : Device object
        group_name ('str') : Group name required to configure
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa authentication login default group <group_name> local
    '''
    cmd = f"aaa authentication login default group {group_name} local"

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa authentication login default group {group_name} local")

def configure_aaa_authentication_ppp_default_group(device, group_name):
    '''api for configuring aaa authentication ppp default group <group_name>

    Args:
        device ('obj') : Device object
        group_name ('str') : Group name required to configure
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa authentication ppp default group <group_name>
    '''
    cmd = f"aaa authentication ppp default group {group_name}"

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa authentication ppp default group {group_name}")

def configure_aaa_authentication_enable_default_group_enable(device, group_name):
    '''api for configuring aaa authentication enable default group <group_name> enable

    Args:
        device ('obj') : Device object
        group_name ('str') : Group name required to configure
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa authentication enable default group <group_name> enable
    '''
    cmd = f"aaa authentication enable default group {group_name} enable"

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa authentication enable default group {group_name} enable")

def configure_aaa_authorization_exec_default_group_if_authenticated(device, group_name):
    '''api for configuring aaa authorization exec default group <group_name> if-authenticated

    Args:
        device ('obj') : Device object
        group_name ('str') : Group name required to configure
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa authorization exec default group <group_name> if-authenticated
    '''
    cmd = f"aaa authorization exec default group {group_name} if-authenticated"

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa authorization exec default group {group_name} if-authenticated")

def configure_aaa_authorization_network_default_group(device, group_name):
    '''api for configuring aaa authorization network default group <group_name>

    Args:
        device ('obj') : Device object
        group_name ('str') : Group name required to configure
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa network default group <group_name>
    '''
    cmd = f"aaa authorization network default group {group_name}"

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa authorization network default group {group_name}")

def configure_radius_attribute_policy_name_globally(device, word, request):
    """configure radius attribute policy-name globally {word, request}
       example:
        radius-server attribute policy-name Global_ACCESS_REQUEST_ISE_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-access-req
        radius-server attribute policy-name Global_ACCOUNT_REQUEST_ISE_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-accounting-req
    Args:
        device ('obj'): Device object
        word ('str'):  String to be configured.
        request ('str'):  Values can be 'access' or 'accounting'
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius attribute attribute policy-name globally
    """
    cmd = f"radius-server attribute policy-name {word} include-in-{request}-req"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed configuring radius attribute attribute policy-name globally {word}. Error:\n{e}')


def unconfigure_radius_attribute_policy_name_globally(device, word, request):
    """unconfigure radius attribute policy-name globally {word, request}
       example:
        no radius-server attribute policy-name Global_ACCESS_REQUEST_ISE_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-access-req
        no radius-server attribute policy-name Global_ACCOUNT_REQUEST_ISE_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-accounting-req
    Args:
        device ('obj'): Device object
        word ('str'):  String to be configured.
        request ('str'):  Values can be 'access' or 'accounting'
    Return:
        None
    Raise:
        SubCommandFailure: Failed unconfiguring radius attribute attribute policy-name globally
    """
    cmd = f"no radius-server attribute policy-name {word} include-in-{request}-req"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed unconfiguring radius attribute attribute policy-name globally {word}. Error:\n{e}')


def configure_radius_attribute_policy_name_under_server(device, server_name, word, request):
    """configure radius attribute policy-name under radius server {server_name, word, request}
       example:
        !
        radius server ISE
        attribute policy-name RADSER_ACCESS_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-access-req
        attribute policy-name RADSER_ACCOUN_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-accounting-req
        !

    Args:
        device ('obj'): Device object
        server_name ('str'): Radius server name
        word ('str'):  String to be configured.
        request ('str'):  Values can be 'access' or 'accounting'
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius attribute policy-name under radius server
    """
    cmd = [f'radius server {server_name}', f"attribute policy-name {word} include-in-{request}-req"]
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed configuring radius attribute policy-name under radius server {word}. Error:\n{e}')

def unconfigure_radius_attribute_policy_name_under_server(device, server_name, word, request):
    """unconfigure radius attribute policy-name under radius server {server_name, word, request}
       example:
        !
        radius server ISE
        no attribute policy-name RADSER_ACCESS_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-access-req
        no attribute policy-name RADSER_ACCOUN_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-accounting-req
        !

    Args:
        device ('obj'): Device object
        server_name ('str'): Radius server name
        word ('str'):  String to be configured.
        request ('str'):  Values can be 'access' or 'accounting'
    Return:
        None
    Raise:
        ValueError: If input parameters contain invalid values
        SubCommandFailure: Failed unconfiguring radius attribute policy-name under radius server
    """
    safe_pattern = re.compile(r'^[\w\-\.\:]+$')
    if not safe_pattern.match(server_name):
        raise ValueError("Invalid characters in server_name")
    if not safe_pattern.match(word):
        raise ValueError("Invalid characters in word")
    if request not in ('access', 'accounting'):
        raise ValueError("request must be 'access' or 'accounting'")

    cmd = [f'radius server {server_name}', f'no attribute policy-name {word} include-in-{request}-req']
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed unconfiguring radius attribute policy-name under radius server {word}. Error:\n{e}')

def configure_radius_attribute_policy_name_under_servergroup(device, server_group, word, request):
    """configure radius attribute policy-name under radius server group {server_group, word, request}
       example:
        !
        aaa group server radius ISEGRP
        attribute policy-name RADSER_ACCESS_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-access-req
        attribute policy-name RADSER_ACCOUN_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-accounting-req
        !
    Args:
        device ('obj'): Device object
        server_group ('str'): Radius server group name
        word ('str'):  String to be configured.
        request ('str'):  Values can be 'access' or 'accounting'
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring radius attribute policy-name under radius server group
    """
    cmd = [f'aaa group server radius {server_group}', f'attribute policy-name {word} include-in-{request}-req']
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed configuring radius attribute policy-name under radius server group {word}. Error:\n{e}')

def unconfigure_radius_attribute_policy_name_under_servergroup(device, server_group, word, request):
    """unconfigure radius attribute policy-name under radius server group {server_group, word, request}
       example:
        !
        aaa group server radius ISEGRP
        no attribute policy-name RADSER_ACCESS_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-access-req
        no attribute policy-name RADSER_ACCOUN_REQUEST_ISE2_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 include-in-accounting-req
        !
    Args:
        device ('obj'): Device object
        server_group ('str'): Radius server group name
        word ('str'):  String to be configured.
        request ('str'):  Values can be 'access' or 'accounting'.
    Return:
        None
    Raise:
        ValueError: If input parameters contain invalid values
        SubCommandFailure: Failed unconfiguring radius attribute policy-name under radius server group
    """
    safe_pattern = re.compile(r'^[\w\-\.\:]+$')
    if not safe_pattern.match(server_group):
        raise ValueError("Invalid characters in server_group")
    if not safe_pattern.match(word):
        raise ValueError("Invalid characters in word")
    if request not in ('access', 'accounting'):
        raise ValueError("request must be 'access' or 'accounting'")

    cmd = [f'aaa group server radius {server_group}', f'no attribute policy-name {word} include-in-{request}-req']
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed unconfiguring radius attribute policy-name under radius server group {word}. Error:\n{e}')

def unconfigure_aaa_accounting_dot1x_default_start_stop_group(device , server_group_name):
    '''api for no aaa accounting dot1x default start-stop group <NAME>

    Args:
        device ('obj') : Device object
        server_group_name ('str') : Server-group name [Command accounting supports only tacacs group]
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa accounting dot1x default start-stop group <NAME>
    '''

    cmd = f"no aaa accounting dot1x default start-stop group {server_group_name}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to unconfigure aaa accounting dot1x default start-stop group {server_group_name}")

def configure_aaa_authorization_config_commands(device):
    """
    configure aaa authorization config-commands
    Args:
        device ('obj'): Device object
    Return:
        None
    Raise:
        SubCommandFailure: Failed to configure aaa authorization config-commands
    """
    cmd = 'aaa authorization config-commands'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed to configure aaa authorization config-commands. Error: \n{e}')

def configure_aaa_accounting_connection_default_start_stop_group_tacacs_group(device, server_group_name):
    """
    Configure aaa accounting connection default start-stop group tacacs+ group <server_group_name>
    Args:
        device ('obj'): Device object
        server_group_name ('str'): Name of server group
    Return:
        None
    Raise:
        SubCommandFailure: Failed to configure aaa accounting connection default start-stop group tacacs+ group <server_group_name>
    """
    cmd = f'aaa accounting connection default start-stop group tacacs+ group {server_group_name}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed to configure aaa accounting connection default start-stop group tacacs+ group {server_group_name}. Error:\n{e}')

def configure_aaa_accounting_system_default_start_stop_group_tacacs_group(device, server_group_name):
    """
    Configure aaa accounting system default start-stop group tacacs+ group <server_group_name>
    Args:
        device ('obj'): Device object
        server_group_name ('str'): Name of server group
    Return:
        None
    Raise:
        SubCommandFailure: Failed to configure aaa accounting system default start-stop group tacacs+ group <server_group_name>
    """
    cmd = f'aaa accounting system default start-stop group tacacs+ group {server_group_name}'
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f'Failed to configure aaa accounting system default start-stop group tacacs+ group {server_group_name}. Error:\n{e}')

def configure_eap_fast_method_profile(device, profile_name):
    """ Configure eap fast method profile
        Args:
            device ('obj'): Device object
            profile_name ('str'): Profile name
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    config = f"eap method fast profile {profile_name}"
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure eap fast method profile. Error:\n{e}"
        )

def unconfigure_eap_fast_method_profile(device, profile_name):
    """ Unconfigure eap fast method profile
        Args:
            device ('obj'): Device object
            profile_name ('str'): Profile name
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    config = f"no eap method fast profile {profile_name}"
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not unconfigure eap fast method profile. Error:\n{e}"
        )

def configure_eap_fast_method_password(device, profile_name, local_key=None, local_key_type=None,
                                        pac_passwd=None, pac_passwd_type=None):
    """ Configure eap fast method password
        Args:
            device ('obj'): Device object
            local_key ('str', optional): Local key password
            local_key_type ('str', optional): Type of local key password. Accepted values are 'ENCRYPTED', 'UNENCRYPTED', '7', '0'
            pac_passwd ('str', optional): PAC password
            pac_passwd_type ('str', optional): Type of PAC password. Accepted values are 'ENCRYPTED', 'UNENCRYPTED', '7', '0'
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    config = []
    config.append(f"eap method fast profile {profile_name}")
    if local_key:
        if local_key_type:
            config.append(f"local-key {local_key_type} {local_key}")
        else:
            config.append(f"local-key {local_key}")
    if pac_passwd:
        if pac_passwd_type:
            config.append(f"pac-password {pac_passwd_type} {pac_passwd}")
        else:
            config.append(f"pac-password {pac_passwd}")
    
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure eap fast method password. Error:\n{e}"
        )

def unconfigure_eap_fast_method_password(device, profile_name, local_key=None, local_key_type=None,
                                        pac_passwd=None, pac_passwd_type=None):
    """ Unconfigure eap fast method password
        Args:
            device ('obj'): Device object
            local_key ('str', optional): Local key password
            local_key_type ('str', optional): Type of local key password. Accepted values are 'ENCRYPTED', 'UNENCRYPTED', '7', '0'
            pac_passwd ('str', optional): PAC password
            pac_passwd_type ('str', optional): Type of PAC password. Accepted values are 'ENCRYPTED', 'UNENCRYPTED', '7', '0'
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    config = []
    config.append(f"eap method fast profile {profile_name}")
    if local_key:
        if local_key_type:
            config.append(f"no local-key {local_key_type} {local_key}")
        else:
            config.append(f"no local-key {local_key}")
    if pac_passwd:
        if pac_passwd_type:
            config.append(f"no pac-password {pac_passwd_type} {pac_passwd}")
        else:
            config.append(f"no pac-password {pac_passwd}")
    
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not unconfigure eap fast method password. Error:\n{e}"
        )

def configure_mab_request_attribute_2_passwd(device, password, password_type=None):
    """ Configure mab request attribute 2 password
        Args:
            device ('obj'): Device object
            password ('str'): Password
            password_type ('str', optional): Type of password. Accepted values are 'ENCRYPTED', 'UNENCRYPTED', '7', '0'
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    if password_type:
        config = f"mab request format attribute 2 {password_type} {password}"
    else:
        config = f"mab request format attribute 2 {password}"
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure mab request attribute 2 password. Error:\n{e}"
        )

def unconfigure_mab_request_attribute_2_passwd(device, password, password_type=None):
    """ Unconfigure mab request attribute 2 password
        Args:
            device ('obj'): Device object
            password ('str'): Password
            password_type ('str', optional): Type of password. Accepted values are 'ENCRYPTED', 'UNENCRYPTED', '7', '0'
        Returns:
            None
        Raises:
            SubCommandFailure
    """
    if password_type:
        config = f"no mab request format attribute 2 {password_type} {password}"
    else:
        config = f"no mab request format attribute 2 {password}"
    try:
        device.configure(config)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not unconfigure mab request attribute 2 password. Error:\n{e}"
        )

def configure_aaa_group_radius_interface(device, servergrp, interface, protocol='ip',vrf=None,forwarding=False):
    """ Configure Radius Interface under aaa group server radius
    Args:
        device ('obj'): device to use
        servergrp ('str'): Server-group (i.e group)
        interface('str'): Interface to be configured
        protocol ('str',optional): Protocol type. Default 'ipv4'
        vrf ('str',optional): VRF name
        forwarding ('bool',optional): Enable/disable forwarding
    Returns:
        None
    Raises:
        SubCommandFailure: Failed configuring Radius Interface
    """
    try:
        configs = []
        configs.append(f"aaa group server radius {servergrp}")
        if vrf and forwarding:
            configs.append(f"{protocol} vrf forwarding {vrf}")
        cmd = f"{protocol} radius source-interface {interface}"
        if vrf:
            cmd += f" vrf {vrf}"
        configs.append(cmd)
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not configure radius interface. Error:\n{e}"
        )

def unconfigure_aaa_group_radius_interface(device, servergrp, interface, protocol='ip',vrf=None,forwarding=False):
    """ Unconfigure Radius Interface under aaa group server radius
    Args:
        device ('obj'): device to use
        servergrp ('str'): Server-group (i.e group)
        interface('str'): Interface to be configured
        protocol ('str',optional): Protocol type. Default 'ipv4'
        vrf ('str',optional): VRF name
        forwarding ('bool',optional): Enable/disable forwarding
    Returns:
        None
    Raises:
        SubCommandFailure: Failed unconfiguring Radius Interface
    """
    try:
        configs = []
        configs.append(f"aaa group server radius {servergrp}")
        if vrf and forwarding:
            configs.append(f"no {protocol} vrf forwarding {vrf}")        
        cmd = f"no {protocol} radius source-interface {interface}"
        if vrf:
            cmd += f" vrf {vrf}"
        configs.append(cmd)
        device.configure(configs)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Could not unconfigure radius interface. Error:\n{e}"
        )


def configure_aaa_authentication_ppp_default_type(device, def_type):
    '''api for configuring aaa authentication ppp default <def_type>

    Args:
        device ('obj') : Device object
        def_type ('str'): ppp default type 
    Return:
        None
    Raise:
        SubCommandFailure: failed to configure aaa authentication ppp default local
    '''

    cmd = f"aaa authentication ppp default {def_type}"

    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(f"failed to configure aaa authentication ppp default {def_type}")


def configure_aaa_authentication(device, auth_type, auth_list, methods):
    """ configure aaa authentication (generic)
        Args:
            device ('obj'): Device object
            auth_type ('str'): Authentication type
                (e.g. 'login', 'enable', 'dot1x')
            auth_list ('str'): List name or 'default'
            methods ('list'): Ordered list of method strings
                (e.g. ['group RADIUS_GRP', 'local'])
        Raise:
            SubCommandFailure: Failed configuring aaa authentication
    """
    cmd = f"aaa authentication {auth_type} {auth_list} {' '.join(methods)}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure aaa authentication {auth_type} "
            f"{auth_list}. Error: {e}"
        )


def unconfigure_aaa_authentication(device, auth_type, auth_list, methods):
    """ unconfigure aaa authentication (generic)
        Args:
            device ('obj'): Device object
            auth_type ('str'): Authentication type
            auth_list ('str'): List name or 'default'
            methods ('list'): Ordered list of method strings
        Raise:
            SubCommandFailure: Failed unconfiguring aaa authentication
    """
    cmd = (
        f"no aaa authentication {auth_type} {auth_list} "
        f"{' '.join(methods)}"
    )
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure aaa authentication {auth_type} "
            f"{auth_list}. Error: {e}"
        )


def configure_aaa_authorization(device, authz_type, auth_list, methods):
    """ configure aaa authorization (generic)
        Args:
            device ('obj'): Device object
            authz_type ('str'): Authorization type
                (e.g. 'network', 'exec', 'subscriber-service')
            auth_list ('str'): List name or 'default'
            methods ('list'): Ordered list of method strings
                (e.g. ['group RADIUS_GRP', 'local'])
        Raise:
            SubCommandFailure: Failed configuring aaa authorization
    """
    cmd = f"aaa authorization {authz_type} {auth_list} {' '.join(methods)}"
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure aaa authorization {authz_type} "
            f"{auth_list}. Error: {e}"
        )


def unconfigure_aaa_authorization(device, authz_type, auth_list, methods):
    """ unconfigure aaa authorization (generic)
        Args:
            device ('obj'): Device object
            authz_type ('str'): Authorization type
            auth_list ('str'): List name or 'default'
            methods ('list'): Ordered list of method strings
        Raise:
            SubCommandFailure: Failed unconfiguring aaa authorization
    """
    cmd = (
        f"no aaa authorization {authz_type} {auth_list} "
        f"{' '.join(methods)}"
    )
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure aaa authorization {authz_type} "
            f"{auth_list}. Error: {e}"
        )


def configure_aaa_accounting(
    device, acct_type, acct_list=None, record_type=None,
    methods=None, extras=None,
):
    """ configure aaa accounting (generic)
        Args:
            device ('obj'): Device object
            acct_type ('str'): Accounting type or top-level keyword
                (e.g. 'network', 'system', 'exec', 'update', 'nested',
                'include', 'jitter')
            acct_list ('str', optional): List name or 'default'.
                Defaults to None
            record_type ('str', optional): Record type
                (e.g. 'start-stop', 'stop-only'). Defaults to None
            methods ('list', optional): Ordered list of method strings.
                Defaults to None
            extras ('str' or 'list', optional): Free-form trailing
                tokens appended verbatim. Defaults to None
        Raise:
            SubCommandFailure: Failed configuring aaa accounting
    """
    parts = ["aaa accounting", acct_type]
    if acct_list:
        parts.append(acct_list)
    if record_type:
        parts.append(record_type)
    if methods:
        parts.extend(methods)
    if extras:
        if isinstance(extras, (list, tuple)):
            parts.extend(str(x) for x in extras)
        else:
            parts.append(str(extras))
    cmd = ' '.join(parts)
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to configure aaa accounting {acct_type}. Error: {e}"
        )


def unconfigure_aaa_accounting(
    device, acct_type, acct_list=None, record_type=None,
    methods=None, extras=None,
):
    """ unconfigure aaa accounting (generic)
        Args:
            device ('obj'): Device object
            acct_type ('str'): Accounting type or top-level keyword
            acct_list ('str', optional): List name or 'default'.
                Defaults to None
            record_type ('str', optional): Record type. Defaults to None
            methods ('list', optional): Ordered list of method strings.
                Defaults to None
            extras ('str' or 'list', optional): Free-form trailing
                tokens appended verbatim. Defaults to None
        Raise:
            SubCommandFailure: Failed unconfiguring aaa accounting
    """
    parts = ["no aaa accounting", acct_type]
    if acct_list:
        parts.append(acct_list)
    if record_type:
        parts.append(record_type)
    if methods:
        parts.extend(methods)
    if extras:
        if isinstance(extras, (list, tuple)):
            parts.extend(str(x) for x in extras)
        else:
            parts.append(str(extras))
    cmd = ' '.join(parts)
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            f"Failed to unconfigure aaa accounting {acct_type}. "
            f"Error: {e}"
        )


def configure_aaa_group_server_radius(device, server_group, server_name=None,
                                      source_interface=None, vrf=None,
                                      unconfigure_vrf=False):
    """ Configure aaa group server radius on device
    Args:
        device (`obj`): Device object
        server_group (`str`): AAA group server radius name
        server_name (`str`, optional): Radius server name. Defaults to None.
        source_interface (`str`, optional): IP radius source interface.
            Defaults to None.
        vrf (`str`, optional): VRF name for ip vrf forwarding. Defaults to None.
        unconfigure_vrf (`bool`, optional): Remove the ip vrf forwarding line
            instead of adding it. Defaults to False.
    Return:
        None
    Raise:
        SubCommandFailure: Failed configuring
    """
    cmd = ["aaa group server radius {server_group}".format(server_group=server_group)]
    if server_name:
        cmd.append("server name {server_name}".format(server_name=server_name))
    if source_interface:
        cmd.append("ip radius source-interface {source_interface}".format(
            source_interface=source_interface))
    if vrf:
        if unconfigure_vrf:
            cmd.append("no ip vrf forwarding {vrf}".format(vrf=vrf))
        else:
            cmd.append("ip vrf forwarding {vrf}".format(vrf=vrf))
    try:
        device.configure(cmd)
    except SubCommandFailure as e:
        raise SubCommandFailure(
            "Failed to configure aaa group server radius {server_group}. "
            "Error: {e}".format(server_group=server_group, e=e)
        )


def configure_password_encryption_aes(device):
    """Enable AES password encryption without configuring or replacing a master key.

    Args:
        device ('obj'): Device object. An AES master key must already exist.
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to enable AES password encryption.
    """
    try:
        device.configure('password encryption aes')
    except SubCommandFailure as error:
        raise SubCommandFailure('Could not enable AES password encryption') from error


def unconfigure_password_encryption_aes(device):
    """Disable AES password encryption without deleting the master key.

    Args:
        device ('obj'): Device object.
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to disable AES password encryption.
    """
    try:
        device.configure('no password encryption aes')
    except SubCommandFailure as error:
        raise SubCommandFailure('Could not disable AES password encryption') from error


def configure_radius_group_deadtime(device, server_group, deadtime):
    """Configure a RADIUS server group's deadtime in minutes.

    Args:
        device ('obj'): Device object.
        server_group ('str'): RADIUS server group name.
        deadtime ('int'): Minutes to skip unresponsive servers, from 0 to 1440.
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to configure group deadtime.
    """
    try:
        device.configure([
            f'aaa group server radius {server_group}',
            f'deadtime {deadtime}',
        ])
    except SubCommandFailure as error:
        raise SubCommandFailure('Could not configure RADIUS group deadtime') from error


def unconfigure_radius_group_deadtime(device, server_group):
    """Remove a RADIUS server group's configured deadtime.

    Args:
        device ('obj'): Device object.
        server_group ('str'): Existing RADIUS server group name.
    Returns:
        None
    Raises:
        SubCommandFailure: Failed to remove group deadtime.
    """
    try:
        device.configure([
            f'aaa group server radius {server_group}',
            'no deadtime',
        ])
    except SubCommandFailure as error:
        raise SubCommandFailure('Could not remove RADIUS group deadtime') from error
