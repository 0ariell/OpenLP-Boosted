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
Package to test the :mod:`~openlp.core.ui.commandbar` module.
"""
from unittest.mock import MagicMock

from PySide6 import QtCore, QtGui, QtWidgets

from openlp.core.ui.commandbar import build_command_bar, describe_save_state, describe_screen


def _screens(count, current_size=(1920, 1080)):
    screens = MagicMock()
    screens.__len__.return_value = count
    screens.current.display_geometry = QtCore.QRect(0, 0, *current_size)
    screens.current.__str__.return_value = 'Screen 2'
    return screens


def test_describe_screen():
    assert describe_screen(_screens(2)) == ('Projecting to Screen 2 · 1920×1080', True)
    assert describe_screen(_screens(1, (1280, 720))) == ('Only one screen: 1280×720', False)
    assert describe_screen(_screens(0)) == ('No screen found', False)


def test_describe_save_state():
    assert describe_save_state(False, None) == 'New service'
    assert describe_save_state(False, 'a.osz') == 'Saved'
    assert describe_save_state(True, 'a.osz') == 'Unsaved changes'
    assert describe_save_state(True, None, True) == 'Unsaved changes (recovery copy kept)'


def test_build_command_bar(qapp):
    main_window = QtWidgets.QMainWindow()
    for name in ('file_new_item', 'file_open_item', 'file_save_item', 'quick_search_item', 'mode_default_item',
                 'mode_setup_item', 'mode_live_item'):
        setattr(main_window, name, QtGui.QAction(name, main_window))
    live_controller = MagicMock(spec=['show_screen', 'theme_screen', 'blank_screen', 'desktop_screen'])
    for name in ('show_screen', 'theme_screen', 'blank_screen', 'desktop_screen'):
        action = QtGui.QAction(name, main_window)
        action.setCheckable(True)
        setattr(live_controller, name, action)

    toolbar = build_command_bar(main_window, live_controller)

    assert main_window.toolBarArea(toolbar) == QtCore.Qt.ToolBarArea.TopToolBarArea
    assert live_controller.blank_screen in toolbar.actions()
    blank_button = toolbar.widgetForAction(live_controller.blank_screen)
    assert blank_button.property('mode') == 'black'
    assert blank_button.text() == 'Black'
    # The button follows the state of the live controller's action
    live_controller.blank_screen.setChecked(True)
    assert blank_button.isChecked()
