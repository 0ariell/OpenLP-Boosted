# -*- coding: utf-8 -*-

##########################################################################
# OpenLP - Open Source Lyrics Projection                                 #
# ---------------------------------------------------------------------- #
# Copyright (c) 2008 OpenLP Developers                                   #
# ---------------------------------------------------------------------- #
# This program is free software: you can redistribute it and/or modify   #
# it under the terms of the GNU General Public License as published by   #
# the Free Software Foundation, either version 3 of the License, or      #
# (at your option) any later version.                                    #
#                                                                        #
# This program is distributed in the hope that it will be useful,        #
# but WITHOUT ANY WARRANTY; without even the implied warranty of         #
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the          #
# GNU General Public License for more details.                           #
#                                                                        #
# You should have received a copy of the GNU General Public License      #
# along with this program.  If not, see <https://www.gnu.org/licenses/>. #
##########################################################################
"""
The :mod:`~openlp.core.web.diagnostics` module answers "why can't my phone open the remote?".

It checks, one by one, what has to be true for a phone on the same network to open the remote, and for each thing that
is not, says in plain words what to do.
"""
import json
import logging
import sys
import urllib.request
from dataclasses import dataclass

from openlp.core.common import get_network_interfaces
from openlp.core.common.i18n import translate

log = logging.getLogger(__name__)

LOOPBACK = ('127.0.0.1', 'localhost', '::1')
ZERO_URL = '0.0.0.0'
REQUEST_TIMEOUT = 2


@dataclass
class Check:
    """
    One check of the diagnostic.

    :param str name: What was checked
    :param bool | None ok: True (fine), False (a problem) or None (only information)
    :param str detail: What was found
    :param str fix: What to do about it (when there is a problem)
    """
    name: str
    ok: bool | None
    detail: str
    fix: str = ''


def local_addresses():
    """
    The addresses of this computer on its networks, as ``[(interface name, ip)]``.
    """
    try:
        return [(name, data['ip']) for name, data in get_network_interfaces().items() if data.get('ip')]
    except Exception:
        log.exception('Could not list the network interfaces')
        return []


def firewall_hint(port):
    """
    How to open the port in the firewall of this system.
    """
    if sys.platform.startswith('win'):
        return translate('OpenLP.WebDiagnostics',
                         'Windows may ask to allow OpenLP on private networks: answer Allow. Or add an inbound rule '
                         'for TCP port {port} in Windows Defender Firewall.').format(port=port)
    if sys.platform == 'darwin':
        return translate('OpenLP.WebDiagnostics',
                         'macOS may ask to allow incoming connections for OpenLP: answer Allow.')
    return translate('OpenLP.WebDiagnostics',
                     'If the phone cannot connect, open the port: sudo ufw allow {port}/tcp '
                     '(or the same in firewalld).').format(port=port)


def ask_health(port, host='127.0.0.1'):
    """
    Ask the server for /health, like a browser would. Returns the answer, or None when nobody answers.
    """
    try:
        with urllib.request.urlopen('http://{host}:{port}/health'.format(host=host, port=port),
                                    timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except (OSError, ValueError):
        return None


def run_diagnostics(server, host, port, addresses=None, health=ask_health):
    """
    Run all the checks.

    :param server: The :class:`~openlp.core.web.server.WebServer`
    :param str host: The address the server is set to listen on
    :param int port: The port
    :param list addresses: ``[(name, ip)]`` of this computer (default: look them up)
    :param health: ``health(port)``: asks the server for /health
    :return list[Check]:
    """
    checks = []
    if server is not None and server.running:
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Server'), True,
                            translate('OpenLP.WebDiagnostics', 'Running on port {port}').format(port=port)))
    else:
        reason = getattr(server, 'error', '') if server is not None else ''
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Server'), False,
                            reason or translate('OpenLP.WebDiagnostics', 'Not running'),
                            translate('OpenLP.WebDiagnostics',
                                      'Restart OpenLP. If it says the port is in use, close the other program that '
                                      'uses it.')))
        return checks
    answer = health(port)
    if answer and answer.get('ok'):
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Answers requests'), True,
                            translate('OpenLP.WebDiagnostics', 'This computer can open its own remote')))
    else:
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Answers requests'), False,
                            translate('OpenLP.WebDiagnostics', 'The server did not answer'),
                            translate('OpenLP.WebDiagnostics', 'Restart OpenLP.')))
    if host in LOOPBACK:
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Reachable from other devices'), False,
                            translate('OpenLP.WebDiagnostics', 'The address is {host}: only this computer can connect'
                                      ).format(host=host),
                            translate('OpenLP.WebDiagnostics',
                                      'Set the address to 0.0.0.0 in Settings > Remote Interface.')))
    else:
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Reachable from other devices'), True,
                            translate('OpenLP.WebDiagnostics', 'Listening on {host}').format(host=host)))
    addresses = local_addresses() if addresses is None else addresses
    if addresses:
        urls = ['{name}: http://{ip}:{port}/boosted'.format(name=name, ip=ip, port=port) for name, ip in addresses]
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Addresses to try on the phone'), None,
                            '\n'.join(urls),
                            translate('OpenLP.WebDiagnostics',
                                      'The phone must be on the same Wi-Fi as this computer. If there are several '
                                      'addresses, use the one of the Wi-Fi/Ethernet network (not VPN or Docker).')))
    else:
        checks.append(Check(translate('OpenLP.WebDiagnostics', 'Network'), False,
                            translate('OpenLP.WebDiagnostics', 'No network address found'),
                            translate('OpenLP.WebDiagnostics', 'Connect this computer to the network.')))
    checks.append(Check(translate('OpenLP.WebDiagnostics', 'Firewall'), None,
                        translate('OpenLP.WebDiagnostics', 'OpenLP cannot see the firewall from the inside'),
                        firewall_hint(port)))
    return checks


def format_report(checks):
    """
    The checks as text for a message box.
    """
    lines = []
    for check in checks:
        mark = {True: '✓', False: '✗', None: 'ℹ'}[check.ok]
        lines.append('{mark} {name}: {detail}'.format(mark=mark, name=check.name, detail=check.detail))
        if check.fix:
            lines.append('    → {fix}'.format(fix=check.fix))
    return '\n'.join(lines)
