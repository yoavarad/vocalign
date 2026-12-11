import socket

import pytest


class NetworkBlockedError(RuntimeError):
    """Raised when a test tries to open a socket (ydk:nfr:system/offline)."""


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise NetworkBlockedError("network use is not allowed (ydk:nfr:system/offline)")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
