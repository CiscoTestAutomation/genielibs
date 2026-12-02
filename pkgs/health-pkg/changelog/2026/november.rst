--------------------------------------------------------------------------------
                                      Fix                                       
--------------------------------------------------------------------------------

* pyats health
    * Export ``Health`` lazily while preserving its class identity, module path, abstraction registration, and ``DEFAULT_TOKENS`` wildcard import.
    * Avoid loading the health engine and Genie testbed/harness dependencies during job-help parser setup or disabled health runs; load them only when health processing is enabled. Health CLI flags, defaults, and enabled-run behavior remain unchanged. This reduces startup work for help-only jobs and tasks that do not run health checks.
    * Keep the optional telemetry availability flag accurate without loading telemetry code until it is used; missing or broken telemetry remains non-fatal.


--------------------------------------------------------------------------------
                                      New                                       
--------------------------------------------------------------------------------

* health
    * Run optional built-in checks or custom Health datafiles during Clean.
    * Include failed Health checks in Clean stage results.
    * Hide empty processor phases and helper actions from Clean reports.
    * Include effective Health configuration and per-device results in run archives.


