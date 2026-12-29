"""Shared fixtures for the Cryptonym tests."""

from __future__ import annotations

import socket
from typing import Any

import pytest


@pytest.fixture
def example_com_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve example.com to a fixed public address, without the network.

    The endpoint validation still runs on that address; any other host fails to resolve.
    """

    def getaddrinfo(host: str, port: int | None, *args: Any, **kwargs: Any) -> list[tuple[Any, ...]]:
        if host != "example.com":
            raise socket.gaierror(f"unexpected lookup in an offline test: {host}")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", port or 0))]

    monkeypatch.setattr("cryptonym.security.socket.getaddrinfo", getaddrinfo)
