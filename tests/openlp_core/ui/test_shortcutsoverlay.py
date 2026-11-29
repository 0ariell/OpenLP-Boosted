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
Package to test the :mod:`~openlp.core.ui.shortcutsoverlay` module.
"""
from unittest.mock import MagicMock

from PySide6 import QtCore, QtGui

from openlp.core.ui.shortcutsoverlay import ShortcutsOverlay, collect_shortcuts


def _action(text, *keys):
    action = QtGui.QAction(text)
    action.setShortcuts([QtGui.QKeySequence(key) for key in keys])
    return action


def test_collect_shortcuts_groups_actions_with_shortcuts(qapp):
    blank = _action('Show &Black', QtCore.Qt.Key.Key_Period, QtCore.Qt.Key.Key_Escape)
    no_shortcut = _action('Something')
    category = MagicMock(actions=[blank, no_shortcut])
    category.name = 'Live Toolbar'
    empty = MagicMock(actions=[no_shortcut])
    empty.name = 'Empty'
    action_list = MagicMock(categories=[category, empty])

    groups = collect_shortcuts(action_list)

    assert groups == [('Live Toolbar', [('. / Esc', 'Show Black')])]


def test_overlay_populates_groups(settings):
    overlay = ShortcutsOverlay()
    count = overlay.populate([('Service', [('Ctrl+Z', 'Undo')]), ('General', [('Ctrl+K', 'Quick Search')])])
    assert count == 2
    assert overlay.grid.count() == 2
