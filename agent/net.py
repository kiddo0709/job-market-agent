"""Workaround for networks where IPv6 is advertised but does not work.

Each request then waits for every IPv6 address to time out before trying IPv4.
Set FORCE_IPV4=1 in .env to skip IPv6.
"""

import os
import socket

_original = socket.getaddrinfo


def _ipv4_only(host, port, family=0, *args, **kwargs):
    return _original(host, port, socket.AF_INET, *args, **kwargs)


def apply_network_settings():
    if os.getenv("FORCE_IPV4") == "1":
        socket.getaddrinfo = _ipv4_only
