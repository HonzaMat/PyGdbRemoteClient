<!--
SPDX-FileCopyrightText: 2024 Jan Matyas <info@janmatyas.net>

SPDX-License-Identifier: MIT
-->

# Changelog for PyGdbRemoteClient

## Unreleased changes

- Fix: Ensure all bytes are always transmitted. Use sendall() instead of send(). ([#10](https://github.com/HonzaMat/PyGdbRemoteClient/pull/10))
- Drop support for Python 3.9 and older ([#11](https://github.com/HonzaMat/PyGdbRemoteClient/pull/11))
- Fix: Detect properly if the server closes the connection ([#12](https://github.com/HonzaMat/PyGdbRemoteClient/pull/12))

## Version 0.1.0 (January 2, 2024)

- Initial release.
