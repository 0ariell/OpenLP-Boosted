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
The :mod:`~openlp.core.web.state` module keeps a ready-made copy of what the browsers need.

A web request must never read Qt objects: it runs in another thread. So the GUI thread builds the answers whenever
something changes (a live event, a change in the service) and the web thread only hands them out.
"""
import json
import logging

from PySide6 import QtCore

from openlp.core.common.json import OpenLPJSONEncoder
from openlp.core.common.registry import Registry

log = logging.getLogger(__name__)

DISPLAYS = ('show', 'blank', 'theme', 'desktop')


class StateStore(QtCore.QObject):
    """
    Builds and keeps the JSON for the live item, the service and the screen state, and announces every change.

    The JSON has the same shape as the answers of ``/api/v2/controller/live-items``, ``/live-item`` and
    ``/api/v2/service/items``, so existing clients keep working.
    """
    def __init__(self, publish=None, parent=None):
        """
        :param publish: ``publish(text)`` is called, in the GUI thread, with the JSON of the whole state on each change
        """
        super().__init__(parent)
        self.publish = publish
        self.counter = 0
        self.display = 'show'
        self.live_items_json = '{}'
        self.live_item_json = '{}'
        self.service_json = '[]'
        self._attached = False

    def attach(self):
        """
        Start following the live events and the service manager.
        """
        if self._attached:
            return
        self._attached = True
        bus = Registry().get('live_event_bus')
        if bus is not None:
            bus.subscribe(self.on_live_event)
        else:
            log.warning('The live event bus is not available, the web state will not follow the live controller')
        service_manager = Registry().get('service_manager')
        if service_manager is not None:
            service_manager.servicemanager_changed.connect(self.refresh_service)
        else:
            log.warning('The service manager is not available, the web state will not follow the service')
        self.refresh()

    def detach(self):
        if not self._attached:
            return
        self._attached = False
        bus = Registry().get('live_event_bus')
        if bus is not None:
            bus.unsubscribe(self.on_live_event)
        service_manager = Registry().get('service_manager')
        try:
            if service_manager is not None:
                service_manager.servicemanager_changed.disconnect(self.refresh_service)
        except (RuntimeError, TypeError):
            pass

    def on_live_event(self, event):
        self.display = event.hide_mode if event.hide_mode in DISPLAYS else 'show'
        self.refresh()

    def refresh(self):
        """
        Rebuild the live item and the service, then announce the new state.
        """
        self._build_live()
        self._build_service()
        self._announce()

    def refresh_service(self, *args):
        self._build_service()
        self._announce()

    def _build_live(self):
        live_items, live_item = {}, {}
        try:
            controller = Registry().get('live_controller')
            current = controller.service_item
            if current:
                row = controller.selected_row
                live_items = current.to_dict()
                if 0 <= row < len(live_items.get('slides', [])):
                    live_items['slides'][row]['selected'] = True
                live_items['id'] = str(current.unique_identifier)
                live_item = current.to_dict(True, row)
                live_item['id'] = str(current.unique_identifier)
        except Exception:
            log.exception('Could not build the live state for the web')
        self.live_items_json = json.dumps(live_items, cls=OpenLPJSONEncoder)
        self.live_item_json = json.dumps(live_item, cls=OpenLPJSONEncoder)

    def _build_service(self):
        items = []
        try:
            live_item = Registry().get('live_controller').service_item
            live_uid = live_item.unique_identifier if live_item else None
            for entry in Registry().get('service_manager').service_items:
                service_item = entry['service_item']
                data_string = service_item.data_string if isinstance(service_item.data_string, dict) else {}
                items.append({
                    'id': str(service_item.unique_identifier),
                    'title': str(service_item.get_display_title()),
                    'plugin': str(service_item.name),
                    'ccli_number': str(data_string.get('ccli_number', '')),
                    'notes': str(service_item.notes),
                    'selected': service_item.unique_identifier == live_uid,
                    'is_valid': service_item.is_valid})
        except Exception:
            log.exception('Could not build the service state for the web')
        self.service_json = json.dumps(items)

    def _announce(self):
        self.counter += 1
        if self.publish:
            self.publish(self.to_json())

    def to_json(self):
        """
        The whole state, as sent to the browsers that are listening.
        """
        return '{{"counter":{counter},"display":"{display}","live":{live},"service":{service}}}'.format(
            counter=self.counter, display=self.display, live=self.live_items_json, service=self.service_json)
