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
Package to test the :mod:`~openlp.plugins.obs_studio.lib.client` module against a fake OBS.
"""
import asyncio

import pytest

from openlp.plugins.obs_studio.lib.client import ObsClient, ObsError, auth_string
from tests.openlp_plugins.obs_studio.fake_obs import FakeObs, expected_auth, wait_until


def run(coroutine):
    return asyncio.new_event_loop().run_until_complete(coroutine)


def test_auth_string_matches_the_protocol():
    assert auth_string('secret', 'salty', 'challenge') == expected_auth('secret')


def test_connects_without_password_and_reads_state():
    async def go():
        async with FakeObs() as obs:
            states = []
            client = ObsClient('127.0.0.1', obs.port, on_change=states.append)
            task = asyncio.ensure_future(client.run())
            assert await client.wait_connected()
            assert client.state.connected and client.state.scene == 'Camera' and client.state.version == '5.5.0'
            assert states[-1].connected
            await client.stop()
            await asyncio.wait_for(task, 3)
    run(go())


def test_connects_with_password():
    async def go():
        async with FakeObs(password='secret') as obs:
            client = ObsClient('127.0.0.1', obs.port, 'secret')
            task = asyncio.ensure_future(client.run())
            assert await client.wait_connected()
            await client.stop()
            await asyncio.wait_for(task, 3)
    run(go())


def test_wrong_or_missing_password_is_explained():
    async def go():
        async with FakeObs(password='secret') as obs:
            for password in ('wrong', ''):
                client = ObsClient('127.0.0.1', obs.port, password)
                task = asyncio.ensure_future(client.run())
                assert await wait_until(lambda: client.state.error)
                assert not client.state.connected
                assert 'password' in client.state.error
                await client.stop()
                await asyncio.wait_for(task, 3)
    run(go())


def test_obs_not_running_is_explained_and_retried():
    async def go():
        async with FakeObs() as obs:
            port = obs.port
        client = ObsClient('127.0.0.1', port)
        task = asyncio.ensure_future(client.run())
        assert await wait_until(lambda: client.state.error)
        assert 'Enable WebSocket server' in client.state.error
        await client.stop()
        await asyncio.wait_for(task, 3)
    run(go())


def test_requests_batches_and_errors():
    async def go():
        async with FakeObs() as obs:
            client = ObsClient('127.0.0.1', obs.port)
            task = asyncio.ensure_future(client.run())
            assert await client.wait_connected()
            data = await client.request('GetSceneList')
            assert [scene['sceneName'] for scene in data['scenes']] == obs.scenes
            results = await client.batch([
                {'requestType': 'SetCurrentProgramScene', 'requestData': {'sceneName': 'Verse'}},
                {'requestType': 'SetInputSettings',
                 'requestData': {'inputName': 'Text', 'inputSettings': {'text': 'x'}}}])
            assert [result['requestStatus']['result'] for result in results] == [True, True]
            assert obs.scene == 'Verse'
            obs.failures['SetCurrentProgramScene'] = (600, 'No scene was found by that name.')
            with pytest.raises(ObsError) as error:
                await client.request('SetCurrentProgramScene', {'sceneName': 'Nope'})
            assert 'No scene' in str(error.value) and error.value.code == 600
            await client.stop()
            await asyncio.wait_for(task, 3)
    run(go())


def test_events_update_the_state():
    async def go():
        async with FakeObs() as obs:
            client = ObsClient('127.0.0.1', obs.port)
            task = asyncio.ensure_future(client.run())
            assert await client.wait_connected()
            await obs.emit('CurrentProgramSceneChanged', {'sceneName': 'Fullscreen'})
            await obs.emit('RecordStateChanged', {'outputActive': True})
            assert await wait_until(lambda: client.state.scene == 'Fullscreen' and client.state.recording)
            await client.stop()
            await asyncio.wait_for(task, 3)
    run(go())


def test_reconnects_after_obs_restarts_and_commands_fail_fast_meanwhile():
    async def go():
        obs = FakeObs()
        await obs.start()
        client = ObsClient('127.0.0.1', obs.port)
        task = asyncio.ensure_future(client.run())
        assert await client.wait_connected()
        port = obs.port
        await obs.stop()
        await obs.drop_connections()
        assert await wait_until(lambda: not client.state.connected)
        with pytest.raises(ObsError):
            await client.request('GetSceneList')
        # OBS comes back on the same port
        again = FakeObs()
        await again.start(port)
        client.reconnect_now()
        assert await wait_until(lambda: client.state.connected, timeout=5)
        await client.stop()
        await asyncio.wait_for(task, 3)
        await again.stop()
    run(go())
