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
A fake OBS Studio for the tests: speaks enough of obs-websocket v5 (hello, authentication, requests, request batches and
events) to test the OpenLP client and rules without a real OBS.
"""
import asyncio
import base64
import hashlib
import json

from websockets.asyncio.server import serve

from openlp.plugins.obs_studio.lib.client import auth_string


class FakeObs(object):
    """
    ``async with FakeObs(password='secret') as obs:`` starts it on a free port (``obs.port``). Every request it
    receives is appended to ``obs.requests`` as ``(requestType, requestData)``.
    """
    def __init__(self, password='', scenes=('Camera', 'Verse', 'Fullscreen', 'Waiting')):
        self.password = password
        self.scenes = list(scenes)
        self.scene = self.scenes[0]
        self.studio_mode = False
        self.requests = []
        self.connections = []
        self.failures = {}          # requestType -> (code, comment)
        self.salt = 'salty'
        self.challenge = 'challenge'
        self.server = None
        self.port = 0

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *exc):
        await self.stop()

    async def start(self, port=0):
        self.server = await serve(self._handle, '127.0.0.1', port, subprotocols=['obswebsocket.json'])
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self):
        self.server.close()
        await self.server.wait_closed()

    async def drop_connections(self):
        for connection in list(self.connections):
            await connection.close()

    async def emit(self, event_type, data):
        for connection in list(self.connections):
            await connection.send(json.dumps({'op': 5, 'd': {'eventType': event_type, 'eventIntent': 1,
                                                             'eventData': data}}))

    def names(self):
        return [name for name, _ in self.requests]

    async def _handle(self, ws):
        hello = {'obsWebSocketVersion': '5.5.0', 'rpcVersion': 1}
        if self.password:
            hello['authentication'] = {'challenge': self.challenge, 'salt': self.salt}
        await ws.send(json.dumps({'op': 0, 'd': hello}))
        identify = json.loads(await ws.recv())
        expected = auth_string(self.password, self.salt, self.challenge) if self.password else None
        if identify['d'].get('authentication') != expected:
            await ws.close(4009, 'Authentication failed.')
            return
        await ws.send(json.dumps({'op': 2, 'd': {'negotiatedRpcVersion': 1}}))
        self.connections.append(ws)
        try:
            async for raw in ws:
                message = json.loads(raw)
                if message['op'] == 6:
                    await ws.send(json.dumps({'op': 7, 'd': self._answer(message['d'])}))
                elif message['op'] == 8:
                    results = [self._answer(request) for request in message['d']['requests']]
                    await ws.send(json.dumps({'op': 9, 'd': {'requestId': message['d']['requestId'],
                                                             'results': results}}))
        finally:
            self.connections.remove(ws)

    def _answer(self, request):
        kind, data = request['requestType'], request.get('requestData') or {}
        self.requests.append((kind, data))
        status = {'result': True, 'code': 100}
        if kind in self.failures:
            code, comment = self.failures[kind]
            status = {'result': False, 'code': code, 'comment': comment}
            response = None
        else:
            response = self._respond(kind, data)
        answer = {'requestType': kind, 'requestId': request['requestId'], 'requestStatus': status}
        if response is not None:
            answer['responseData'] = response
        return answer

    def _respond(self, kind, data):
        if kind == 'GetCurrentProgramScene':
            return {'currentProgramSceneName': self.scene}
        if kind == 'GetStudioModeEnabled':
            return {'studioModeEnabled': self.studio_mode}
        if kind in ('GetRecordStatus', 'GetStreamStatus'):
            return {'outputActive': False}
        if kind == 'GetSceneList':
            return {'currentProgramSceneName': self.scene, 'scenes': [{'sceneName': name} for name in self.scenes]}
        if kind == 'GetInputList':
            return {'inputs': [{'inputName': 'Verse text', 'inputKind': 'text_ft2_source_v2'},
                               {'inputName': 'Overlay', 'inputKind': 'browser_source'}]}
        if kind == 'GetSceneTransitionList':
            return {'transitions': [{'transitionName': 'Fade'}, {'transitionName': 'Cut'}]}
        if kind == 'GetSceneItemId':
            return {'sceneItemId': 7}
        if kind == 'SetCurrentProgramScene':
            self.scene = data['sceneName']
        return {}


def expected_auth(password, salt='salty', challenge='challenge'):
    secret = base64.b64encode(hashlib.sha256((password + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()


async def wait_until(condition, timeout=3.0):
    """
    Wait for ``condition()`` to be true (polling), for tests.
    """
    end = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < end:
        if condition():
            return True
        await asyncio.sleep(0.01)
    return condition()
