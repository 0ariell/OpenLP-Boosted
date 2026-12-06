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
Package to test the :mod:`~openlp.plugins.obs_studio.lib.rules` module.
"""
import pytest

from openlp.core.live_events import LiveEvent
from openlp.plugins.obs_studio.lib.rules import PREVIOUS, Action, Rule, RuleEngine, build_plan, default_rules, \
    render_template, rules_from_json, rules_to_json, trigger_of


def event(kind='item', item_type='song', **kwargs):
    values = dict(kind=kind, item_type=item_type, title='Amazing Grace', text='Amazing grace\nhow sweet', row=0,
                  count=3, plugin='songs')
    values.update(kwargs)
    return LiveEvent(**values)


@pytest.mark.parametrize('kind,hide_mode,expected', [('item', '', 'item'), ('slide', '', 'slide'),
                                                     ('hide', 'blank', 'hide'), ('hide', '', 'show'),
                                                     ('clear', '', 'clear')])
def test_trigger_of(kind, hide_mode, expected):
    assert trigger_of(event(kind, hide_mode=hide_mode)) == expected


@pytest.mark.parametrize('rule,live,expected', [
    (Rule(triggers=['item'], item_types=['song']), event('item', 'song'), True),
    (Rule(triggers=['item'], item_types=['song']), event('slide', 'song'), False),
    (Rule(triggers=['item', 'slide'], item_types=['bible']), event('slide', 'song'), False),
    (Rule(triggers=['item'], item_types=[]), event('item', 'custom'), True),
    (Rule(triggers=['item'], item_types=['fullscreen']), event('item', 'image', is_fullscreen=True), True),
    (Rule(triggers=['item'], item_types=['fullscreen']), event('item', 'song'), False),
    (Rule(triggers=['item'], item_types=['presentation', 'media']), event('item', 'media'), True),
    (Rule(triggers=['item'], title_contains='GRACE'), event('item', 'song'), True),
    (Rule(triggers=['item'], title_contains='holy'), event('item', 'song'), False),
    (Rule(triggers=['hide'], hide_modes=['blank']), event('hide', hide_mode='blank'), True),
    (Rule(triggers=['hide'], hide_modes=['blank']), event('hide', hide_mode='desktop'), False),
    (Rule(triggers=['hide']), event('hide', hide_mode='theme'), True),
    (Rule(triggers=['show']), event('hide', hide_mode=''), True),
    (Rule(triggers=['clear']), event('clear', ''), True),
    (Rule(triggers=['item'], enabled=False), event('item'), False),
])
def test_rule_matches(rule, live, expected):
    assert rule.matches(live) is expected


def test_render_template():
    live = event('slide', 'bible', text='For God so loved\nthe world', reference='John 3:16', version='NIV')
    assert render_template('{text}\n— {reference}', live) == 'For God so loved\nthe world\n— John 3:16'
    assert render_template('{text_oneline} ({version}) {row}/{count}', live) == \
        'For God so loved the world (NIV) 1/3'
    assert render_template('{unknown}!', live) == '!'
    # Broken braces never stop the text from showing
    assert render_template('verse {', live) == 'verse {'
    assert render_template('{0}', live) == '{0}'


def test_engine_first_match_wins_unless_stop_is_off():
    first = Rule(name='first', triggers=['item'], item_types=['song'], actions=[Action('scene', scene='A')])
    second = Rule(name='second', triggers=['item'], actions=[Action('scene', scene='B')])
    assert [plan.rule for plan in RuleEngine([first, second]).plan(event())] == ['first']
    first.stop = False
    assert [plan.rule for plan in RuleEngine([first, second]).plan(event())] == ['first', 'second']
    assert RuleEngine([]).plan(event()) == []


def test_build_plan_fills_texts_and_clamps_timing():
    rule = Rule(name='verse', delay_ms=-5, revert_after_s=12, revert_scene='Camera',
                actions=[Action('scene', scene='Verse'), Action('text', source='T', template='{title}')])
    plan = build_plan(rule, event())
    assert plan.texts == ('', 'Amazing Grace')
    assert (plan.delay_ms, plan.revert_after_s, plan.revert_scene) == (0, 12, 'Camera')


def test_rules_json_round_trip_and_damaged_value():
    rules = default_rules()
    assert rules_from_json(rules_to_json(rules)) == rules
    assert rules_from_json('') == [] and rules_from_json('{not json') == []
    # Unknown fields from a newer version are ignored
    loaded = rules_from_json('[{"name": "x", "future": 1, "actions": [{"type": "scene", "scene": "S", "x": 2}]}]')
    assert loaded[0].name == 'x' and loaded[0].actions[0].scene == 'S'


def test_default_rules_cover_the_main_cases_and_start_disabled():
    rules = default_rules()
    assert all(not rule.enabled for rule in rules)
    assert rules[-1].actions[0].scene == PREVIOUS
    assert {item for rule in rules for item in rule.item_types} >= {'bible', 'song', 'fullscreen'}
