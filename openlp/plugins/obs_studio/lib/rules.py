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
The :mod:`~openlp.plugins.obs_studio.lib.rules` module decides what OBS should do when something happens in OpenLP.

A rule says "when THIS happens (a Bible verse goes live, the screen is blacked out...), do THESE things in OBS (change
to a scene, write the verse in a text source, go back after 10 seconds...)". The rules are plain data, saved in the
settings as JSON, and everything here is pure Python: no Qt, no OBS, so it can be tested with tables of cases.
"""
import json
import logging
from dataclasses import asdict, dataclass, field, fields

log = logging.getLogger(__name__)

# When a rule can fire
TRIGGERS = ('item', 'slide', 'hide', 'show', 'clear')
# What the live item can be. "fullscreen" is not a plugin: it is any item that fills the screen (image, video,
# presentation)
ITEM_TYPES = ('song', 'bible', 'custom', 'image', 'media', 'presentation', 'fullscreen')
HIDE_MODES = ('blank', 'theme', 'desktop')
# What an action can do
ACTION_TYPES = ('scene', 'text', 'refresh_browser', 'item_visible', 'record', 'stream')
RECORD_MODES = ('start', 'stop', 'toggle', 'chapter')
STREAM_MODES = ('start', 'stop', 'toggle')
# "Go back to the scene OBS had before OpenLP changed it"
PREVIOUS = '<previous>'


@dataclass
class Action:
    """
    One thing to do in OBS.

    ``scene``: scene (or, for ``item_visible``, the scene that holds the source) / ``source``: the OBS source /
    ``template``: the text for a text source / ``transition``, ``duration``: how the scene changes (empty: the one OBS
    has) / ``visible``: show or hide the source / ``mode``: for record and stream / ``preview_only``: only put the scene
    in the preview (studio mode).
    """
    type: str = 'scene'
    scene: str = ''
    source: str = ''
    template: str = ''
    transition: str = ''
    duration: int = 0
    visible: bool = True
    mode: str = 'start'
    preview_only: bool = False

    @classmethod
    def from_dict(cls, data):
        known = {field_.name for field_ in fields(cls)}
        return cls(**{key: value for key, value in data.items() if key in known})


@dataclass
class Rule:
    """
    When ``triggers`` happen (and the live item is one of ``item_types``, with ``title_contains`` in its title, and
    for ``hide`` one of ``hide_modes``), do the ``actions``.

    ``delay_ms``: wait before doing them / ``revert_after_s``: seconds after which OBS goes back (0: never) /
    ``revert_scene``: where to go back to (empty: the scene OBS had before) / ``stop``: do not look at the rules
    below when this one matches.
    """
    name: str = ''
    enabled: bool = True
    triggers: list = field(default_factory=lambda: ['item'])
    item_types: list = field(default_factory=list)
    hide_modes: list = field(default_factory=list)
    title_contains: str = ''
    actions: list = field(default_factory=list)
    delay_ms: int = 0
    revert_after_s: int = 0
    revert_scene: str = ''
    stop: bool = True

    @classmethod
    def from_dict(cls, data):
        known = {field_.name for field_ in fields(cls)}
        values = {key: value for key, value in data.items() if key in known and key != 'actions'}
        values['actions'] = [Action.from_dict(action) for action in data.get('actions', [])]
        return cls(**values)

    def to_dict(self):
        return asdict(self)

    def matches(self, event):
        """
        Does this rule apply to a live event (see :class:`~openlp.core.live_events.LiveEvent`)?
        """
        if not self.enabled or trigger_of(event) not in self.triggers:
            return False
        if self.hide_modes and trigger_of(event) == 'hide' and event.hide_mode not in self.hide_modes:
            return False
        if self.item_types and not _type_matches(self.item_types, event):
            return False
        if self.title_contains and self.title_contains.lower() not in (event.title or '').lower():
            return False
        return True


@dataclass(frozen=True)
class Plan:
    """
    What to send to OBS for one rule that matched: the commands, and the timing.
    """
    rule: str
    actions: tuple
    texts: tuple
    delay_ms: int = 0
    revert_after_s: int = 0
    revert_scene: str = ''


def trigger_of(event):
    """
    Which trigger a live event is: item, slide, hide, show or clear.
    """
    if event.kind == 'hide':
        return 'hide' if event.hide_mode else 'show'
    return event.kind


def _type_matches(item_types, event):
    return event.item_type in item_types or ('fullscreen' in item_types and event.is_fullscreen)


class _Values(dict):
    def __missing__(self, key):
        return ''


def render_template(template, event):
    """
    Fill a text template with what is live: ``{text}``, ``{text_oneline}``, ``{reference}``, ``{title}``,
    ``{version}``, ``{notes}``, ``{item_type}``, ``{row}`` (from 1) and ``{count}``. An unknown name gives nothing, and
    a template with broken braces is used as it is, so a typo never stops the text from showing.
    """
    values = _Values(
        text=event.text, text_oneline=' '.join(event.text.split()), reference=event.reference, title=event.title,
        version=event.version, notes=event.notes, item_type=event.item_type, row=event.row + 1, count=event.count)
    try:
        return template.format_map(values).strip()
    except (ValueError, IndexError, KeyError, AttributeError):
        return template


class RuleEngine(object):
    """
    The ordered list of rules. :meth:`plan` says what to do for an event.
    """
    def __init__(self, rules=None):
        self.rules = list(rules or [])

    def plan(self, event):
        """
        The plans for an event: every rule that matches, until one with ``stop`` set.

        :return list[Plan]:
        """
        plans = []
        for rule in self.rules:
            if rule.matches(event):
                plans.append(build_plan(rule, event))
                if rule.stop:
                    break
        return plans


def build_plan(rule, event):
    """
    Turn a matching rule into the actions to carry out (texts are already filled in).
    """
    texts = tuple(render_template(action.template, event) if action.type == 'text' else ''
                  for action in rule.actions)
    return Plan(rule=rule.name, actions=tuple(rule.actions), texts=texts, delay_ms=max(int(rule.delay_ms), 0),
                revert_after_s=max(int(rule.revert_after_s), 0), revert_scene=rule.revert_scene)


def rules_to_json(rules):
    return json.dumps([rule.to_dict() for rule in rules], ensure_ascii=False)


def rules_from_json(text):
    """
    Read the saved rules. A damaged value gives no rules (and the default ones are not lost: see :func:`default_rules`).
    """
    try:
        return [Rule.from_dict(entry) for entry in json.loads(text or '[]')]
    except (ValueError, TypeError, AttributeError):
        log.warning('The saved OBS rules could not be read')
        return []


# Ready-made rules, so nobody has to start from an empty table
def preset_verse(scene='Verse', text_source='Verse text'):
    return Rule(name='Bible verse big', triggers=['item', 'slide'], item_types=['bible'],
                actions=[Action('scene', scene=scene), Action('text', source=text_source,
                                                              template='{text}\n— {reference}')])


def preset_song(scene='Song', text_source='Lyrics'):
    return Rule(name='Song lyrics', triggers=['item', 'slide'], item_types=['song'],
                actions=[Action('scene', scene=scene), Action('text', source=text_source, template='{text}')])


def preset_fullscreen(scene='Fullscreen'):
    return Rule(name='Full screen (image, video, presentation)', triggers=['item'], item_types=['fullscreen'],
                actions=[Action('scene', scene=scene)])


def preset_black(scene='Waiting'):
    return Rule(name='Screen black -> waiting scene', triggers=['hide'], hide_modes=['blank'],
                actions=[Action('scene', scene=scene)])


def preset_show_again():
    return Rule(name='Screen shown again -> back', triggers=['show'], actions=[Action('scene', scene=PREVIOUS)])


PRESETS = {
    'verse': preset_verse, 'song': preset_song, 'fullscreen': preset_fullscreen, 'black': preset_black,
    'show': preset_show_again,
}


def default_rules():
    """
    The rules a new installation starts with (not enabled until the scenes exist in OBS).
    """
    rules = [preset_verse(), preset_song(), preset_fullscreen(), preset_black(), preset_show_again()]
    for rule in rules:
        rule.enabled = False
    return rules
