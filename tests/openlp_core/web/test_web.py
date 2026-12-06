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
Package to test the :mod:`~openlp.core.web` package: a real server on a free port, talked to like a browser would.
"""
import asyncio
import json
import socket
from unittest.mock import MagicMock

import pytest
from aiohttp import ClientSession, WSMsgType
from flask import Flask, jsonify, request

from openlp.core.common.registry import Registry
from openlp.core.web.diagnostics import Check, format_report, run_diagnostics
from openlp.core.web.hub import ClientHub
from openlp.core.web.server import WebServer, explain_bind_error


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def legacy_app():
    app = Flask(__name__)

    @app.route('/api/v2/core/system')
    def system():
        return jsonify({'legacy': True})

    @app.route('/api/v2/echo', methods=['POST'])
    def echo():
        return jsonify({'got': request.json}), 201

    return app


@pytest.fixture
def server(settings, registry):
    """A running web server on a free port, with a Flask application standing in for the existing API"""
    web_server = WebServer(wsgi_app=legacy_app())
    port = free_port()
    assert web_server.start('127.0.0.1', port)
    web_server.test_port = port
    yield web_server
    web_server.stop()


def run(coroutine):
    return asyncio.new_event_loop().run_until_complete(coroutine)


def test_health_and_native_state(server):
    async def go():
        async with ClientSession() as session:
            base = 'http://127.0.0.1:{port}'.format(port=server.test_port)
            async with session.get(base + '/health') as response:
                assert (await response.json())['ok'] is True
            async with session.get(base + '/api/v2/service/items') as response:
                assert await response.json() == []
            async with session.get(base + '/api/v2/controller/live-items') as response:
                assert await response.json() == {}
    run(go())


def test_existing_api_is_served_through_the_adapter(server):
    async def go():
        async with ClientSession() as session:
            base = 'http://127.0.0.1:{port}'.format(port=server.test_port)
            async with session.get(base + '/api/v2/core/system') as response:
                assert response.status == 200 and await response.json() == {'legacy': True}
            async with session.post(base + '/api/v2/echo', json={'a': 1}) as response:
                assert response.status == 201 and await response.json() == {'got': {'a': 1}}
            async with session.get(base + '/nothing-here') as response:
                assert response.status == 404
    run(go())


def test_state_is_pushed_over_websocket_and_events(server):
    async def go():
        base = 'http://127.0.0.1:{port}'.format(port=server.test_port)
        async with ClientSession() as session:
            async with session.ws_connect(base + '/ws') as socket_:
                await asyncio.get_running_loop().run_in_executor(
                    None, server.publish, json.dumps({'counter': 7, 'display': 'blank'}))
                counters = []
                while 7 not in counters:
                    message = await asyncio.wait_for(socket_.receive(), 3)
                    assert message.type == WSMsgType.TEXT
                    counters.append(json.loads(message.data)['counter'])
                # The state the server already had, then the new one
            # A client that connects later gets the latest state straight away
            async with session.get(base + '/events') as response:
                line = await asyncio.wait_for(response.content.readline(), 3)
                assert line.startswith(b'data: ') and json.loads(line[6:])['display'] == 'blank'
    run(go())


def test_login_is_required_for_push_when_authentication_is_on(server, settings):
    settings.setValue('api/authentication enabled', True)
    Registry().register('authentication_token', 'secret')

    async def go():
        base = 'http://127.0.0.1:{port}'.format(port=server.test_port)
        async with ClientSession() as session:
            async with session.get(base + '/events') as response:
                assert response.status == 401
            async with session.get(base + '/events', params={'token': 'secret'}) as response:
                assert response.status == 200
    run(go())


def test_port_in_use_is_explained(settings, registry):
    port = free_port()
    with socket.socket() as blocker:
        blocker.bind(('127.0.0.1', port))
        blocker.listen()
        web_server = WebServer(wsgi_app=legacy_app())
        assert web_server.start('127.0.0.1', port) is False
    assert 'already in use' in web_server.error and str(port) in web_server.error
    assert web_server.running is False


def test_stop_and_start_again(settings, registry):
    web_server = WebServer(wsgi_app=legacy_app())
    port = free_port()
    assert web_server.start('127.0.0.1', port)
    web_server.stop()
    assert not web_server.running
    assert web_server.start('127.0.0.1', port)
    web_server.stop()


def test_stop_is_quick_while_a_phone_is_listening(settings, registry):
    import threading
    import time
    import urllib.request
    web_server = WebServer(wsgi_app=legacy_app())
    port = free_port()
    assert web_server.start('127.0.0.1', port)

    def listen():
        try:
            with urllib.request.urlopen('http://127.0.0.1:{port}/events'.format(port=port), timeout=10) as stream:
                for _ in stream:
                    pass
        except Exception:
            pass
    threading.Thread(target=listen, daemon=True).start()
    time.sleep(0.5)
    started = time.monotonic()
    web_server.stop()
    assert time.monotonic() - started < 2
    # the old server is really gone: the port can be taken again
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # on Linux this still fails if anyone listens
        probe.bind(('127.0.0.1', port))
        probe.listen()


def test_explain_bind_error():
    assert 'already in use' in explain_bind_error(OSError(98, 'x'), '0.0.0.0', 4316)
    assert 'above 1024' in explain_bind_error(OSError(13, 'x'), '0.0.0.0', 80)
    assert '0.0.0.0' in explain_bind_error(OSError(99, 'x'), '10.9.9.9', 4316)
    assert 'boom' in explain_bind_error(OSError(1, 'boom'), '0.0.0.0', 4316)


def test_hub_keeps_only_the_latest_for_slow_clients():
    async def go():
        hub = ClientHub()
        queue = hub.add()
        for number in range(40):
            hub.broadcast(str(number))
        items = []
        while not queue.empty():
            items.append(queue.get_nowait())
        assert items[-1] == '39' and len(items) <= 16
        assert hub.latest == '39'
        late = hub.add()
        assert late.get_nowait() == '39'
        hub.remove(queue)
        hub.remove(late)
        assert len(hub) == 0
    run(go())


def test_diagnostics_all_good():
    server = MagicMock(running=True, error='')
    checks = run_diagnostics(server, '0.0.0.0', 4316, addresses=[('wlan0', '192.168.1.20')],
                             health=lambda port: {'ok': True})
    assert [check.ok for check in checks] == [True, True, True, None, None]
    assert 'http://192.168.1.20:4316/boosted' in checks[3].detail


def test_diagnostics_not_running_and_loopback_only():
    down = run_diagnostics(MagicMock(running=False, error='Port 4316 is already in use'), '0.0.0.0', 4316)
    assert len(down) == 1 and down[0].ok is False and 'already in use' in down[0].detail
    local = run_diagnostics(MagicMock(running=True, error=''), '127.0.0.1', 4316, addresses=[],
                            health=lambda port: None)
    by_name = {check.name: check for check in local}
    assert by_name['Answers requests'].ok is False
    assert by_name['Reachable from other devices'].ok is False
    assert by_name['Network'].ok is False


def test_format_report():
    text = format_report([Check('Server', True, 'Running'), Check('Firewall', False, 'blocked', 'open the port')])
    assert '✓ Server: Running' in text and '✗ Firewall: blocked' in text and '→ open the port' in text


def test_obs_overlay_page_is_served(server):
    async def go():
        async with ClientSession() as session:
            base = 'http://127.0.0.1:{port}'.format(port=server.test_port)
            async with session.get(base + '/obs/overlay?mode=lower') as response:
                body = await response.text()
                assert response.status == 200 and response.content_type == 'text/html'
                assert 'EventSource' in body and 'background: transparent' in body
    run(go())
