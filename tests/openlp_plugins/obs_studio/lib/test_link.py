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
Package to test the :mod:`~openlp.plugins.obs_studio.lib.link` module against a fake OBS.
"""
import asyncio

from openlp.core.live_events import LiveEvent
from openlp.plugins.obs_studio.lib.client import ObsClient
from openlp.plugins.obs_studio.lib.link import Executor
from openlp.plugins.obs_studio.lib.rules import PREVIOUS, Action, Rule, build_plan
from tests.openlp_plugins.obs_studio.fake_obs import FakeObs, wait_until


def run(coroutine):
    return asyncio.new_event_loop().run_until_complete(coroutine)


def verse_event(**kwargs):
    values = dict(kind='item', item_type='bible', text='For God so loved the world', reference='John 3:16',
                  title='John 3:16', row=0, count=1)
    values.update(kwargs)
    return LiveEvent(**values)


def verse_rule(**kwargs):
    values = dict(name='verse', item_types=['bible'], actions=[
        Action('scene', scene='Verse'), Action('text', source='Verse text', template='{text} — {reference}')])
    values.update(kwargs)
    return Rule(**values)


async def connected(obs):
    logs = []
    client = ObsClient('127.0.0.1', obs.port)
    task = asyncio.ensure_future(client.run())
    assert await client.wait_connected()
    return client, Executor(client, on_log=logs.append), task, logs


async def finish(client, task):
    await client.stop()
    await asyncio.wait_for(task, 3)


def test_text_is_set_before_the_scene_changes():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(), verse_event()))
            assert await wait_until(lambda: 'SetCurrentProgramScene' in obs.names())
            names = obs.names()
            assert names.index('SetInputSettings') < names.index('SetCurrentProgramScene')
            text_request = [data for name, data in obs.requests if name == 'SetInputSettings'][0]
            expected_text = 'For God so loved the world — John 3:16'
            assert text_request == {'inputName': 'Verse text', 'inputSettings': {'text': expected_text},
                                    'overlay': True}
            assert obs.scene == 'Verse'
            await finish(client, task)
    run(go())


def test_same_text_is_not_sent_twice():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            for _ in range(2):
                executor.submit(build_plan(verse_rule(), verse_event()))
                await asyncio.sleep(0.1)
            assert obs.names().count('SetInputSettings') == 1
            await finish(client, task)
    run(go())


def test_goes_back_to_the_previous_scene_after_the_time():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(revert_after_s=1), verse_event()))
            assert await wait_until(lambda: obs.scene == 'Verse')
            await obs.emit('CurrentProgramSceneChanged', {'sceneName': 'Verse'})
            assert await wait_until(lambda: client.state.scene == 'Verse')
            assert await wait_until(lambda: obs.scene == 'Camera', timeout=3)
            await finish(client, task)
    run(go())


def test_does_not_go_back_when_the_operator_changed_the_scene():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(revert_after_s=1), verse_event()))
            assert await wait_until(lambda: obs.scene == 'Verse')
            await obs.emit('CurrentProgramSceneChanged', {'sceneName': 'Waiting'})
            obs.scene = 'Waiting'
            assert await wait_until(lambda: client.state.scene == 'Waiting')
            await asyncio.sleep(1.4)
            assert obs.scene == 'Waiting'
            assert any('not going back' in line for line in logs)
            await finish(client, task)
    run(go())


def test_a_new_plan_cancels_the_pending_return():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(revert_after_s=1), verse_event()))
            assert await wait_until(lambda: obs.scene == 'Verse')
            await asyncio.sleep(0.3)
            executor.submit(build_plan(verse_rule(name='second'), verse_event(text='Another verse')))
            await asyncio.sleep(1.4)
            assert obs.scene == 'Verse'
            await finish(client, task)
    run(go())


def test_delay_and_cancel():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(delay_ms=300), verse_event()))
            await asyncio.sleep(0.1)
            assert 'SetCurrentProgramScene' not in obs.names()
            executor.cancel()
            await asyncio.sleep(0.4)
            assert 'SetCurrentProgramScene' not in obs.names()
            executor.submit(build_plan(verse_rule(delay_ms=100), verse_event()))
            assert await wait_until(lambda: obs.scene == 'Verse')
            await finish(client, task)
    run(go())


def test_previous_scene_action_returns_to_the_base_scene():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(), verse_event()))
            assert await wait_until(lambda: obs.scene == 'Verse')
            back = Rule(name='back', triggers=['show'], actions=[Action('scene', scene=PREVIOUS)])
            executor.submit(build_plan(back, verse_event(kind='hide')))
            assert await wait_until(lambda: obs.scene == 'Camera')
            await finish(client, task)
    run(go())


def test_studio_mode_uses_the_preview_and_a_transition():
    async def go():
        async with FakeObs() as obs:
            obs.studio_mode = True
            client, executor, task, logs = await connected(obs)
            rule = verse_rule(actions=[Action('scene', scene='Verse', transition='Fade', duration=250)])
            executor.submit(build_plan(rule, verse_event()))
            assert await wait_until(lambda: 'TriggerStudioModeTransition' in obs.names())
            assert obs.names() == ['GetCurrentProgramScene', 'GetStudioModeEnabled', 'GetRecordStatus',
                                   'GetStreamStatus', 'SetCurrentSceneTransition',
                                   'SetCurrentSceneTransitionDuration', 'SetCurrentPreviewScene',
                                   'TriggerStudioModeTransition']
            await finish(client, task)
    run(go())


def test_source_visibility_and_recording_actions():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            rule = verse_rule(actions=[Action('item_visible', scene='Verse', source='Logo', visible=False),
                                       Action('record', mode='chapter'), Action('refresh_browser', source='Overlay')])
            executor.submit(build_plan(rule, verse_event()))
            assert await wait_until(lambda: 'CreateRecordChapter' in obs.names())
            visible = [data for name, data in obs.requests if name == 'SetSceneItemEnabled'][0]
            assert visible == {'sceneName': 'Verse', 'sceneItemId': 7, 'sceneItemEnabled': False}
            assert 'PressInputPropertiesButton' in obs.names()
            await finish(client, task)
    run(go())


def test_obs_errors_are_reported_and_do_not_raise():
    async def go():
        async with FakeObs() as obs:
            obs.failures['SetCurrentProgramScene'] = (600, 'No scene was found by that name.')
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(), verse_event()))
            assert await wait_until(lambda: any('No scene' in line for line in logs))
            await finish(client, task)
    run(go())


def test_commands_are_skipped_while_obs_is_not_connected():
    async def go():
        logs = []
        client = ObsClient('127.0.0.1', 9)
        executor = Executor(client, on_log=logs.append)
        executor.submit(build_plan(verse_rule(), verse_event()))
        assert await wait_until(lambda: logs)
        assert 'not connected' in logs[0]
    run(go())


def test_several_matching_rules_all_run():
    async def go():
        async with FakeObs() as obs:
            client, executor, task, logs = await connected(obs)
            lower = verse_rule(name='lower', stop=False, actions=[Action('text', source='Lower', template='{title}')])
            executor.submit([build_plan(lower, verse_event()), build_plan(verse_rule(), verse_event())])
            assert await wait_until(lambda: obs.scene == 'Verse')
            sources = [data['inputName'] for name, data in obs.requests if name == 'SetInputSettings']
            assert sources == ['Lower', 'Verse text']
            await finish(client, task)
    run(go())


def test_a_refused_text_is_sent_again_next_time():
    async def go():
        async with FakeObs() as obs:
            obs.failures['SetInputSettings'] = (600, 'No source was found by the name of Verse text.')
            client, executor, task, logs = await connected(obs)
            executor.submit(build_plan(verse_rule(), verse_event()))
            assert await wait_until(lambda: any('No source' in line for line in logs))
            del obs.failures['SetInputSettings']
            executor.submit(build_plan(verse_rule(), verse_event()))
            assert await wait_until(lambda: obs.names().count('SetInputSettings') == 2)
            await finish(client, task)
    run(go())
