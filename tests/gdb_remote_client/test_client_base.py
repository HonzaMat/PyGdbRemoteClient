# SPDX-FileCopyrightText: 2024 Jan Matyas <info@janmatyas.net>
#
# SPDX-License-Identifier: MIT

import socket
from collections.abc import Iterator
from unittest import mock

import pytest

from gdb_remote_client import GdbRemoteClientBase, ProtocolError, RecvTimeoutError


@pytest.fixture(autouse=True)
def create_connection_mock() -> Iterator[mock.MagicMock]:
    with mock.patch("socket.create_connection") as m:
        yield m


@pytest.fixture
def socket_mock(create_connection_mock: mock.MagicMock) -> mock.MagicMock:
    sock: mock.MagicMock = create_connection_mock.return_value
    return sock


@pytest.fixture
def dut_unconnected() -> GdbRemoteClientBase:
    return GdbRemoteClientBase("localhost", 3333)


@pytest.fixture
def dut() -> GdbRemoteClientBase:
    inst = GdbRemoteClientBase("localhost", 3333)
    inst.connect()
    return inst


def _assert_ack_sent(socket_mock: mock.MagicMock) -> None:
    socket_mock.sendall.assert_called_once_with(b"+")


def _assert_nack_sent(socket_mock: mock.MagicMock) -> None:
    socket_mock.sendall.assert_called_once_with(b"-")


def _assert_ctrl_c_sent(socket_mock: mock.MagicMock) -> None:
    socket_mock.sendall.assert_called_once_with(b"\x03")


def _assert_nothing_sent(socket_mock: mock.MagicMock) -> None:
    socket_mock.sendall.assert_not_called()


@pytest.mark.parametrize("host", ["localhost", "::1"])
def test_connect_disconnect(
    host: str, create_connection_mock: mock.MagicMock, socket_mock: mock.MagicMock
) -> None:
    dut_unconnected = GdbRemoteClientBase(host, 3333)
    dut_unconnected.connect()
    create_connection_mock.assert_called_once_with((host, 3333))
    assert dut_unconnected._socket is socket_mock
    socket_mock.setsockopt.assert_called_once_with(
        socket.IPPROTO_TCP, socket.TCP_NODELAY, 1
    )

    with pytest.raises(RuntimeError) as e:
        dut_unconnected.connect()
    assert "Already connected" in str(e.value)
    create_connection_mock.assert_called_once()

    dut_unconnected.disconnect()
    assert dut_unconnected._socket is None
    socket_mock.shutdown.assert_called_once()
    socket_mock.close.assert_called_once()

    dut_unconnected.disconnect()
    assert dut_unconnected._socket is None
    # Second disconnect is a no-op


def test_connect_failure_can_retry(
    dut_unconnected: GdbRemoteClientBase, create_connection_mock: mock.MagicMock
) -> None:
    sock = create_connection_mock.return_value
    create_connection_mock.side_effect = [OSError("connection failed"), sock]

    with pytest.raises(OSError, match="connection failed"):
        dut_unconnected.connect()
    assert dut_unconnected._socket is None

    dut_unconnected.connect()
    assert dut_unconnected._socket is sock


def test_socket_configuration_failure_can_retry(
    dut_unconnected: GdbRemoteClientBase, create_connection_mock: mock.MagicMock
) -> None:
    sock = create_connection_mock.return_value
    sock.setsockopt.side_effect = OSError("configuration failed")
    retry_sock = mock.Mock()
    create_connection_mock.side_effect = [sock, retry_sock]

    with pytest.raises(OSError, match="configuration failed"):
        dut_unconnected.connect()
    assert dut_unconnected._socket is None
    sock.close.assert_called_once()

    dut_unconnected.connect()
    assert dut_unconnected._socket is retry_sock


def test_send_packet_unconnected(dut_unconnected: GdbRemoteClientBase) -> None:
    with pytest.raises(RuntimeError) as e:
        dut_unconnected.send_packet(b"abc")
    assert "Can't send data, not connected" in str(e.value)


def test_recv_packet_unconnected(dut_unconnected: GdbRemoteClientBase) -> None:
    with pytest.raises(RuntimeError) as e:
        dut_unconnected.recv_packet()
    assert "Can't receive data, not connected" in str(e.value)


def test_send_packet(dut: GdbRemoteClientBase, socket_mock: mock.MagicMock) -> None:
    with mock.patch.object(dut, "check_ack") as check_ack:
        dut.send_packet(b"abc")
        socket_mock.sendall.assert_called_once_with(b"$abc#26")
        check_ack.assert_called_once()


