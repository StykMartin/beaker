# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

"""
Routines for sending Beaker metrics to Graphite.
"""

import logging
import socket
import time

from bkr.common.helpers import ensure_binary
from bkr.server.settings import get_settings

log = logging.getLogger(__name__)


class CarbonSender:
    def __init__(self, address, prefix):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.address = address
        self.prefix = prefix

    def send(self, name, value, timestamp):
        try:
            msg = "%s%s %s %s" % (self.prefix, name, value, timestamp)
            self.sock.sendto(ensure_binary(msg), self.address)
        except OSError:
            log.exception("Error writing to carbon")


_carbon = None


def get_carbon():
    global _carbon
    if _carbon is not None:
        return _carbon
    settings = get_settings().carbon
    _carbon = CarbonSender((settings.host, settings.port), settings.prefix)
    return _carbon


def increment(name):
    if get_settings().carbon is None:
        return
    carbon = get_carbon()
    carbon.send(name, 1, int(time.time()))


def measure(name, value):
    if get_settings().carbon is None:
        return
    if not isinstance(value, (int, float)):
        raise TypeError("value %r should be a number" % value)
    carbon = get_carbon()
    carbon.send(name, value, int(time.time()))
