# SPDX-FileCopyrightText: 2026 Jan Matyas <info@janmatyas.net>
#
# SPDX-License-Identifier: MIT

import argparse
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path
from typing import TextIO

from gdb_remote_client import GdbRemoteClient

PORT_WAIT_TIMEOUT = 5.0


def gdbserver_output_reader(output: TextIO, ports: queue.Queue[int]) -> None:
    for line in output:
        print(f"gdbserver: {line}", end="", flush=True)
        match = re.search(r"Listening on port (\d+)", line)
        if match:
            ports.put(int(match.group(1)))


def wait_for_gdbserver_port(
    gdbserver_process: subprocess.Popen[str], ports: queue.Queue[int]
) -> int:
    deadline = time.monotonic() + PORT_WAIT_TIMEOUT
    while time.monotonic() < deadline:
        try:
            return ports.get(timeout=0.1)
        except queue.Empty:
            if gdbserver_process.poll() is not None:
                raise RuntimeError(
                    "gdbserver exited before it started listening: "
                    f"the exit code was {gdbserver_process.returncode}"
                ) from None
    raise TimeoutError("Timed out waiting for gdbserver to start listening")


def send_command(client: GdbRemoteClient, cmd: str) -> str:
    print(f"Sending:  {cmd}", flush=True)
    response = client.cmd(cmd)
    print(f"Received: {response}", flush=True)
    return response


def send_command_no_reply(client: GdbRemoteClient, cmd: str) -> None:
    print(f"Sending:  {cmd}", flush=True)
    client.cmd_no_reply(cmd)
    print("Not expecting any reply.", flush=True)


def main() -> None:
    print(f"Python executable: {sys.executable}", flush=True)
    print(f"Python version: {sys.version}", flush=True)

    parser = argparse.ArgumentParser(description="Test the client against gdbserver")
    parser.add_argument(
        "--gdbserver", type=Path, required=True, help="Path to gdbserver"
    )
    parser.add_argument(
        "--debuggee",
        type=Path,
        default=Path("/usr/bin/true"),
        help="Path to the program to debug (default: /usr/bin/true)",
    )
    args = parser.parse_args()

    for path in (args.gdbserver, args.debuggee):
        if not path.is_file() or not os.access(path, os.X_OK):
            raise RuntimeError(f"Executable not found or not executable: {path}")

    gdbserver_args = [
        str(args.gdbserver.resolve()),
        # Exit after the first debugger connection closes.
        "--once",
        # Leave ASLR enabled. Some environments may reject disabling it.
        "--no-disable-randomization",
        "--no-startup-with-shell",
        # Let the OS choose a free port - avoid collisions with ports
        # of other processes.
        # Important note: Gdbserver ignores the address and always listens on
        # all interfaces. So this test should only run on trusted networks!
        "127.0.0.1:0",
        str(args.debuggee.resolve()),
    ]
    print(f"Starting gdbserver: {gdbserver_args}", flush=True)
    gdbserver_process = subprocess.Popen(
        gdbserver_args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        # Disable localizations. Make gdbserver output predictable, so that we can
        # wait for an exact line with this text: Listening on port ####
        env={**os.environ, "LC_ALL": "C"},
        start_new_session=True,
    )

    assert gdbserver_process.stdout is not None
    ports: queue.Queue[int] = queue.Queue()
    output_reader_thread = threading.Thread(
        target=gdbserver_output_reader,
        args=(gdbserver_process.stdout, ports),
        daemon=True,
    )
    output_reader_thread.start()

    client: GdbRemoteClient | None = None

    try:
        print("Waiting for gdbserver to print its server number ...", flush=True)
        gdbserver_port = wait_for_gdbserver_port(gdbserver_process, ports)
        print(f"Gdbserver listens at port {gdbserver_port}", flush=True)

        print(f"Connecting PyGdbRemoteClient to 127.0.0.1:{gdbserver_port}", flush=True)
        client = GdbRemoteClient("127.0.0.1", gdbserver_port)
        client.connect()
        print("Successfully conected", flush=True)

        supported = send_command(client, "qSupported")
        if "PacketSize=" not in supported:
            raise RuntimeError("Missing PacketSize in qSupported reply")

        stop_reply = send_command(client, "?")
        if not stop_reply.startswith(("S", "T")):
            raise RuntimeError("Expected an initial stop reply")

        if send_command(client, "vMustReplyEmpty") != "":
            raise RuntimeError("Expected an empty reply")

        if send_command(client, "qAttached") != "0":
            raise RuntimeError("Expected a process launched by gdbserver")

        registers = send_command(client, "g")
        if not re.fullmatch(r"(?:[0-9a-fA-F]{2}|xx)+", registers):
            raise RuntimeError("Expected hex-encoded register data")

        if "QStartNoAckMode+" not in supported.split(";"):
            raise RuntimeError("gdbserver does not support no-ack mode")

        if send_command(client, "QStartNoAckMode") != "OK":
            raise RuntimeError("gdbserver refused no-ack mode")

        print("Switching client to no-ack mode", flush=True)
        client.set_no_ack_mode(True)

        if send_command(client, "vMustReplyEmpty") != "":
            raise RuntimeError("Expected an empty reply in no-ack mode")

        if send_command(client, "qAttached") != "0":
            raise RuntimeError("Expected a launched process in no-ack mode")

        send_command_no_reply(client, "k")
        gdbserver_process.wait(timeout=5)

        if gdbserver_process.returncode != 0:
            raise RuntimeError(f"gdbserver exited with {gdbserver_process.returncode}")

        print("OK: Integration test passed", flush=True)

    finally:
        if gdbserver_process.poll() is None:
            with suppress(ProcessLookupError):
                os.killpg(gdbserver_process.pid, signal.SIGKILL)

        if client is not None:
            print("Disconnecting PyGdbRemoteClient", flush=True)
            client.disconnect()

        output_reader_thread.join(timeout=5)
        gdbserver_process.stdout.close()


if __name__ == "__main__":
    main()
