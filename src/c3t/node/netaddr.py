"""Peer address policy (SSRF / eclipse hygiene).

A peer address learned from the network is only dialled if it is a literal
public unicast IP (or, when explicitly allowed for private testnets, a
private-range IP or a configured hostname). Loopback, link-local, multicast,
unspecified and reserved ranges are never dialled from gossip. Hostnames are
accepted only from the local configuration, never from peers.
"""
from __future__ import annotations

import ipaddress

from ..core.codec import integer


def parse_hostport(text: str) -> tuple[str, int]:
    text = text.strip()
    if text.startswith("["):
        host, _, rest = text[1:].partition("]")
        port = rest.lstrip(":")
    else:
        host, _, port = text.rpartition(":")
    if not host or not port.isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError(f"bad host:port {text!r}")
    return host, int(port)


def classify(host: str) -> str:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "hostname"
    if ip.is_loopback:
        return "loopback"
    if ip.is_unspecified or ip.is_multicast or ip.is_link_local or ip.is_reserved:
        return "forbidden"
    if ip.is_private or (ip.version == 6 and ip in ipaddress.ip_network("fc00::/7")):
        return "private"
    if ip.is_global:
        return "public"
    return "forbidden"


def gossip_dialable(host: str, port: object, allow_private: bool) -> bool:
    """May we dial an address that a *peer* told us about?"""
    if not integer(port, 1, 65535) or type(host) is not str or len(host) > 64:
        return False
    kind = classify(host)
    return kind == "public" or (allow_private and kind == "private")


def group(host: str) -> str:
    """Network group used to diversify outbound connections (anti-eclipse)."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "host:" + host
    if ip.version == 4:
        return str(ipaddress.ip_network(f"{ip}/16", strict=False))
    return str(ipaddress.ip_network(f"{ip}/32", strict=False))
