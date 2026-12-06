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
The :mod:`~openlp.plugins.obs_studio.lib.link` module joins OpenLP and OBS.

:class:`ObsLink` listens to the live events of OpenLP (in the GUI thread, where it only decides what to do: that is
quick) and hands the commands to an :class:`Executor` that runs in a thread of its own, together with the connection to
OBS. The GUI never waits for OBS.
"""
import asyncio
import logging
import threading
import time
from collections import deque

from PySide6 import QtCore

from openlp.core.common.registry import Registry
from openlp.plugins.obs_studio.lib.client import ObsClient, ObsError, ObsState
from openlp.plugins.obs_studio.lib.rules import PREVIOUS, RuleEngine

log = logging.getLogger(__name__)

START_TIMEOUT = 5
RECORD_REQUESTS = {'start': 'StartRecord', 'stop': 'StopRecord', 'toggle': 'ToggleRecord',
                   'chapter': 'CreateRecordChapter'}
STREAM_REQUESTS = {'start': 'StartStream', 'stop': 'StopStream', 'toggle': 'ToggleStream'}
LOG_SIZE = 200


class Executor(object):
    """
    Carries out the plans of the rules in OBS. Lives in the thread of the OBS connection.

    It makes sure the text is in place *before* the scene changes (so the first frame is already right), waits for the
    delay of the rule, and puts OBS back to where it was after the time of the rule - unless the operator changed the
    scene by hand in the meantime, which it respects.
    """
    def __init__(self, client, on_log=None):
        self.client = client
        self.on_log = on_log or (lambda message: None)
        self.base_scene = None      # The scene OBS had before OpenLP changed it
        self.ours = ''              # The last scene OpenLP asked for
        self._task = None
        self._revert = None
        self._item_ids = {}
        self._last_text = {}

    def submit(self, plans):
        """
        Run one plan, or the plans of several matching rules in order. Newer plans replace any that are still waiting
        (their delay or their return to the old scene).
        """
        if not isinstance(plans, (list, tuple)):
            plans = [plans]
        self.cancel()
        self._task = asyncio.ensure_future(self._run_all(list(plans)))

    async def _run_all(self, plans):
        for plan in plans:
            await self._run(plan)

    def cancel(self):
        if self._task is not None and not self._task.done():
            self._task.cancel()
        if self._revert is not None:
            self._revert.cancel()
            self._revert = None

    async def _run(self, plan):
        try:
            if plan.delay_ms:
                await asyncio.sleep(plan.delay_ms / 1000)
            if not self.client.state.connected:
                self.on_log('OBS is not connected: "{rule}" was skipped'.format(rule=plan.rule))
                return
            requests = await self.build_requests(plan)
            if not requests:
                return
            try:
                results = await self.client.batch(requests)
            except ObsError:
                self._last_text.clear()  # nothing is known to have arrived: send the texts again next time
                raise
            failed = [result for result in results if not result.get('requestStatus', {}).get('result', True)]
            if any(result.get('requestType') == 'SetInputSettings' for result in failed):
                self._last_text.clear()
            for result in failed:
                self.on_log('OBS said no to {type}: {comment}'.format(
                    type=result.get('requestType'), comment=result.get('requestStatus', {}).get('comment', '')))
            if not failed:
                self.on_log('"{rule}": {count} command(s) sent'.format(rule=plan.rule, count=len(requests)))
            if plan.revert_after_s:
                if self._revert is not None:
                    self._revert.cancel()
                self._revert = asyncio.get_running_loop().call_later(
                    plan.revert_after_s, lambda: asyncio.ensure_future(self.go_back(plan.revert_scene)))
        except asyncio.CancelledError:
            raise
        except ObsError as error:
            self.on_log('OBS error in "{rule}": {error}'.format(rule=plan.rule, error=error))
        except Exception as error:
            log.exception('The OBS rule "%s" failed', plan.rule)
            self.on_log('Unexpected error in "{rule}": {error}'.format(rule=plan.rule, error=error))

    async def build_requests(self, plan):
        """
        The commands for a plan, in the order that gives a clean change: texts and sources first, the scene last.
        """
        before, scene_requests = [], []
        for action, text in zip(plan.actions, plan.texts):
            if action.type == 'text' and action.source:
                if self._last_text.get(action.source) != text:
                    self._last_text[action.source] = text
                    before.append({'requestType': 'SetInputSettings', 'requestData': {
                        'inputName': action.source, 'inputSettings': {'text': text}, 'overlay': True}})
            elif action.type == 'refresh_browser' and action.source:
                before.append({'requestType': 'PressInputPropertiesButton', 'requestData': {
                    'inputName': action.source, 'propertyName': 'refreshnocache'}})
            elif action.type == 'item_visible' and action.scene and action.source:
                item_id = await self._scene_item_id(action.scene, action.source)
                before.append({'requestType': 'SetSceneItemEnabled', 'requestData': {
                    'sceneName': action.scene, 'sceneItemId': item_id, 'sceneItemEnabled': bool(action.visible)}})
            elif action.type == 'record':
                request_type = RECORD_REQUESTS.get(action.mode)
                if request_type:
                    before.append({'requestType': request_type})
            elif action.type == 'stream':
                request_type = STREAM_REQUESTS.get(action.mode)
                if request_type:
                    before.append({'requestType': request_type})
            elif action.type == 'scene' and action.scene:
                scene_requests.extend(self._scene_requests(action))
        return before + scene_requests

    def _scene_requests(self, action):
        scene = action.scene
        if scene == PREVIOUS:
            scene = self.base_scene
            self.base_scene = None
            if not scene:
                return []
        elif self.base_scene is None:
            self.base_scene = self.client.state.scene
        requests = []
        if action.transition:
            requests.append({'requestType': 'SetCurrentSceneTransition',
                             'requestData': {'transitionName': action.transition}})
        if action.duration:
            requests.append({'requestType': 'SetCurrentSceneTransitionDuration',
                             'requestData': {'transitionDuration': int(action.duration)}})
        if action.preview_only or self.client.state.studio_mode:
            # Studio mode: the scene goes to the preview, and is sent to the program unless told otherwise
            requests.append({'requestType': 'SetCurrentPreviewScene', 'requestData': {'sceneName': scene}})
            if not action.preview_only:
                requests.append({'requestType': 'TriggerStudioModeTransition'})
        else:
            requests.append({'requestType': 'SetCurrentProgramScene', 'requestData': {'sceneName': scene}})
        if not action.preview_only:
            self.ours = scene
        return requests

    async def _scene_item_id(self, scene, source):
        key = (scene, source)
        if key not in self._item_ids:
            data = await self.client.request('GetSceneItemId', {'sceneName': scene, 'sourceName': source})
            self._item_ids[key] = data['sceneItemId']
        return self._item_ids[key]

    async def go_back(self, scene=''):
        """
        Put OBS back to the scene it had before (or to ``scene``), unless somebody changed it by hand meanwhile.
        """
        self._revert = None
        try:
            if self.client.state.scene != self.ours and not self.client.state.studio_mode:
                self.on_log('The scene was changed in OBS: not going back')
                self.base_scene = None
                return
            target = scene or self.base_scene
            self.base_scene = None
            if not target:
                return
            requests = self._scene_requests(type('Back', (), {'scene': target, 'transition': '', 'duration': 0,
                                                              'preview_only': False})())
            self.base_scene = None
            await self.client.batch(requests)
            self.on_log('Back to the scene "{scene}"'.format(scene=target))
        except ObsError as error:
            self.on_log('Could not go back: {error}'.format(error=error))
        except asyncio.CancelledError:
            raise

    def forget_cache(self):
        """
        Forget what is remembered about OBS (after reconnecting: scenes and sources may have changed).
        """
        self._item_ids.clear()
        self._last_text.clear()


class ObsLink(QtCore.QObject):
    """
    OpenLP's side of the connection to OBS: follows the live events, runs the rules and reports the state.
    """
    state_changed = QtCore.Signal(object)
    log_added = QtCore.Signal(str)
    inventory_ready = QtCore.Signal(object)

    def __init__(self, parent=None, client_factory=ObsClient):
        super().__init__(parent)
        self.engine = RuleEngine()
        self.events = deque(maxlen=LOG_SIZE)
        self.state = ObsState()
        self._client_factory = client_factory
        self._loop = None
        self._thread = None
        self._client = None
        self._executor = None
        self._settings = ('localhost', 4455, '')
        self._subscribed = False

    # --- life ---------------------------------------------------------------------------------------------------

    def configure(self, host, port, password, rules):
        """
        Set the connection and the rules. A running connection is restarted when its settings changed.
        """
        settings = (host, int(port), password or '')
        changed = settings != self._settings
        self._settings = settings
        self.engine = RuleEngine(rules)
        if changed and self.running:
            self.stop()
            self.start()

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        """
        Connect to OBS (and keep trying) and start following the live events.
        """
        if self.running:
            return
        ready = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(ready,), name='obs_link', daemon=True)
        self._thread.start()
        ready.wait(START_TIMEOUT)
        bus = Registry().get('live_event_bus')
        if bus is not None and not self._subscribed:
            bus.subscribe(self.on_live_event)
            self._subscribed = True

    def stop(self):
        bus = Registry().get('live_event_bus')
        if bus is not None and self._subscribed:
            bus.unsubscribe(self.on_live_event)
        self._subscribed = False
        loop, thread = self._loop, self._thread
        if loop is not None and loop.is_running():
            asyncio.run_coroutine_threadsafe(self._shutdown(), loop)
        if thread is not None:
            thread.join(timeout=START_TIMEOUT)
        self._thread = None
        self.state = ObsState()
        self.state_changed.emit(self.state)

    def _run(self, ready):
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        host, port, password = self._settings
        self._client = self._client_factory(host, port, password, on_change=self._on_client_change)
        self._executor = Executor(self._client, on_log=self._add_log)
        loop.call_soon(ready.set)
        try:
            loop.run_until_complete(self._client.run())
        except Exception:
            log.exception('The OBS connection stopped')
        finally:
            loop.close()
            self._loop = None

    async def _shutdown(self):
        self._executor.cancel()
        await self._client.stop()

    # --- events and state ---------------------------------------------------------------------------------------

    def on_live_event(self, event):
        """
        A live event, in the GUI thread: decide what to do (quick) and hand it to the OBS thread.
        """
        loop, executor = self._loop, self._executor
        if loop is None or executor is None or not loop.is_running():
            return
        plans = self.engine.plan(event)
        if plans:
            loop.call_soon_threadsafe(executor.submit, plans)

    def run_plan(self, plan):
        """
        Run a plan now (the "test rule" button).
        """
        if self._loop is not None and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._executor.submit, plan)

    def _on_client_change(self, state):
        if state.connected and not self.state.connected and self._executor is not None:
            self._executor.forget_cache()
            self._add_log('Connected to OBS {version}'.format(version=state.version))
        elif self.state.connected and not state.connected:
            self._add_log('The connection to OBS was lost')
        elif state.error and state.error != self.state.error:
            self._add_log(state.error)
        self.state = state
        self.state_changed.emit(state)

    def _add_log(self, message):
        line = '{time}  {message}'.format(time=time.strftime('%H:%M:%S'), message=message)
        self.events.append(line)
        self.log_added.emit(line)

    # --- scenes and sources for the settings ----------------------------------------------------------------------

    def fetch_inventory(self):
        """
        Ask OBS for its scenes, sources and transitions; the answer arrives in :attr:`inventory_ready` (a dict, or
        a text with the problem).
        """
        if self._loop is None or not self._loop.is_running():
            self.inventory_ready.emit('OBS is not connected')
            return
        asyncio.run_coroutine_threadsafe(self._inventory(), self._loop)

    async def _inventory(self):
        try:
            scenes, inputs, transitions = await self._client.batch([
                {'requestType': 'GetSceneList'}, {'requestType': 'GetInputList'},
                {'requestType': 'GetSceneTransitionList'}])
            self.inventory_ready.emit({
                'scenes': [scene['sceneName'] for scene in reversed(scenes['responseData']['scenes'])],
                'inputs': [{'name': item['inputName'], 'kind': item.get('inputKind', '')}
                           for item in inputs['responseData']['inputs']],
                'transitions': [item['transitionName'] for item in transitions['responseData']['transitions']]})
        except (ObsError, KeyError, TypeError) as error:
            self.inventory_ready.emit('OBS: {error}'.format(error=error))
