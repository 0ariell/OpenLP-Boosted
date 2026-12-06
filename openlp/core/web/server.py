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
The :mod:`~openlp.core.web.server` module is the web server: one port for the pages, the API, the WebSocket and the
server-sent events.
"""
import asyncio
import hmac
import logging
import threading
from pathlib import Path

from aiohttp import web
from PySide6 import QtCore

from openlp.core.common.registry import Registry
from openlp.core.web.hub import ClientHub
from openlp.core.web.legacy import make_legacy_handler
from openlp.core.web.state import StateStore

log = logging.getLogger(__name__)

START_TIMEOUT = 5
STATIC_PATH = Path(__file__).parent / 'static'
KEEPALIVE_SECONDS = 15


def is_authorized(request):
    """
    Is the request allowed to read the live state? Always, unless the remote asks for a login; then it needs the token
    (``Authorization`` header, or ``?token=`` for the WebSocket and the events, which cannot set headers).
    """
    settings = Registry().get('settings_thread')
    if not settings.value('api/authentication enabled'):
        return True
    token = request.headers.get('Authorization', '') or request.query.get('token', '')
    try:
        expected = Registry().get('authentication_token')
    except KeyError:
        return False
    return hmac.compare_digest(str(token), str(expected))


def create_app(server, wsgi_app=None):
    """
    Build the aiohttp application: the fast native routes first, everything else goes to the existing API.

    :param WebServer server: Gives the routes the hub and the state
    :param wsgi_app: The Flask application with the rest of the API (default: openlp.core.api.app)
    """
    if wsgi_app is None:
        from openlp.core.api import app as wsgi_app

    async def health(request):
        return web.json_response({'ok': True, 'clients': len(server.hub), 'counter': server.state.counter})

    async def live_items(request):
        return web.Response(text=server.state.live_items_json, content_type='application/json')

    async def live_item(request):
        return web.Response(text=server.state.live_item_json, content_type='application/json')

    async def service_items(request):
        return web.Response(text=server.state.service_json, content_type='application/json')

    async def events(request):
        if not is_authorized(request):
            return web.Response(status=401)
        response = web.StreamResponse(headers={'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache',
                                               'X-Accel-Buffering': 'no', 'Access-Control-Allow-Origin': '*'})
        await response.prepare(request)
        queue = server.hub.add()
        server.streams.add(asyncio.current_task())
        try:
            while True:
                try:
                    text = await asyncio.wait_for(queue.get(), KEEPALIVE_SECONDS)
                    await response.write('data: {text}\n\n'.format(text=text).encode())
                except asyncio.TimeoutError:
                    await response.write(b': keep-alive\n\n')
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        finally:
            server.streams.discard(asyncio.current_task())
            server.hub.remove(queue)
        return response

    async def websocket(request):
        if not is_authorized(request):
            return web.Response(status=401)
        socket = web.WebSocketResponse(heartbeat=20)
        await socket.prepare(request)
        queue = server.hub.add()
        server.streams.add(asyncio.current_task())

        async def send():
            while True:
                await socket.send_str(await queue.get())

        sender = asyncio.ensure_future(send())
        try:
            async for _ in socket:
                pass
        except asyncio.CancelledError:
            pass
        finally:
            sender.cancel()
            server.streams.discard(asyncio.current_task())
            server.hub.remove(queue)
        return socket

    async def overlay(request):
        # The page for the Browser Source of OBS: the verse or the lyrics, big and on a transparent background
        return web.FileResponse(STATIC_PATH / 'overlay.html', headers={'Cache-Control': 'no-cache'})

    app = web.Application()
    app.router.add_get('/health', health)
    app.router.add_get('/obs/overlay', overlay)
    app.router.add_get('/events', events)
    app.router.add_get('/ws', websocket)
    # The same answers as the existing API gives for the three things every remote asks for all the time, but without
    # reading Qt from a web thread
    app.router.add_get('/api/v2/controller/live-items', live_items)
    app.router.add_get('/api/v2/controller/live-item', live_item)
    app.router.add_get('/api/v2/service/items', service_items)
    # Everything else (the rest of the API, the pages) is answered by the existing application
    app.router.add_route('*', '/{tail:.*}', make_legacy_handler(wsgi_app))
    return app


class WebServer(QtCore.QObject):
    """
    Runs the web server in its own thread and tells the rest of OpenLP what it is doing.

    ``start()`` returns whether the server is up; when it is not, :attr:`error` says why in words the user can act on
    (typically "the port is in use").
    """
    status_changed = QtCore.Signal(bool, str)

    def __init__(self, parent=None, wsgi_app=None):
        super().__init__(parent)
        self.hub = ClientHub()
        self.state = StateStore(publish=self.publish)
        self.wsgi_app = wsgi_app
        self.host = ''
        self.port = 0
        self.error = ''
        self.running = False
        self._thread = None
        self._loop = None
        self._stop = None
        self._ready = threading.Event()
        self.streams = set()  # the event streams and WebSockets that are open (used only in the server's loop)

    def start(self, host, port):
        """
        Start serving. Does nothing when the server is already running.

        :return bool: True if the server is listening
        """
        if self.running:
            return True
        self.host, self.port, self.error = host, int(port), ''
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, name='web_server', daemon=True)
        self._thread.start()
        if not self._ready.wait(START_TIMEOUT):
            self.error = 'The web server did not start in {seconds} seconds.'.format(seconds=START_TIMEOUT)
        self.running = not self.error
        if self.running:
            self.state.attach()
            log.info('Web server listening on %s:%s', self.host, self.port)
        else:
            log.warning('Web server could not start: %s', self.error)
        self.status_changed.emit(self.running, self.error)
        return self.running

    def stop(self):
        """
        Stop serving and wait for the thread.
        """
        self.state.detach()
        if self._loop is not None and self._stop is not None and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._stop.set)
        if self._thread is not None:
            self._thread.join(timeout=START_TIMEOUT)
        self._thread = None
        self.running = False
        self.status_changed.emit(False, '')

    def publish(self, text):
        """
        Send the state to every connected browser. Called in the GUI thread; the work happens in the server's loop.
        """
        if self._loop is not None and self._loop.is_running():
            self._loop.call_soon_threadsafe(self.hub.broadcast, text)
        else:
            self.hub.latest = text

    def _run(self):
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._serve())
        except Exception as error:
            log.exception('The web server stopped')
            self.error = self.error or str(error)
            self._ready.set()
        finally:
            loop.close()
            self._loop = None

    async def _serve(self):
        self._stop = asyncio.Event()
        runner = web.AppRunner(create_app(self, self.wsgi_app), access_log=None, shutdown_timeout=1)
        await runner.setup()
        site = web.TCPSite(runner, self.host, self.port)
        try:
            await site.start()
        except OSError as error:
            self.error = explain_bind_error(error, self.host, self.port)
            self._ready.set()
            await runner.cleanup()
            return
        self._ready.set()
        await self._stop.wait()
        # Phones keep their event stream open for ever: end those first, or the shutdown waits for them
        for task in list(self.streams):
            task.cancel()
        await runner.cleanup()


def explain_bind_error(error, host, port):
    """
    Say what is wrong when the server cannot listen, and what to do about it.
    """
    from openlp.core.common.i18n import translate
    code = getattr(error, 'errno', None)
    if code in (98, 10048, 48):
        return translate('OpenLP.WebServer', 'Port {port} is already in use by another program (or another OpenLP). '
                                             'Close it, or choose another port in Settings > Remote Interface.'
                         ).format(port=port)
    if code in (13, 10013):
        return translate('OpenLP.WebServer', 'The system does not allow OpenLP to use port {port}. Choose a port '
                                             'above 1024 in Settings > Remote Interface.').format(port=port)
    if code in (99, 10049):
        return translate('OpenLP.WebServer', 'The address {host} does not belong to this computer. Use 0.0.0.0 '
                                             '(all addresses) in Settings > Remote Interface.').format(host=host)
    return translate('OpenLP.WebServer', 'The web server could not start: {error}').format(error=error)
