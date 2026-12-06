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
The :mod:`~openlp.core.live_events` module turns what happens in the live controller into simple events.

OBS, the web remote and the voice follower all need to know when an item goes live, when the slide changes, when the
screen is hidden and when the live item is cleared. Instead of each of them hooking into the slide controller, they
subscribe here and receive an immutable :class:`LiveEvent` with everything they need already copied out, so they can be
handled in another thread without touching Qt objects.

Subscribers are called in the GUI thread, straight away; one that needs to do slow work must hand the event to its own
thread (for example with ``loop.call_soon_threadsafe``). A failing subscriber never disturbs the slide controller.
"""
import logging
from dataclasses import dataclass, replace

from openlp.core.common.registry import Registry
from openlp.core.lib import ItemCapabilities
from openlp.core.ui import HideMode

log = logging.getLogger(__name__)

# What kind of event it is
ITEM = 'item'      # a new item went live
SLIDE = 'slide'    # another slide of the live item was selected
HIDE = 'hide'      # the screen was hidden (blank, theme, desktop) or shown again (hide_mode is '')
CLEAR = 'clear'    # nothing is live any more

HIDE_MODE_NAMES = {HideMode.Blank: 'blank', HideMode.Theme: 'theme', HideMode.Screen: 'desktop'}
ITEM_TYPES = {'songs': 'song', 'bibles': 'bible', 'custom': 'custom', 'images': 'image', 'media': 'media',
              'presentations': 'presentation'}


@dataclass(frozen=True)
class LiveEvent:
    """
    Everything the listeners need to know about what is live.
    """
    kind: str
    plugin: str = ''
    item_type: str = ''       # song, bible, custom, image, media, presentation or the plugin name
    uid: str = ''
    title: str = ''
    text: str = ''            # plain text of the current slide
    reference: str = ''       # e.g. "John 3:16" for a Bible item
    version: str = ''         # e.g. the Bible version
    notes: str = ''
    row: int = -1
    count: int = 0
    hide_mode: str = ''       # '', 'blank', 'theme' or 'desktop'
    is_fullscreen: bool = False

    @property
    def is_hidden(self):
        return bool(self.hide_mode)


def classify_item(service_item):
    """
    The type of a service item as the rules of the listeners know it (song, bible, custom, image, media, ...).
    """
    name = str(getattr(service_item, 'name', '') or '').lower()
    return ITEM_TYPES.get(name, name)


def is_fullscreen_item(service_item):
    """
    Items that fill the screen with their own picture or video instead of text on a theme: images, media and
    presentations (anything that provides its own display).
    """
    try:
        if service_item.is_capable(ItemCapabilities.ProvidesOwnDisplay):
            return True
        return bool(service_item.is_media() or service_item.is_command() or service_item.is_image())
    except (AttributeError, TypeError):
        return False


def slide_text(service_item, row):
    """
    The plain text of one slide of a text item, or '' for items that have no text.
    """
    try:
        if not service_item.is_text():
            return ''
        return str(service_item.get_rendered_frame(row, clean=True) or '').strip()
    except (AttributeError, IndexError, KeyError, TypeError):
        return ''


def build_event(kind, service_item, row=-1, hide_mode=''):
    """
    Copy what is needed from a service item into an immutable :class:`LiveEvent`.
    """
    if service_item is None:
        return LiveEvent(kind=kind, hide_mode=hide_mode)
    footer = list(getattr(service_item, 'raw_footer', None) or [])
    item_type = classify_item(service_item)
    try:
        count = len(service_item.get_frames())
    except (AttributeError, TypeError):
        count = 0
    return LiveEvent(
        kind=kind, plugin=str(service_item.name or ''), item_type=item_type,
        uid=str(service_item.unique_identifier), title=str(service_item.title or ''),
        text=slide_text(service_item, row),
        reference=str(footer[0]) if item_type == 'bible' and footer else '',
        version=str(footer[1]) if item_type == 'bible' and len(footer) > 1 else '',
        notes=str(service_item.notes or ''), row=row, count=count, hide_mode=hide_mode,
        is_fullscreen=is_fullscreen_item(service_item))


class LiveEventBus(object):
    """
    Receives what happens in the live controller and tells the subscribers.

    It registers itself in the Registry as ``live_event_bus`` and keeps the last state, so that something that starts
    listening later (OBS connecting, a web page opening) can ask for :meth:`snapshot`.
    """
    def __init__(self):
        self._subscribers = []
        self.last_uid = ''
        self.hide_mode = ''
        self.last_item_event = None
        Registry().register('live_event_bus', self)
        Registry().register_function('slidecontroller_slide_selected', self.on_slide_selected)
        Registry().register_function('slidecontroller_live_hide_mode_changed', self.on_hide_mode_changed)
        Registry().register_function('slidecontroller_live_cleared', self.on_cleared)

    def subscribe(self, callback):
        """
        Call ``callback(event)`` for every event. Safe to call twice with the same function.
        """
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback):
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def snapshot(self):
        """
        The last item event with the current hide mode, or None when nothing is live.
        """
        if self.last_item_event is None:
            return None
        return replace(self.last_item_event, hide_mode=self.hide_mode)

    def publish(self, event):
        for callback in list(self._subscribers):
            try:
                callback(event)
            except Exception:
                log.exception('A live event subscriber failed')

    def on_slide_selected(self, message):
        """
        ``slidecontroller_slide_selected``: ``[service_item, is_live, row]``.
        """
        service_item, is_live, row = message[0], message[1], message[2]
        if not is_live or service_item is None:
            return
        uid = str(service_item.unique_identifier)
        kind = SLIDE if uid == self.last_uid else ITEM
        self.last_uid = uid
        event = build_event(kind, service_item, row, self.hide_mode)
        self.last_item_event = event
        self.publish(event)

    def on_hide_mode_changed(self, hide_mode):
        """
        ``slidecontroller_live_hide_mode_changed``: the HideMode value (or None when the screen is shown again).
        """
        self.hide_mode = HIDE_MODE_NAMES.get(hide_mode, '')
        base = self.last_item_event
        event = replace(base, kind=HIDE, hide_mode=self.hide_mode) if base is not None else \
            LiveEvent(kind=HIDE, hide_mode=self.hide_mode)
        self.publish(event)

    def on_cleared(self, *args):
        """
        ``slidecontroller_live_cleared``: nothing is live any more.
        """
        self.last_uid = ''
        self.last_item_event = None
        self.publish(LiveEvent(kind=CLEAR, hide_mode=self.hide_mode))
