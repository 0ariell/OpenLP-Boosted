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
The :mod:`~openlp.core.ui.commandbar` module builds the Boosted command bar and status indicators.

The command bar puts the actions used in every service in one row, always visible:

* file actions (new, open, save) and the quick search
* the layout presets (show all / setup / live)
* the screen controls (show, theme, black, desktop), so the screen can be hidden from anywhere in one click

The status indicators tell the operator, at a glance, which screen OpenLP projects to and whether the service is saved.
"""
from PySide6 import QtCore, QtWidgets

from openlp.core.common.i18n import translate
from openlp.core.display.screens import ScreenList

SCREEN_BUTTONS = [('show_screen', 'live'), ('theme_screen', 'theme'), ('blank_screen', 'black'),
                  ('desktop_screen', 'desktop')]


def _add_text_button(toolbar, action, object_name=None, text=None):
    """
    Add an action to the toolbar as a button that shows its text next to the icon.
    """
    toolbar.addAction(action)
    button = toolbar.widgetForAction(action)
    if button is not None:
        button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        if object_name:
            button.setObjectName(object_name)
        if text:
            # A shorter label than the menu text, without the mnemonic
            button.setText(text)
    return button


def _spacer(toolbar):
    spacer = QtWidgets.QWidget(toolbar)
    spacer.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
    toolbar.addWidget(spacer)


def build_command_bar(main_window, live_controller):
    """
    Create the command bar and add it to the top of the main window.

    :param main_window: The main window, which owns the file, quick search and layout actions
    :param live_controller: The live slide controller, which owns the screen actions
    :return QtWidgets.QToolBar: The command bar
    """
    toolbar = QtWidgets.QToolBar(translate('OpenLP.CommandBar', 'Command bar'), main_window)
    toolbar.setObjectName('command_bar')
    toolbar.setMovable(False)
    toolbar.setFloatable(False)
    toolbar.setIconSize(QtCore.QSize(18, 18))
    toolbar.toggleViewAction().setEnabled(False)
    _add_text_button(toolbar, main_window.file_new_item, text=translate('OpenLP.CommandBar', 'New'))
    _add_text_button(toolbar, main_window.file_open_item, text=translate('OpenLP.CommandBar', 'Open'))
    _add_text_button(toolbar, main_window.file_save_item, text=translate('OpenLP.CommandBar', 'Save'))
    toolbar.addSeparator()
    search = _add_text_button(toolbar, main_window.quick_search_item, 'quick_search_button',
                              translate('OpenLP.CommandBar', 'Search everything…  Ctrl+K'))
    if search is not None:
        search.setMinimumWidth(240)
    toolbar.addSeparator()
    layout_label = QtWidgets.QLabel(translate('OpenLP.CommandBar', 'Layout'), toolbar)
    layout_label.setObjectName('command_bar_label')
    toolbar.addWidget(layout_label)
    for action, text in ((main_window.mode_default_item, translate('OpenLP.CommandBar', 'All')),
                         (main_window.mode_setup_item, translate('OpenLP.CommandBar', 'Prepare')),
                         (main_window.mode_live_item, translate('OpenLP.CommandBar', 'Live'))):
        button = _add_text_button(toolbar, action, 'layout_button', text)
        if button is not None:
            button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
    _spacer(toolbar)
    screen_label = QtWidgets.QLabel(translate('OpenLP.CommandBar', 'Screen'), toolbar)
    screen_label.setObjectName('command_bar_label')
    toolbar.addWidget(screen_label)
    texts = {
        'live': translate('OpenLP.CommandBar', 'Show'),
        'theme': translate('OpenLP.CommandBar', 'Theme'),
        'black': translate('OpenLP.CommandBar', 'Black'),
        'desktop': translate('OpenLP.CommandBar', 'Desktop'),
    }
    for attribute, mode in SCREEN_BUTTONS:
        action = getattr(live_controller, attribute, None)
        if action is None:
            continue
        button = _add_text_button(toolbar, action, 'screen_button', texts[mode])
        if button is not None:
            button.setProperty('mode', mode)
    main_window.addToolBar(QtCore.Qt.ToolBarArea.TopToolBarArea, toolbar)
    return toolbar


def describe_screen(screens=None):
    """
    A short description of the screen OpenLP projects to, e.g. "Projecting to Screen 2 · 1920×1080".
    """
    screens = screens if screens is not None else ScreenList()
    try:
        if len(screens) == 0:
            return translate('OpenLP.CommandBar', 'No screen found'), False
        screen = screens.current
        geometry = screen.display_geometry
    except (AttributeError, IndexError, TypeError):
        return translate('OpenLP.CommandBar', 'No screen found'), False
    size = '{w}×{h}'.format(w=geometry.width(), h=geometry.height())
    if len(screens) == 1:
        # With one screen the "projection" covers the operator's own screen
        return translate('OpenLP.CommandBar', 'Only one screen: {size}').format(size=size), False
    return translate('OpenLP.CommandBar', 'Projecting to {screen} · {size}').format(screen=screen, size=size), True


def describe_save_state(modified, file_name, has_recovery_copy=False):
    """
    A short description of whether the service is saved.
    """
    if not modified:
        return translate('OpenLP.CommandBar', 'Saved') if file_name else translate('OpenLP.CommandBar', 'New service')
    if has_recovery_copy:
        return translate('OpenLP.CommandBar', 'Unsaved changes (recovery copy kept)')
    return translate('OpenLP.CommandBar', 'Unsaved changes')
