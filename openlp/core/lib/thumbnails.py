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
The :mod:`~openlp.core.lib.thumbnails` module makes thumbnails in background threads.

Adding a folder of hundreds of photos used to freeze OpenLP while every thumbnail was made one by one. Now the items
appear at once with a placeholder icon, and each thumbnail replaces it as soon as it is ready.
"""
import logging

from PySide6 import QtCore

from openlp.core.lib import create_thumb

log = logging.getLogger(__name__)


class _ThumbnailSignals(QtCore.QObject):
    finished = QtCore.Signal(object, object)


class _ThumbnailTask(QtCore.QRunnable):
    """
    Make one thumbnail. Only QImage is used, which is safe outside the GUI thread.
    """
    def __init__(self, image_path, thumb_path, size, key, signals):
        super().__init__()
        self.image_path = image_path
        self.thumb_path = thumb_path
        self.size = size
        self.key = key
        self.signals = signals

    def run(self):
        try:
            create_thumb(self.image_path, self.thumb_path, return_icon=False, size=self.size)
            ok = self.thumb_path.exists()
        except Exception:
            log.exception('Could not make a thumbnail of %s', self.image_path)
            ok = False
        self.signals.finished.emit(self.key, self.thumb_path if ok else None)


class ThumbnailLoader(QtCore.QObject):
    """
    Queue thumbnails to be made in the background; ``callback(key, thumb_path)`` is called in the GUI thread when each
    is ready (``thumb_path`` is None if it failed).
    """
    def __init__(self, callback, parent=None, max_threads=2):
        super().__init__(parent)
        self.callback = callback
        self.pool = QtCore.QThreadPool(self)
        self.pool.setMaxThreadCount(max_threads)
        self.signals = _ThumbnailSignals()
        # Queued connection: the callback always runs in the thread that owns the loader (the GUI thread)
        self.signals.finished.connect(self._on_finished, QtCore.Qt.ConnectionType.QueuedConnection)
        self.pending = 0

    def request(self, image_path, thumb_path, size=None, key=None):
        self.pending += 1
        self.pool.start(_ThumbnailTask(image_path, thumb_path, size, key, self.signals))

    def _on_finished(self, key, thumb_path):
        self.pending -= 1
        try:
            self.callback(key, thumb_path)
        except RuntimeError:
            # The item was removed from the list while its thumbnail was being made
            pass

    def wait(self, timeout_ms=10000):
        """
        Wait for all the thumbnails (used when closing and in tests).
        """
        return self.pool.waitForDone(timeout_ms)
