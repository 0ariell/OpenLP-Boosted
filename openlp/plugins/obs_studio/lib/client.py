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
The :mod:`~openlp.plugins.obs_studio.lib.client` module is a small, fast client of the obs-websocket v5 protocol
(built in OBS Studio 28 and newer).

It keeps one connection open for as long as OpenLP runs, reconnects by itself (with growing waits) when OBS is closed
or restarted, and sends several commands in one round trip (request batches), so a scene change plus a text update
reach OBS together. It lives in an asyncio loop of its own: nothing here ever waits for OBS in the GUI thread.
"""
import asyncio
import base64
import hashlib
import json
import logging
import uuid
from dataclasses import dataclass, replace

log = logging.getLogger(__name__)

SUBPROTOCOL = 'obswebsocket.json'
RPC_VERSION = 1
# What OBS tells us about: scene changes (4) and the outputs, recording and streaming (64)
EVENT_SUBSCRIPTIONS = 4 | 64
HELLO, IDENTIFY, IDENTIFIED, EVENT, REQUEST, REQUEST_RESPONSE, REQUEST_BATCH, REQUEST_BATCH_RESPONSE = \
    0, 1, 2, 5, 6, 7, 8, 9
AUTH_FAILED_CLOSE_CODE = 4009
RECONNECT_DELAYS = (1, 2, 4, 8, 15)
AUTH_RETRY_DELAY = 15
CONNECT_TIMEOUT = 3
REQUEST_TIMEOUT = 3


class ObsError(Exception):
    """
    OBS refused a command, or could not be reached.
    """
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ObsState:
    """
    What is known about OBS right now.
    """
    connected: bool = False
    scene: str = ''
    studio_mode: bool = False
    recording: bool = False
    streaming: bool = False
    version: str = ''
    error: str = ''


def auth_string(password, salt, challenge):
    """
    The answer to the authentication challenge of obs-websocket v5.
    """
    secret = base64.b64encode(hashlib.sha256((password + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()


class ObsClient(object):
    """
    A connection to OBS that stays up.

    :param str host: Where OBS runs
    :param int port: The obs-websocket port (4455 by default in OBS)
    :param str password: The password set in OBS (empty if none)
    :param on_change: ``on_change(ObsState)`` is called, in the loop's thread, whenever the state changes
    :param connect: The function that opens a WebSocket (``websockets.asyncio.client.connect`` by default)
    """
    def __init__(self, host='localhost', port=4455, password='', on_change=None, connect=None):
        self.host = host
        self.port = int(port)
        self.password = password or ''
        self.on_change = on_change
        if connect is None:
            from websockets.asyncio.client import connect
        self._connect = connect
        self.state = ObsState()
        self._ws = None
        self._pending = {}
        self._stopping = False
        self._wakeup = asyncio.Event()
        self.connected_event = asyncio.Event()

    # --- connection ---------------------------------------------------------------------------------------------

    async def run(self):
        """
        Keep the connection to OBS up until :meth:`stop` is called.
        """
        failures = 0
        while not self._stopping:
            delay = RECONNECT_DELAYS[min(failures, len(RECONNECT_DELAYS) - 1)]
            try:
                await self._session()
                failures = 0
            except ObsError as error:
                self._set_state(error=str(error), connected=False)
                delay = AUTH_RETRY_DELAY if error.code == AUTH_FAILED_CLOSE_CODE else delay
                failures += 1
            except (OSError, asyncio.TimeoutError, EOFError) as error:
                self._set_state(error=_explain_connection_error(error, self.host, self.port), connected=False)
                failures += 1
            except Exception as error:
                # Includes the WebSocket library's own errors; whatever it is, try again later
                log.debug('OBS connection ended: %r', error)
                self._set_state(error=_explain_connection_error(error, self.host, self.port), connected=False)
                failures += 1
            finally:
                self._fail_pending('The connection to OBS was lost')
                self._ws = None
                self.connected_event.clear()
                if self.state.connected:
                    self._set_state(connected=False)
            if self._stopping:
                break
            self._wakeup.clear()
            try:
                await asyncio.wait_for(self._wakeup.wait(), delay)
            except asyncio.TimeoutError:
                pass

    async def stop(self):
        """
        Close the connection and stop reconnecting.
        """
        self._stopping = True
        self._wakeup.set()
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                log.debug('Closing the OBS connection failed', exc_info=True)

    def reconnect_now(self):
        """
        Skip the wait before the next attempt (e.g. after the settings changed).
        """
        self._wakeup.set()

    async def wait_connected(self, timeout=CONNECT_TIMEOUT):
        """
        Wait until the connection is up. Returns whether it is.
        """
        try:
            await asyncio.wait_for(self.connected_event.wait(), timeout)
            return True
        except asyncio.TimeoutError:
            return False

    async def _session(self):
        from websockets.exceptions import ConnectionClosed
        uri = 'ws://{host}:{port}'.format(host=self.host, port=self.port)
        async with self._connect(uri, subprotocols=[SUBPROTOCOL], open_timeout=CONNECT_TIMEOUT, max_size=None,
                                 ping_interval=20, ping_timeout=10) as ws:
            try:
                await self._identify(ws)
                self._ws = ws
                reader = asyncio.ensure_future(self._read(ws))
                try:
                    await self._refresh_state()
                    self.connected_event.set()
                    await reader
                finally:
                    reader.cancel()
            except ConnectionClosed as closed:
                code = closed.rcvd.code if closed.rcvd else 0
                if code == AUTH_FAILED_CLOSE_CODE:
                    raise ObsError('OBS did not accept the password', AUTH_FAILED_CLOSE_CODE)
                raise

    async def _identify(self, ws):
        hello = json.loads(await asyncio.wait_for(ws.recv(), CONNECT_TIMEOUT))
        if hello.get('op') != HELLO:
            raise ObsError('This is not an obs-websocket server (is the port right?)')
        data = {'rpcVersion': RPC_VERSION, 'eventSubscriptions': EVENT_SUBSCRIPTIONS}
        challenge = hello['d'].get('authentication')
        if challenge:
            if not self.password:
                raise ObsError('OBS asks for a password: enter it in the OBS settings of OpenLP',
                               AUTH_FAILED_CLOSE_CODE)
            data['authentication'] = auth_string(self.password, challenge['salt'], challenge['challenge'])
        await ws.send(json.dumps({'op': IDENTIFY, 'd': data}))
        answer = json.loads(await asyncio.wait_for(ws.recv(), CONNECT_TIMEOUT))
        if answer.get('op') != IDENTIFIED:
            raise ObsError('OBS did not accept the connection')
        self._set_state(version=str(hello['d'].get('obsWebSocketVersion', '')), error='')

    async def _refresh_state(self):
        results = await self.batch([
            {'requestType': 'GetCurrentProgramScene'}, {'requestType': 'GetStudioModeEnabled'},
            {'requestType': 'GetRecordStatus'}, {'requestType': 'GetStreamStatus'}])
        scene, studio, record, stream = [result.get('responseData') or {} for result in results]
        self._set_state(connected=True, error='', scene=scene.get('currentProgramSceneName', ''),
                        studio_mode=bool(studio.get('studioModeEnabled')),
                        recording=bool(record.get('outputActive')), streaming=bool(stream.get('outputActive')))

    async def _read(self, ws):
        async for raw in ws:
            try:
                message = json.loads(raw)
            except ValueError:
                continue
            operation, data = message.get('op'), message.get('d', {})
            if operation in (REQUEST_RESPONSE, REQUEST_BATCH_RESPONSE):
                future = self._pending.pop(data.get('requestId'), None)
                if future is not None and not future.done():
                    future.set_result(data)
            elif operation == EVENT:
                self._on_event(data.get('eventType'), data.get('eventData') or {})

    def _on_event(self, event_type, data):
        if event_type == 'CurrentProgramSceneChanged':
            self._set_state(scene=data.get('sceneName', ''))
        elif event_type == 'StudioModeStateChanged':
            self._set_state(studio_mode=bool(data.get('studioModeEnabled')))
        elif event_type == 'RecordStateChanged':
            self._set_state(recording=bool(data.get('outputActive')))
        elif event_type == 'StreamStateChanged':
            self._set_state(streaming=bool(data.get('outputActive')))

    def _set_state(self, **changes):
        new_state = replace(self.state, **changes)
        if new_state == self.state:
            return
        self.state = new_state
        if self.on_change:
            try:
                self.on_change(new_state)
            except Exception:
                log.exception('The OBS state listener failed')

    # --- commands -----------------------------------------------------------------------------------------------

    async def _send(self, operation, data, timeout):
        if self._ws is None:
            raise ObsError('OBS is not connected')
        request_id = str(uuid.uuid4())
        data = dict(data, requestId=request_id)
        future = asyncio.get_running_loop().create_future()
        self._pending[request_id] = future
        try:
            await self._ws.send(json.dumps({'op': operation, 'd': data}))
            return await asyncio.wait_for(future, timeout)
        except asyncio.TimeoutError:
            raise ObsError('OBS did not answer in {seconds} seconds'.format(seconds=timeout))
        finally:
            self._pending.pop(request_id, None)

    async def request(self, request_type, data=None, timeout=REQUEST_TIMEOUT):
        """
        Send one command and return its ``responseData``. Raises :class:`ObsError` when OBS says no.
        """
        request = {'requestType': request_type}
        if data:
            request['requestData'] = data
        answer = await self._send(REQUEST, request, timeout)
        status = answer.get('requestStatus', {})
        if not status.get('result'):
            raise ObsError(status.get('comment') or '{type} failed'.format(type=request_type), status.get('code', 0))
        return answer.get('responseData') or {}

    async def batch(self, requests, timeout=REQUEST_TIMEOUT, halt_on_failure=False):
        """
        Send several commands in one round trip, run in order by OBS.

        :param list[dict] requests: ``{'requestType': ..., 'requestData': {...}}`` for each command
        :return list[dict]: The answers (``requestStatus``, ``responseData``) in the same order
        """
        if not requests:
            return []
        requests = [dict(request, requestId=str(uuid.uuid4())) for request in requests]
        answer = await self._send(REQUEST_BATCH, {'haltOnFailure': halt_on_failure, 'executionType': 0,
                                                  'requests': requests}, timeout)
        return answer.get('results', [])

    def _fail_pending(self, message):
        for future in list(self._pending.values()):
            if not future.done():
                future.set_exception(ObsError(message))
        self._pending.clear()


def _explain_connection_error(error, host, port):
    """
    Say what is wrong when OBS cannot be reached, in words the operator can act on.
    """
    if isinstance(error, ConnectionRefusedError):
        return ('OBS is not reachable at {host}:{port}. Open OBS and turn on Tools > WebSocket Server Settings > '
                'Enable WebSocket server.').format(host=host, port=port)
    if isinstance(error, (asyncio.TimeoutError, TimeoutError)):
        return 'OBS at {host}:{port} did not answer. Check the address and the firewall.'.format(host=host, port=port)
    if isinstance(error, OSError) and error.errno in (-2, -3, 8, 11001, 11002):
        return 'The address {host} was not found.'.format(host=host)
    return 'Could not connect to OBS at {host}:{port}: {error}'.format(host=host, port=port, error=error)
