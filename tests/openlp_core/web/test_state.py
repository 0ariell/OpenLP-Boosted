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
Package to test the :mod:`~openlp.core.web.state` module.
"""
import json
from unittest.mock import MagicMock

from openlp.core.common.registry import Registry
from openlp.core.web.state import StateStore


def _item(uid='u1', title='Song'):
    item = MagicMock()
    item.unique_identifier = uid
    item.title = title
    item.name = 'songs'
    item.notes = ''
    item.is_valid = True
    item.data_string = {'ccli_number': '123'}
    item.get_display_title.return_value = title
    item.to_dict.side_effect = lambda *args: {'title': title, 'slides': [{'text': 'one'}, {'text': 'two'}]}
    return item


def test_state_follows_live_item_and_service(registry):
    item = _item()
    registry.register('live_controller', MagicMock(service_item=item, selected_row=1))
    registry.register('service_manager', MagicMock(service_items=[{'service_item': item},
                                                                  {'service_item': _item('u2', 'Other')}]))
    published = []
    store = StateStore(publish=published.append)

    store.refresh()

    state = json.loads(published[-1])
    assert state['counter'] == 1 and state['display'] == 'show'
    assert state['live']['id'] == 'u1' and state['live']['slides'][1]['selected'] is True
    assert [entry['id'] for entry in state['service']] == ['u1', 'u2']
    assert state['service'][0]['selected'] is True and state['service'][0]['ccli_number'] == '123'
    assert json.loads(store.live_item_json)['id'] == 'u1'


def test_state_display_follows_hide_events(registry):
    registry.register('live_controller', MagicMock(service_item=None, selected_row=0))
    registry.register('service_manager', MagicMock(service_items=[]))
    store = StateStore(publish=lambda text: None)
    store.on_live_event(MagicMock(hide_mode='blank'))
    assert store.display == 'blank'
    store.on_live_event(MagicMock(hide_mode=''))
    assert store.display == 'show'
    assert json.loads(store.to_json())['live'] == {}


def test_state_survives_a_broken_item(registry):
    broken = MagicMock(service_item=MagicMock())
    broken.service_item.to_dict.side_effect = RuntimeError('boom')
    registry.register('live_controller', broken)
    registry.register('service_manager', MagicMock(service_items=[]))
    store = StateStore()
    store.refresh()
    assert json.loads(store.live_items_json) == {}


def test_attach_subscribes_once(registry):
    bus = MagicMock()
    registry.register('live_event_bus', bus)
    registry.register('live_controller', MagicMock(service_item=None, selected_row=0))
    manager = MagicMock(service_items=[])
    registry.register('service_manager', manager)
    store = StateStore()
    store.attach()
    store.attach()
    bus.subscribe.assert_called_once_with(store.on_live_event)
    store.detach()
    bus.unsubscribe.assert_called_once_with(store.on_live_event)
    assert Registry().get('live_event_bus') is bus