def test_send_packet_custom_checksum(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    with mock.patch.object(dut, "check_ack") as check_ack:
        dut.send_packet(b"abc", custom_checksum=b"12")
        socket_mock.sendall.assert_called_once_with(b"$abc#12")
        check_ack.assert_called_once()


def test_send_packet_no_ack_mode(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    with mock.patch.object(dut, "check_ack") as check_ack:
        dut.set_no_ack_mode(True)
        dut.send_packet(b"abc")
        socket_mock.sendall.assert_called_once_with(b"$abc#26")
        check_ack.assert_not_called()


def test_send_packet_explicit_no_ack(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    with mock.patch.object(dut, "check_ack") as check_ack:
        dut.send_packet(b"abc", check_ack=False)
        socket_mock.sendall.assert_called_once_with(b"$abc#26")
        check_ack.assert_not_called()


def test_check_ack(dut: GdbRemoteClientBase, socket_mock: mock.MagicMock) -> None:
    socket_mock.recv.return_value = b"+"
    dut.check_ack()


@pytest.mark.parametrize("reply", [b"-", b"garbage"])
def test_check_ack_error_disconnects(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock, reply: bytes
) -> None:
    socket_mock.recv.return_value = reply

    with pytest.raises(ProtocolError):
        dut.check_ack()

    assert dut._socket is None
    assert dut._recv_buf == b""
    socket_mock.shutdown.assert_called_once()
    socket_mock.close.assert_called_once()


def test_send_error_disconnects(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    socket_mock.sendall.side_effect = ConnectionResetError("send failed")

    with pytest.raises(ConnectionResetError, match="send failed"):
        dut.send_packet(b"abc")

    assert dut._socket is None
    socket_mock.close.assert_called_once()


def test_receive_error_disconnects(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    socket_mock.recv.side_effect = ConnectionResetError("receive failed")

    with pytest.raises(ConnectionResetError, match="receive failed"):
        dut.recv_packet()

    assert dut._socket is None
    socket_mock.close.assert_called_once()


def test_send_ack(dut: GdbRemoteClientBase, socket_mock: mock.MagicMock) -> None:
    dut.send_ack()
    _assert_ack_sent(socket_mock)


def test_send_nack(dut: GdbRemoteClientBase, socket_mock: mock.MagicMock) -> None:
    dut.send_nack()
    _assert_nack_sent(socket_mock)


def test_send_ctrl_c(dut: GdbRemoteClientBase, socket_mock: mock.MagicMock) -> None:
    dut.send_ctrl_c()
    _assert_ctrl_c_sent(socket_mock)


def _check_recv_packet(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock, is_no_ack: bool
) -> None:
    recv_data = [b"$ab", b"c#", b"2", b"6garbage", b"another_mess"]
    socket_mock.recv.side_effect = recv_data
    assert dut.recv_packet() == b"$abc#26"
    assert socket_mock.recv.call_count == 4
    assert dut._recv_buf == b"garbage"
    if is_no_ack:
        _assert_nothing_sent(socket_mock)
    else:
        _assert_ack_sent(socket_mock)


def test_recv_packet(dut: GdbRemoteClientBase, socket_mock: mock.MagicMock) -> None:
    _check_recv_packet(dut, socket_mock, is_no_ack=False)


def test_recv_packet_no_ack_mode(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    dut.set_no_ack_mode(True)
    _check_recv_packet(dut, socket_mock, is_no_ack=True)


def test_recv_packet_too_long(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    recv_data = [b"$ab", b"c" * dut.MAX_RECV_PACKET]
    socket_mock.recv.side_effect = recv_data

    with pytest.raises(ProtocolError) as e:
        dut.recv_packet()
    assert "Excessive packet received" in str(e.value)


def test_recv_packet_no_timeout(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    recv_data = [b"$a", b"bc", b"#26"]
    socket_mock.recv.side_effect = recv_data

    with mock.patch("time.time") as time_mock:
        time_mock.side_effect = [1000.0, 1001.0, 1002.0, 1003.0]
        assert dut.recv_packet() == b"$abc#26"


def test_recv_packet_timeout_reached(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    recv_data = [b"$a", b"bc", b"#26"]
    socket_mock.recv.side_effect = recv_data

    with mock.patch("time.time") as time_mock:
        time_mock.side_effect = [1000.0, 1002.0, 1004.0, 1006.0]
        with pytest.raises(RecvTimeoutError):
            dut.recv_packet()


def test_recv_connection_closed_by_server(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    recv_data = [b"$a", b"bc", b""]
    socket_mock.recv.side_effect = recv_data

    with mock.patch("time.time") as time_mock:
        time_mock.side_effect = [1000.0, 1000.1, 1000.2, 1000.3]
        with pytest.raises(ProtocolError, match="closed by the remote server"):
            dut.recv_packet()


def test_recv_packet_garbage(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    recv_data = [b"garbage$abc#26"]
    socket_mock.recv.side_effect = recv_data

    with pytest.raises(ProtocolError) as e:
        dut.recv_packet()
    assert "Unexpected character at the start of packet" in str(e.value)


def test_recv_and_decode_packet_data(
    dut: GdbRemoteClientBase, socket_mock: mock.MagicMock
) -> None:
    socket_mock.recv.side_effect = [b"$ab}C", b"d#", b"e7"]
    assert dut.recv_and_decode_packet_data() == b"abcd"
    _assert_ack_sent(socket_mock)
