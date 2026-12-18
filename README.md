<!--
SPDX-FileCopyrightText: 2024 Jan Matyas <info@janmatyas.net>

SPDX-License-Identifier: MIT
-->

# GDB Remote Client Library for Python

[![Check code quality](https://github.com/HonzaMat/PyGdbRemoteClient/actions/workflows/code_quality.yml/badge.svg?branch=main)](https://github.com/HonzaMat/PyGdbRemoteClient/actions/workflows/code_quality.yml)
[![Unit tests](https://github.com/HonzaMat/PyGdbRemoteClient/actions/workflows/unit_tests.yml/badge.svg?branch=main)](https://github.com/HonzaMat/PyGdbRemoteClient/actions/workflows/unit_tests.yml)

## What is GDB Remote Protocol?

[GDB Remote Protocol](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Remote-Protocol.html) is a protocol used by GDB or other debuggers  for so called *remote debugging*: for debugging of processes that run on a system different from where the debugger itself runs.

The debugger communicates using the GDB Remote Protocol with so-called *stub*, which is a small program on the target system - an "agent" that controls the debugged process.

Remote debugging - and threfore the GDB Remote Protocol - is also used in cases when the target system cannot host the whole debugger, such in resource-limited embedded systems.


## What is PyGdbRemoteClient?

`PyGdbRemoteClient` is a small Python library that allows Python programs to communicate with GDB stubs.

The library was initially developed for testing [OpenOCD](https://www.openocd.org/). However, it may be useful also in other scenarios where a Python program needs to communicate with a GDB stub.


## Usage example

```py
import time

from gdb_remote_client import GdbRemoteClient

# Connect to stub running on localhost, TCP port 3333:
cli = GdbRemoteClient("localhost", 3333)
cli.connect()


# Using cli.cmd("..."), you can send a single command and obtain the response:
resp = cli.cmd("qSupported")
print("The remote stub supports these features: " + resp)

resp = cli.cmd("g")
print("Values of general-purpose registers: " + resp)

resp = cli.cmd("vMustReplyEmpty")
if resp != "":
    raise RuntimeError("Unexpected reply to command vMustReplyEmpty")

# Request No-ACK mode on the GDB stub and then disable local ACK handling:
resp = cli.cmd("QStartNoAckMode")
if resp != "OK":
    raise RuntimeError("The stub refused to enter the No-ACK mode")
cli.set_no_ack_mode(True)  # Local ACKs disabled from now on.

# Some commands don't produce the response immediately but only after
# the target halts (e.g. the vCont command). For such commands,
# the cli.cmd_no_reply() method must be used.
cli.cmd_no_reply("vCont;c")
time.sleep(2.0)

# Interrupt the running process:
cli.ctrl_c()

# When the target halts, the stop reply from the stub can be fetched
# by cli.get_stop_reply(). This method returns both the stop reply
# and the text, printed to the console during the program run.
stop_reply, console_text = cli.get_stop_reply()
print("The process halted with this stop reply: " + stop_reply)
if len(console_text) > 0:
    print("This console output was produced while the program ran: " + console_text)
else:
    print("No console output was produced while the program ran.")

# ...
# ...

# Disconnect from the GDB stub:
cli.disconnect()

```

## References

- GDB Remote Protocol description in GDB manual:
  - https://sourceware.org/gdb/current/onlinedocs/gdb.html/Remote-Protocol.html
- Remote debugging in GDB manual:
  - https://sourceware.org/gdb/current/onlinedocs/gdb.html/Remote-Debugging.html#Remote-Debugging
- Using OpenOCD as a stub for GDB:
  - https://openocd.org/doc-release/html/GDB-and-OpenOCD.html#GDB-and-OpenOCD
