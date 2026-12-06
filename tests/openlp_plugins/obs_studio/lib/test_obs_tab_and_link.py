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
Package to test :class:`~openlp.plugins.obs_studio.lib.link.ObsLink` (the part that lives in OpenLP) and the settings
page, with a fake OBS running in a thread of its own.
"""
import asyncio
import threading
import time

import pytest
from PySide6 import QtWidgets
from PySide6.QtTest import QTest

from openlp.core.live_events import LiveEvent
from openlp.plugins.obs_studio.lib.link import ObsLink
from openlp.plugins.obs_studio.lib.obs_studio_tab import ObsStudioTab, describe_state, load_rules
from openlp.plugins.obs_studio.lib.rule_dialogs import RuleDialog, describe_do, describe_when
from openlp.plugins.obs_studio.lib.client import ObsState
from openlp.plugins.obs_studio.lib.rules import Action, Rule, default_rules
from tests.openlp_plugins.obs_studio.fake_obs import FakeObs


class BackgroundObs(object):
    """
    A FakeObs running in its own thread, so that the link (also in its own thread) can be tested from the test.
    """
    def __init__(self, **kwargs):
        self.obs = FakeObs(**kwargs)
        self.loop = asyncio.new_event_loop()
        ready = threading.Event()

        def run():
            asyncio.set_event_loop(self.loop)
            self.loop.run_until_complete(self.obs.start())
            ready.set()
            self.loop.run_forever()

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        assert ready.wait(3)

    @property
    def port(self):
        return self.obs.port

    def close(self):
        asyncio.run_coroutine_threadsafe(self.obs.stop(), self.loop).result(3)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(3)


def wait_for(condition, timeout=4.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        QTest.qWait(20)
        if condition():
            return True
    return condition()


@pytest.fixture
def fake(qapp):
    background = BackgroundObs()
    yield background
    background.close()


def verse_rules():
    return [Rule(name='verse', triggers=['item', 'slide'], item_types=['bible'], actions=[
        Action('scene', scene='Verse'), Action('text', source='Verse text', template='{text}\n— {reference}')])]


def bible_event(kind='item', **kwargs):
    values = dict(kind=kind, item_type='bible', plugin='bibles', text='For God so loved the world',
                  reference='John 3:16', title='John 3:16', uid='u1', row=0, count=1)
    values.update(kwargs)
    return LiveEvent(**values)


def test_live_event_changes_the_scene_in_obs(fake, registry):
    link = ObsLink()
    states = []
    link.state_changed.connect(states.append)
    link.configure('127.0.0.1', fake.port, '', verse_rules())
    link.start()
    try:
        assert wait_for(lambda: link.state.connected)
        assert describe_state(link.state).startswith('Connected to OBS 5.5.0')

        link.on_live_event(bible_event())

        assert wait_for(lambda: fake.obs.scene == 'Verse')
        texts = [data['inputSettings']['text'] for name, data in fake.obs.requests if name == 'SetInputSettings']
        assert texts == ['For God so loved the world\n— John 3:16']
        # Another type of item matches no rule: nothing is sent
        count = len(fake.obs.requests)
        link.on_live_event(bible_event(item_type='song'))
        QTest.qWait(200)
        assert len(fake.obs.requests) == count
        assert wait_for(lambda: any('command(s) sent' in line for line in link.events)), list(link.events)
    finally:
        link.stop()
    assert not link.state.connected


def test_the_gui_does_not_wait_for_obs(qapp, registry):
    """With OBS closed, handling a live event takes no time and nothing breaks"""
    link = ObsLink()
    link.configure('127.0.0.1', 9, '', verse_rules())
    link.start()
    try:
        started = time.monotonic()
        for _ in range(50):
            link.on_live_event(bible_event())
        assert time.monotonic() - started < 0.5
        assert wait_for(lambda: link.state.error)
        assert 'Enable WebSocket server' in describe_state(link.state)
    finally:
        link.stop()


def test_changed_connection_settings_restart_the_link(fake, qapp, registry):
    link = ObsLink()
    link.configure('127.0.0.1', 9, '', [])
    link.start()
    try:
        assert wait_for(lambda: link.state.error)
        link.configure('127.0.0.1', fake.port, '', [])
        assert wait_for(lambda: link.state.connected)
    finally:
        link.stop()


def test_inventory_lists_scenes_sources_and_transitions(fake, registry):
    link = ObsLink()
    inventories = []
    link.inventory_ready.connect(inventories.append)
    link.configure('127.0.0.1', fake.port, '', [])
    link.start()
    try:
        assert wait_for(lambda: link.state.connected)
        link.fetch_inventory()
        assert wait_for(lambda: inventories)
        assert inventories[0]['scenes'] == list(reversed(fake.obs.scenes))
        assert inventories[0]['transitions'] == ['Fade', 'Cut']
        assert {item['name'] for item in inventories[0]['inputs']} == {'Verse text', 'Overlay'}
    finally:
        link.stop()


def test_describe_state():
    assert describe_state(ObsState()) == 'Not connected'
    assert describe_state(ObsState(error='boom')) == 'boom'
    assert describe_state(ObsState(connected=True, version='5.5.0', scene='Camera')) == \
        'Connected to OBS 5.5.0 · scene: Camera'


def test_rule_descriptions():
    rule = default_rules()[0]
    assert 'Bible' in describe_when(rule) and 'An item goes live' in describe_when(rule)
    assert 'Scene "Verse"' in describe_do(rule) and 'Text in "Verse text"' in describe_do(rule)
    assert describe_do(Rule(revert_after_s=5, actions=[])).endswith('back after 5 s')


def test_rule_dialog_round_trip(qapp):
    rule = Rule(name='x', triggers=['slide'], item_types=['song'], hide_modes=['blank'], title_contains='grace',
                actions=[Action('scene', scene='Song')], delay_ms=200, revert_after_s=9, revert_scene='Camera',
                stop=False)
    dialog = RuleDialog(None, rule, {'scenes': ['Song', 'Camera']})
    assert dialog.rule() == rule
    dialog.type_checks['bible'].setChecked(True)
    dialog.trigger_checks['slide'].setChecked(False)
    dialog.trigger_checks['item'].setChecked(True)
    changed = dialog.rule()
    assert changed.item_types == ['song', 'bible'] and changed.triggers == ['item']


@pytest.fixture
def tab(qapp, settings, registry):
    link = ObsLink()
    registry.register('obs_link', link)
    registry.register('web_server', None)
    window = QtWidgets.QMainWindow()
    form = ObsStudioTab(window, 'obs_studio')
    yield form
    link.stop()
    del window


def test_tab_loads_and_saves_rules_and_connection(tab, settings):
    assert len(tab.rules) == len(default_rules()) and tab.rules_table.rowCount() == len(tab.rules)
    tab.host_line_edit.setText('10.0.0.8')
    tab.port_spin_box.setValue(4460)
    tab.rules[0].enabled = True
    tab.on_copy_clicked() if tab.rules_table.selectRow(0) is None else None
    tab.save()
    assert settings.value('obs_studio/host') == '10.0.0.8' and settings.value('obs_studio/port') == 4460
    saved = load_rules(settings)
    assert saved[0].enabled and saved[1].name.endswith('(copy)')


def test_tab_moves_and_deletes_rules(tab):
    names = [rule.name for rule in tab.rules]
    tab.rules_table.selectRow(0)
    tab.move_rule(1)
    assert [rule.name for rule in tab.rules][:2] == [names[1], names[0]]
    assert tab.selected_row() == 1
    tab.on_delete_clicked()
    assert len(tab.rules) == len(names) - 1


def test_tab_presets_use_scenes_that_exist(tab):
    tab.inventory = {'scenes': ['Main', 'Lyrics']}
    tab.on_edit_clicked = lambda: None
    before = len(tab.rules)
    tab.on_add_preset('verse')
    assert len(tab.rules) == before + 1
    assert tab.rules[-1].enabled and tab.rules[-1].actions[0].scene == 'Main'
    tab.on_add_preset('show')
    assert tab.rules[-1].actions[0].scene == '<previous>'


def test_tab_overlay_address_uses_the_port_of_the_server(tab):
    assert tab.overlay_url().endswith(':4316/obs/overlay')
