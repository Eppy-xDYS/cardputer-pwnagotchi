"""Example custom plugin: logs every captured handshake.

Install: copy to /usr/local/share/pwnagotchi/custom-plugins/ (see README "Plugins").
Enable in /etc/pwnagotchi/config.toml:

    [main.plugins.handshake_logger]
    enabled = true
"""
import logging

import pwnagotchi.plugins as plugins


class HandshakeLogger(plugins.Plugin):
    __author__ = 'cardputer-pwnagotchi'
    __version__ = '0.1.0'
    __license__ = 'GPL3'
    __description__ = 'Logs each captured handshake to the pwnagotchi journal'

    def on_loaded(self):
        logging.info("[handshake_logger] loaded, options=%s", self.options)

    def on_handshake(self, agent, filename, access_point, client_station):
        ssid = access_point.get('hostname', '?') if isinstance(access_point, dict) else '?'
        mac = client_station.get('mac', '?') if isinstance(client_station, dict) else '?'
        logging.info("[handshake_logger] handshake ssid=%s client=%s file=%s", ssid, mac, filename)
