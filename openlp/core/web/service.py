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
The :mod:`~openlp.core.web.service` module starts the web server with OpenLP and shuts it down.
"""
from secrets import token_hex

from PySide6 import QtCore

from openlp.core.common.i18n import translate
from openlp.core.common.mixins import LogMixin, RegistryProperties
from openlp.core.common.registry import Registry, RegistryBase
from openlp.core.web.server import WebServer

NOTIFY_DELAY_MS = 2500


class WebService(RegistryBase, RegistryProperties, LogMixin):
    """
    Owns the :class:`~openlp.core.web.server.WebServer`: starts it when OpenLP starts, restarts it when the address
    changes, and tells the operator (without blocking) when it cannot start.
    """
    def __init__(self, parent=None):
        super().__init__()
        Registry().register('authentication_token', token_hex())
        self.server = WebServer(parent)
        Registry().register('web_server', self.server)

    def bootstrap_post_set_up(self):
        if not Registry().get_flag('no_web_server'):
            self.start()

    def start(self):
        """
        Start the server with the address and port of the settings.
        """
        ok = self.server.start(self.settings.value('api/ip address'), self.settings.value('api/port'))
        if not ok:
            QtCore.QTimer.singleShot(NOTIFY_DELAY_MS, self._notify_failure)
        return ok

    def restart(self):
        """
        Apply a changed address or port without restarting OpenLP.
        """
        self.server.stop()
        return self.start()

    def stop(self):
        self.server.stop()

    def _notify_failure(self):
        try:
            Registry().get('main_window').notify(
                translate('OpenLP.WebServer', 'The remote control is not available. {reason}').format(
                    reason=self.server.error))
        except (KeyError, AttributeError):
            self.log_warning(self.server.error)
