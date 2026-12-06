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
Package to test the :mod:`~openlp.core.live_events` module.
"""
from unittest.mock import MagicMock

import pytest

from openlp.core.common.registry import Registry
from openlp.core.lib import ItemCapabilities
from openlp.core.live_events import CLEAR, HIDE, ITEM, SLIDE, LiveEventBus, build_event, classify_item
from openlp.core.ui import HideMode


def _item(name='songs', uid='u1', title='Song', slides=('One', 'Two'), text=True, footer=None, capabilities=()):
    item = MagicMock()
    item.name = name
    item.unique_identifier = uid
    item.title = title
    item.notes = 'a note'
    item.raw_footer = footer or []
    item.is_text.return_value = text
    item.is_media.return_value = False
    item.is_command.return_value = False
    item.is_image.return_value = False
    item.get_frames.return_value = list(slides)
    item.get_rendered_frame.side_effect = lambda row, clean=False: slides[row]
    item.is_capable.side_effect = lambda capability: capability in capabilities
    return item


@pytest.fixture
def bus(registry):
    bus = LiveEventBus()
    bus.events = []
    bus.subscribe(bus.events.append)
    return bus


@pytest.mark.parametrize('plugin,expected', [('songs', 'song'), ('bibles', 'bible'), ('custom', 'custom'),
                                             ('images', 'image'), ('media', 'media'),
                                             ('presentations', 'presentation'), ('other', 'other')])
def test_classify_item(plugin, expected):
    assert classify_item(_item(plugin)) == expected


def test_build_event_for_a_bible_verse():
    item = _item('bibles', title='John 3:16', slides=('For God so loved the world',),
                 footer=['John 3:16', 'NIV'])
    event = build_event(ITEM, item, 0)
    assert (event.item_type, event.reference, event.version) == ('bible', 'John 3:16', 'NIV')
    assert event.text == 'For God so loved the world'
    assert event.count == 1 and event.notes == 'a note'


def test_build_event_fullscreen_items():
    assert build_event(ITEM, _item(capabilities=(ItemCapabilities.ProvidesOwnDisplay,))).is_fullscreen
    image = _item('images', text=False)
    image.is_image.return_value = True
    assert build_event(ITEM, image).is_fullscreen
    assert not build_event(ITEM, _item()).is_fullscreen
    assert build_event(ITEM, image).text == ''


def test_new_item_then_slide_change(bus):
    item = _item()
    bus.on_slide_selected([item, True, 0])
    bus.on_slide_selected([item, True, 1])
    assert [event.kind for event in bus.events] == [ITEM, SLIDE]
    assert bus.events[1].text == 'Two' and bus.events[1].row == 1


def test_preview_and_empty_selections_are_ignored(bus):
    bus.on_slide_selected([_item(), False, 0])
    bus.on_slide_selected([None, True, 0])
    assert bus.events == []


def test_hide_mode_is_remembered(bus):
    bus.on_slide_selected([_item(), True, 0])
    bus.on_hide_mode_changed(HideMode.Blank)
    assert bus.events[-1].kind == HIDE and bus.events[-1].hide_mode == 'blank'
    assert bus.events[-1].title == 'Song'
    assert bus.snapshot().hide_mode == 'blank'
    bus.on_hide_mode_changed(None)
    assert bus.events[-1].hide_mode == '' and not bus.events[-1].is_hidden
    # A slide selected while hidden carries the hide mode
    bus.on_hide_mode_changed(HideMode.Theme)
    bus.on_slide_selected([_item(), True, 0])
    assert bus.events[-1].hide_mode == 'theme'


def test_clear_makes_the_same_item_a_new_item_again(bus):
    item = _item()
    bus.on_slide_selected([item, True, 0])
    bus.on_cleared()
    assert bus.events[-1].kind == CLEAR and bus.snapshot() is None
    bus.on_slide_selected([item, True, 0])
    assert bus.events[-1].kind == ITEM


def test_a_failing_subscriber_does_not_stop_the_others(bus):
    bus.subscribe(MagicMock(side_effect=RuntimeError('boom')))
    bus.on_slide_selected([_item(), True, 0])
    assert len(bus.events) == 1


def test_bus_receives_registry_events(bus):
    Registry().execute('slidecontroller_slide_selected', [_item(), True, 0])
    Registry().execute('slidecontroller_live_hide_mode_changed', HideMode.Screen)
    Registry().execute('slidecontroller_live_cleared')
    assert [event.kind for event in bus.events] == [ITEM, HIDE, CLEAR]
    assert bus.events[1].hide_mode == 'desktop'


def test_unsubscribe(bus):
    callback = MagicMock()
    bus.subscribe(callback)
    bus.subscribe(callback)
    bus.unsubscribe(callback)
    bus.on_cleared()
    callback.assert_not_called()
