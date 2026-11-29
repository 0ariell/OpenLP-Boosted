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
The :mod:`~openlp.core.widgets.escapeguard` module keeps the Escape key local to text fields.

Escape is a screen shortcut (blank the screen). Someone who presses Escape while typing in a search box or a title
wants to leave the field, not to black out the projector, so while a text field has the focus Escape is given to the
field and the shortcut does not fire.
"""
from PySide6 import QtCore, QtWidgets

TEXT_INPUTS = (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit, QtWidgets.QAbstractSpinBox)


class EscapeGuard(QtCore.QObject):
    """
    An event filter for text fields: Escape is given to the field and never reaches the window shortcuts.
    """
    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Type.ShortcutOverride and event.key() == QtCore.Qt.Key.Key_Escape:
            # Accepting the override makes Qt deliver Escape to the field instead of firing the shortcut
            event.accept()
            return True
        return False


def install_escape_guard(root):
    """
    Install the guard on every text field inside ``root`` (a window). Fields that already have it are skipped, so it
    is safe to call again after more widgets have been added.

    Note: the guard is installed per field on purpose. An application wide Python event filter sees every event of
    every object, including objects being destroyed, which is slow and can crash PySide6.

    :param QtWidgets.QWidget root: The window whose text fields are guarded
    :return int: The number of fields that got the guard
    """
    guard = getattr(root, '_escape_guard', None)
    if guard is None:
        guard = EscapeGuard(root)
        root._escape_guard = guard
    count = 0
    for field in root.findChildren(QtWidgets.QWidget):
        if isinstance(field, TEXT_INPUTS) and not field.property('escape_guarded'):
            field.installEventFilter(guard)
            field.setProperty('escape_guarded', True)
            count += 1
    return count
