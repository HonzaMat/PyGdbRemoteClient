<!--
SPDX-FileCopyrightText: 2024 Jan Matyas <info@janmatyas.net>

SPDX-License-Identifier: MIT
-->

# Changelog for PyGdbRemoteClient

## Versioin 0.2.0 (December 20, 2026)

- Fix: Ensure all bytes are always transmitted. Use sendall() instead of send(). ([#10](https://github.com/HonzaMat/PyGdbRemoteClient/pull/10))
- Drop support for Python 3.9 and older ([#11](https://github.com/HonzaMat/PyGdbRemoteClient/pull/11))
- Fix: Detect properly if the server closes the connection ([#12](https://github.com/HonzaMat/PyGdbRemoteClient/pull/12))
- Fix: When connect() fails, do not prevent subsequent calls to connect(). Improvement: Use socket.create_connection() which will transparently allow for both IPv4 and IPv6, whichever is available. ([#13](https://github.com/HonzaMat/PyGdbRemoteClient/pull/13))
- Fix: Update function _escape_byte() to properly escape bytes over 127. Don't throw UnicodeEncodeError(). ([#14](https://github.com/HonzaMat/PyGdbRemoteClient/pull/14))
- Fix: Proper argument checking in client.cmd(). ([#15](https://github.com/HonzaMat/PyGdbRemoteClient/pull/15))
- Improvement: Modernize type annotations and advertise them with py.typed. Add mypy checks for unit tests. Add type anotations to unit tests, where missing. ([#16](https://github.com/HonzaMat/PyGdbRemoteClient/pull/16))
- Fix: Disconnect when an error occurs from which the client is not able to recover, or when the recovery for that particular error case is not implemented (protocol errors, socket I/O errors etc.). ([#17](https://github.com/HonzaMat/PyGdbRemoteClient/pull/17))

## Version 0.1.0 (January 2, 2024)

- Initial release.
