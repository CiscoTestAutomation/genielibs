# Genie File Transfer Utility Library

Genie is both a library framework and a test harness that facilitates rapid
development, encourage re-usable and simplify writing test automation. Genie
bundled with the modular architecture of pyATS framework accelerates and
simplifies test automation leveraging all the perks of the Python programming
language in an object-orienting fashion.

pyATS is an end-to-end testing ecosystem, specializing in data-driven and
reusable testing, and engineered to be suitable for Agile, rapid development
iterations. Extensible by design, pyATS enables developers to start with small,
simple and linear test cases, and scale towards large, complex and asynchronous
test suites.

Genie was initially developed internally in Cisco, and is now available to the
general public starting early 2018 through [Cisco DevNet].

[Cisco Devnet]: https://developer.cisco.com/

This is a sub-component of Genie that contains utility functions for a file
transfer to/from server.

## File copy errors

File copy errors are logged with the command, device name, configured timeout
and elapsed time. A copy that fails because of a timeout raises
`TimeLimitExceededOnFileTransfer`. Credentials and URL query values are removed
from these messages.

This applies to SCP, SFTP, FTP, TFTP and HTTP(S) device copies. Other copy
errors are logged and raised to the caller.

The SDK `copy_to_device()` and `copy_from_device()` APIs now raise local copy
errors instead of returning `None`. With `return_result=True`, `copy_from_device()`
still returns a failure result. IOS XE Clean includes the timeout details in
the failed copy step.

# Installation

Detailed installation guide can be found on [our website].

[our website]: https://developer.cisco.com/site/pyats/

```
$ pip install genie
```
