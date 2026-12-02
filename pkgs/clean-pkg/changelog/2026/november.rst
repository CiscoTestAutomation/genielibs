--------------------------------------------------------------------------------
                                      Fix                                       
--------------------------------------------------------------------------------

* ios xe
    * Modified CopyToDevice
        * Keep image size checks on the configured source path while using the server short path for the transfer when supported.
    * Modified ConfigureManagement to accept physical management port settings and verify the management SVI on switched testbeds.

* iosxe
    * Modified SetControllerMode
        * Enable prompt recovery and use a configurable 600-second connection timeout for internal reconnects before and after the mode transition.
    * Modified SD-WAN recovery
        * Authenticate terminal servers before handling device boot prompts.
        * Handle telnet line endings and GRUB menus without sending premature console input.
        * Release console connections when recovery fails.
    * Modified InstallImage
        * Fixed false installation failures caused by prompt detection during automatic reload.
    * Modified CopyToDevice
        * Allow 300 seconds for destination directory listings before and after image copies.

* ios xe clean
    * Treat missing, ``None``, and empty-string stage image values as unset when applying image-management defaults, while preserving configured values when stage image overrides are disabled.

* clean/stages/iosxe
    * Modified CopyToDevice
        * Include copy timeout details in retry logs and failed step reasons.

* clean/stages
    * Fixed ``copy_to_linux`` so copies from a remote server preserve the requested destination filename.

* clean
    * Modified ConfigureInterfaces
        * Report skipped instead of passed when no configuration is generated.


--------------------------------------------------------------------------------
                                      New                                       
--------------------------------------------------------------------------------

* clean
    * Run selected pyATS Health checks or a custom Health datafile around Clean stages.
    * Configure Health settings and stage filters under health_checks; checks are disabled by default.
    * Archive new artifacts through supported Health APIs and delete sources after verified copies.
    * Preserve custom stage processors when Health or recovery is enabled.
    * Roll failed Health checks into stage results and hide helper report entries.


