# SPDX-FileCopyrightText: 2024 Jan Matyas <info@janmatyas.net>
#
# SPDX-License-Identifier: MIT

from collections.abc import Iterator
from unittest import mock

import pytest

from gdb_remote_client import GdbRemoteClient


@pytest.fixture
def client_base_mock() -> Iterator[mock.MagicMock]:
    with mock.patch("gdb_remote_client.client.GdbRemoteClientBase") as client_base:
        yield client_base.return_value


@pytest.fixture
def dut(client_base_mock: mock.MagicMock) -> GdbRemoteClient:
    return GdbRemoteClient("localhost", 3333)


def _assert_packet_sent(client_base_mock: mock.MagicMock, pkt: bytes) -> None:
    client_base_mock.send_packet.assert_called_once_with(pkt)


def _assert_no_packet_sent(client_base_mock: mock.MagicMock) -> None:
    client_base_mock.send_packet.assert_not_called()


def _assert_no_recv_attempted(client_base_mock: mock.MagicMock) -> None:
    client_base_mock.recv_and_decode_packet_data.assert_not_called()


def _mock_incoming_packet_data(
    client_base_mock: mock.MagicMock, pkt_data: list[bytes]
) -> None:
    client_base_mock.recv_and_decode_packet_data.side_effect = pkt_data


def test_cmd(dut: GdbRemoteClient, client_base_mock: mock.MagicMock) -> None:
    _mock_incoming_packet_data(client_base_mock, [b"OK"])
    assert dut.cmd("qSomething") == "OK"
    _assert_packet_sent(client_base_mock, b"qSomething")


def test_cmd_wrong_parameters(dut: GdbRemoteClient) -> None:
    with pytest.raises(
        TypeError, match="Expected the command to be an ASCII string or bytes"
    ):
        dut.cmd(123)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="string contains non-ASCII characters"):
        dut.cmd("qSomething\x80")


def test_cmd_empty_reply(
    dut: GdbRemoteClient, client_base_mock: mock.MagicMock
) -> None:
    _mock_incoming_packet_data(client_base_mock, [b""])
    assert dut.cmd("vMustReplyEmpty") == ""
    _assert_packet_sent(client_base_mock, b"vMustReplyEmpty")


def test_cmd_bin_input(dut: GdbRemoteClient, client_base_mock: mock.MagicMock) -> None:
    _mock_incoming_packet_data(client_base_mock, [b"OK"])
    assert dut.cmd(b"qSomethingBinary\x10\xff") == "OK"
    _assert_packet_sent(client_base_mock, b"qSomethingBinary\x10\xff")


def test_cmd_bin_output_unexpected(
    dut: GdbRemoteClient, client_base_mock: mock.MagicMock
) -> None:
    _mock_incoming_packet_data(client_base_mock, [b"binaryOut\xe0\xf0"])
    with pytest.raises(RuntimeError) as e:
        dut.cmd(b"qSomething")
    assert "Expected to receive ASCII-only response" in str(e.value)
    _assert_packet_sent(client_base_mock, b"qSomething")


def test_cmd_bin_reply(dut: GdbRemoteClient, client_base_mock: mock.MagicMock) -> None:
    _mock_incoming_packet_data(client_base_mock, [b"binaryOut\xe0\xf0"])
    assert dut.cmd_bin_reply(b"qSomething") == b"binaryOut\xe0\xf0"
    _assert_packet_sent(client_base_mock, b"qSomething")


def test_cmd_no_reply(dut: GdbRemoteClient, client_base_mock: mock.MagicMock) -> None:
    dut.cmd_no_reply(b"vCont;c")
    _assert_packet_sent(client_base_mock, b"vCont;c")
    _assert_no_recv_attempted(client_base_mock)


def test_ctrl_c(dut: GdbRemoteClient, client_base_mock: mock.MagicMock) -> None:
    dut.ctrl_c()
    client_base_mock.send_ctrl_c.assert_called_once()


def test_get_stop_reply_simple(
    dut: GdbRemoteClient, client_base_mock: mock.MagicMock
) -> None:
    _mock_incoming_packet_data(client_base_mock, [b"W00"])
    reply, console_out = dut.get_stop_reply()
    assert reply == "W00"
    assert console_out == ""
    _assert_no_packet_sent(client_base_mock)


def test_get_stop_reply_complex(
    dut: GdbRemoteClient, client_base_mock: mock.MagicMock
) -> None:
    incoming_data = [
        b"O61206220630a",  # a b c\n
        b"O646566",  # def
        b"T05",
    ]
    _mock_incoming_packet_data(client_base_mock, incoming_data)
    reply, console_out = dut.get_stop_reply()
    assert reply == "T05"
    assert console_out == "a b c\ndef"
    _assert_no_packet_sent(client_base_mock)
