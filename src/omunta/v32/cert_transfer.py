"""Request/response transport for AQ7 certificate parts in the lab."""
import asyncio
from contextlib import suppress

from ..core import pq
from ..core.codec import Reject, fields, hexstr, integer, require
from . import cert_parts


class CertificateSource:
    """Offer one verified certificate over a framed connection."""

    def __init__(self, cfg, message, round_number, seat, seed, signatures):
        pin, self.frames = cert_parts.split(cfg, message, signatures)
        count = len(signatures)
        offer = cert_parts.announcement(cfg, message, round_number, seat, count, pin)
        require(pq.public_key(seed) == cert_parts.config_view(cfg).key_of[seat], "certificate source key")
        self.offer = {"t": "aq7_cert_offer", "pin": pin, "count": count, "signature": pq.sign(seed, offer)}

    def respond(self, request):
        require(fields(request, "t pin i") and request["t"] == "aq7_cert_get"
                and request["pin"] == self.offer["pin"], "certificate request")
        index = request["i"]
        require(integer(index, 0, len(self.frames) - 1), "certificate part requested")
        return {"t": "aq7_cert_part", "pin": self.offer["pin"], "i": index, "data": self.frames[index].hex()}


async def receive_certificate(conn, downloads, source, timeout, *, resume=False):
    """Fetch one signed offer, optionally retaining parts across connection loss."""
    offer = await conn.recv(timeout)
    require(fields(offer, "t pin count signature") and offer["t"] == "aq7_cert_offer", "certificate offer")
    pin, count = offer["pin"], offer["count"]
    downloads.open(source, count, pin, offer["signature"], resume=resume)
    try:
        for i in downloads.missing(source):
            await asyncio.wait_for(conn.send({"t": "aq7_cert_get", "pin": pin, "i": i}), timeout)
            part = await conn.recv(timeout)
            require(fields(part, "t pin i data") and part["t"] == "aq7_cert_part"
                    and part["pin"] == pin and integer(part["i"], i, i), "certificate reply")
            data = part["data"]
            require(type(data) is str and 0 < len(data) <= 2 * cert_parts.LIMIT and hexstr(data), "certificate data")
            downloads.add(source, bytes.fromhex(data))
    except (OSError, EOFError):
        if not resume:
            downloads.abort(source)
        raise
    except BaseException:
        with suppress(Reject):
            downloads.abort(source)
        raise
    return downloads.finish(source)
