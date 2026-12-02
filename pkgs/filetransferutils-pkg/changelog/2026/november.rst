--------------------------------------------------------------------------------
                                      Fix                                       
--------------------------------------------------------------------------------

* fileutils
    * Keep the bundled package first and registered extensions after it in Genie's merged abstraction lookup. Later packages override earlier ones at the same OS/protocol path. The FileUtils factory searches the same package order in reverse within each path, while checking OS and protocol implementations before generic fallbacks.
    * Prevented transfers from starting when prerequisite setup fails and improved recovery of temporary configuration.
    * Corrected the reported destination after HTTPS fallback and filename retries.
    * Preserved structured copy results across APIC, Linux, and Junos.
    * Modified copyfile
        * Report copy timeouts with the command, device, configured timeout and elapsed time.

* iosxe
    * Modified FileUtils.deletefile
        * Quote file paths containing spaces with or without forced deletion.

* iosxe https
    * Removed automatic HTTP downgrade and device clock changes; devices must have a valid clock for certificate validation.
    * Restore source-interface settings and remove only transfer-owned trustpoints and host entries, honoring transfer VRFs and IPv4/IPv6 host syntax.
    * Preserve requested hostnames matching an exact DNS SAN before using legacy certificate common names, including certificates fetched through URL mappings.
    * Resolve DNS transfer addresses to literal IPs for temporary host entries, retaining explicit route/relay IP mappings and cleanup on resolution failure.
    * Keep controller-side certificate fetches separate from device-facing routes when SAN-preserved hostnames are reused across transfers or route changes.
    * Fail immediately on IOSXE invalid-command replies instead of treating the rejected transfer command as successful.
    * Bind IOS XE HTTP/S VRF transfers to an explicit or discovered management interface verified under the requested VRF, without an unsupported copy VRF suffix. Preserve and restore prior HTTP client source-interface configuration; binding setup and cleanup failures now fail these VRF transfers closed.

* http/https fileserver
    * Stream raw uploads through same-filesystem staging files and atomically replace destinations only after the complete body has been written.
    * Confine up to 40 concurrent requests to threads in the isolated server process; context shutdown stops active requests before removing staging.
    * Create missing served directories before startup.
    * Keep downloads available when upload staging cannot be created; uploads return HTTP 503 without reading request bodies.
    * Stream multipart uploads with python-multipart, retaining ordered target names and transfer-encoding decoding. Stage all parts before publishing; reject malformed or incomplete bodies without replacing destinations.
    * Modified
        * Create nested upload directories while keeping uploads inside the server root.
    * Preserve existing upload destination access permissions during atomic replacement, without retaining setuid/setgid bits. New raw and multipart uploads honor the process umask.


--------------------------------------------------------------------------------
                                      New                                       
--------------------------------------------------------------------------------

* fileserver
    * Added temporary authenticated HTTPS transfers with a unique local certificate.


