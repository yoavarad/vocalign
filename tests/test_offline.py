import socket

import pytest


def test_opening_a_socket_fails() -> None:
    with pytest.raises(RuntimeError, match="offline"):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)


def test_connecting_fails() -> None:
    with pytest.raises(RuntimeError, match="offline"):
        socket.create_connection(("example.invalid", 80))
