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
The :mod:`settingsform` provides a user interface for the OpenLP settings
"""
import logging
import unicodedata

from PySide6 import QtCore, QtWidgets, QtGui

from openlp.core.state import State
from openlp.core.api.tab import ApiTab
from openlp.core.common.mixins import RegistryProperties
from openlp.core.common.i18n import translate
from openlp.core.common.registry import Registry
from openlp.core.lib import build_icon
from openlp.core.projectors.tab import ProjectorTab
from openlp.core.ui.advancedtab import AdvancedTab
from openlp.core.ui.boosted import repolish
from openlp.core.ui.generaltab import GeneralTab
from openlp.core.ui.servicetab import ServiceTab
from openlp.core.ui.screenstab import ScreensTab
from openlp.core.ui.themestab import ThemesTab
from openlp.core.ui.media.mediatab import MediaTab
from openlp.core.ui.settingsdialog import Ui_SettingsDialog


log = logging.getLogger(__name__)


SEARCHABLE_WIDGETS = (QtWidgets.QLabel, QtWidgets.QAbstractButton, QtWidgets.QGroupBox)


def normalise_search_text(text):
    """
    Lower case text without accents, mnemonics and surrounding spaces, for searching settings.
    """
    text = unicodedata.normalize('NFKD', (text or '').replace('&', ''))
    return ''.join(char for char in text if not unicodedata.combining(char)).lower().strip()


def widget_search_text(widget):
    """
    The text of a setting widget that a search should look at: its label and its tool tip.
    """
    if isinstance(widget, QtWidgets.QGroupBox):
        text = widget.title()
    else:
        text = widget.text()
    return normalise_search_text('{text} {tip}'.format(text=text, tip=widget.toolTip()))


def highlight_matches(tab_widget, query):
    """
    Mark the widgets of a settings tab that match the query (and clear the marks of the others).

    :return int: The number of matching widgets
    """
    matches = 0
    for widget in tab_widget.findChildren(QtWidgets.QWidget):
        if not isinstance(widget, SEARCHABLE_WIDGETS):
            continue
        matched = bool(query) and query in widget_search_text(widget)
        if bool(widget.property('search_match')) != matched:
            widget.setProperty('search_match', matched)
            repolish(widget)
        matches += matched
    return matches


class SettingsForm(QtWidgets.QDialog, Ui_SettingsDialog, RegistryProperties):
    """
    Provide the form to manipulate the settings for OpenLP
    """
    def __init__(self, parent=None):
        """
        Initialise the settings form
        """
        Registry().register('settings_form', self)
        Registry().register_function('bootstrap_post_set_up', self.bootstrap_post_set_up)
        super(SettingsForm, self).__init__(parent,
                                           QtCore.Qt.WindowType.WindowSystemMenuHint |
                                           QtCore.Qt.WindowType.WindowTitleHint |
                                           QtCore.Qt.WindowType.WindowCloseButtonHint)
        self.processes = []
        self.setup_ui(self)
        self.setting_list_widget.currentRowChanged.connect(self.list_item_changed)
        self.search_edit.textChanged.connect(self.filter_settings)
        self.search_edit.returnPressed.connect(self.focus_matching_setting)
        self.show_advanced_check_box.toggled.connect(self.on_show_advanced_toggled)
        self.general_tab = None
        self.service_tab = None
        self.themes_tab = None
        self.player_tab = None
        self.projector_tab = None
        self.advanced_tab = None
        self.api_tab = None

    def exec(self, starting_tab_name=None):
        """
        Execute the form
        """
        # load all the widgets
        self.setting_list_widget.blockSignals(True)
        self.setting_list_widget.clear()
        while self.stacked_layout.count():
            # take at 0 and the rest shuffle up.
            self.stacked_layout.takeAt(0)
        self.insert_tab(self.general_tab)
        self.insert_tab(self.service_tab)
        self.insert_tab(self.advanced_tab)
        self.insert_tab(self.screens_tab)
        self.insert_tab(self.themes_tab)
        self.insert_tab(self.player_tab)
        self.insert_tab(self.projector_tab)
        self.insert_tab(self.api_tab)
        for plugin in State().list_plugins():
            if plugin.settings_tab:
                self.insert_tab(plugin.settings_tab, plugin.is_active())
        self.setting_list_widget.blockSignals(False)
        self.show_advanced_check_box.blockSignals(True)
        self.show_advanced_check_box.setChecked(self.settings.value('advanced/show advanced settings'))
        self.show_advanced_check_box.blockSignals(False)
        self.search_edit.clear()
        starting_tab_row = 0
        for index in range(self.setting_list_widget.count()):
            item = self.setting_list_widget.item(index)
            if item.text() == starting_tab_name:
                starting_tab_row = index
                break
        self.setting_list_widget.setCurrentRow(starting_tab_row)
        self.filter_settings()
        return QtWidgets.QDialog.exec(self)

    def insert_tab(self, tab_widget, is_visible=True):
        """
        Add a tab to the form at a specific location

        :param tab_widget: The widget to add
        :param is_visible: If this tab should be visible
        """
        log.debug('Inserting {text} tab'.format(text=tab_widget.tab_title))
        # add the tab to get it to display in the correct part of the screen
        self.stacked_layout.addWidget(tab_widget)
        if is_visible:
            list_item = QtWidgets.QListWidgetItem(build_icon(tab_widget.icon_path), tab_widget.tab_title_visible)
            list_item.setData(QtCore.Qt.ItemDataRole.UserRole, tab_widget.tab_title)
            self.setting_list_widget.addItem(list_item)
            tab_widget.load()

    def tab_for_item(self, list_item):
        """
        The settings tab that a list item stands for.
        """
        for tab_index in range(self.stacked_layout.count()):
            tab_widget = self.stacked_layout.widget(tab_index)
            if tab_widget.tab_title == list_item.data(QtCore.Qt.ItemDataRole.UserRole):
                return tab_widget
        return None

    def on_show_advanced_toggled(self, checked):
        self.settings.setValue('advanced/show advanced settings', checked)
        self.filter_settings(self.search_edit.text())

    def filter_settings(self, text=''):
        """
        Show only the tabs that contain the searched text and highlight the matching settings. Advanced tabs are hidden
        unless "Show advanced settings" is on, or they contain what is searched.
        """
        show_advanced = self.show_advanced_check_box.isChecked()
        query = normalise_search_text(text)
        first_visible = None
        for row in range(self.setting_list_widget.count()):
            list_item = self.setting_list_widget.item(row)
            tab_widget = self.tab_for_item(list_item)
            if tab_widget is None:
                continue
            matches = highlight_matches(tab_widget, query)
            visible = ((bool(matches) or query in normalise_search_text(list_item.text())) if query else
                       (show_advanced or not getattr(tab_widget, 'is_advanced', False)))
            list_item.setHidden(not visible)
            if visible and first_visible is None:
                first_visible = row
        current = self.setting_list_widget.currentItem()
        if (current is None or current.isHidden()) and first_visible is not None:
            self.setting_list_widget.setCurrentRow(first_visible)
        self.search_status.setText(translate('OpenLP.SettingsForm', 'No matching settings.'))
        self.search_status.setVisible(bool(query) and first_visible is None)
        if tab := self.stacked_layout.currentWidget():
            tab.setVisible(first_visible is not None)

    def focus_matching_setting(self):
        """Enter moves from the query to an editable control in the current result."""
        tab = self.stacked_layout.currentWidget()
        if not tab or not tab.isVisible():
            return
        for widget in tab.findChildren(QtWidgets.QWidget):
            if not widget.property('search_match') or not widget.isVisible():
                continue
            control = widget.buddy() if isinstance(widget, QtWidgets.QLabel) else widget
            if control and control.isEnabled() and control.focusPolicy() != QtCore.Qt.FocusPolicy.NoFocus:
                control.setFocus()
                break
        else:
            self.setting_list_widget.setFocus()

    def accept(self):
        """
        Process the form saving the settings
        """
        log.debug('Processing settings exit')
        # We add all the forms into the stacked layout, even if the plugin is inactive,
        # but we don't add the item to the list on the side if the plugin is inactive,
        # so loop through the list items, and then find the tab for that item.
        for item_index in range(self.setting_list_widget.count()):
            # Get the list item
            list_item = self.setting_list_widget.item(item_index)
            if not list_item:
                continue
            # Now figure out if there's a tab for it, and save the tab.
            plugin_name = list_item.data(QtCore.Qt.ItemDataRole.UserRole)
            for tab_index in range(self.stacked_layout.count()):
                tab_widget = self.stacked_layout.widget(tab_index)
                if tab_widget.tab_title == plugin_name:
                    tab_widget.save()
        # Now lets process all the post save handlers
        while self.processes:
            Registry().execute(self.processes.pop(0))
        return QtWidgets.QDialog.accept(self)

    def reject(self):
        """
        Process the form saving the settings
        """
        self.processes = []
        # Same as accept(), we need to loop over the visible tabs, and skip the inactive ones
        for item_index in range(self.setting_list_widget.count()):
            # Get the list item
            list_item = self.setting_list_widget.item(item_index)
            if not list_item:
                continue
            # Now figure out if there's a tab for it, and save the tab.
            plugin_name = list_item.data(QtCore.Qt.ItemDataRole.UserRole)
            for tab_index in range(self.stacked_layout.count()):
                tab_widget = self.stacked_layout.widget(tab_index)
                if tab_widget.tab_title == plugin_name:
                    tab_widget.cancel()
        return QtWidgets.QDialog.reject(self)

    def bootstrap_post_set_up(self):
        """
        Run any post-setup code for the tabs on the form
        """
        try:
            self.general_tab = GeneralTab(self)
            self.service_tab = ServiceTab(self)
            self.themes_tab = ThemesTab(self)
            self.projector_tab = ProjectorTab(self)
            self.advanced_tab = AdvancedTab(self)
            self.player_tab = MediaTab(self)
            self.api_tab = ApiTab(self)
            self.screens_tab = ScreensTab(self)
        except Exception as e:
            print(e)
        self.general_tab.post_set_up()
        self.themes_tab.post_set_up()
        self.advanced_tab.post_set_up()
        self.player_tab.post_set_up()
        self.api_tab.post_set_up()
        for plugin in State().list_plugins():
            if plugin.settings_tab:
                plugin.settings_tab.post_set_up()

    def list_item_changed(self, item_index):
        """
        A different settings tab is selected

        :param item_index: The index of the item that was selected
        """
        # Get the item we clicked on
        list_item = self.setting_list_widget.item(item_index)
        # Quick exit to the left if the item doesn't exist (maybe -1?)
        if not list_item:
            return
        # Loop through the list of tabs in the stacked layout
        for tab_index in range(self.stacked_layout.count()):
            # Get the widget
            tab_widget = self.stacked_layout.itemAt(tab_index).widget()
            # Check that the title of the tab (i.e. plugin name) is the same as the data in the list item
            if tab_widget.tab_title == list_item.data(QtCore.Qt.ItemDataRole.UserRole):
                # Make the matching tab visible
                tab_widget.tab_visited = True
                self.stacked_layout.setCurrentIndex(tab_index)
                self.stacked_layout.currentWidget().tab_visible()

    def register_post_process(self, function):
        """
        Register for updates to be done on save removing duplicate functions

        :param function:  The function to be called
        """
        if function not in self.processes:
            self.processes.append(function)

    def provide_help(self):
        """
        Provide help within the form by opening the appropriate page of the openlp manual in the user's browser
        """
        QtGui.QDesktopServices.openUrl(QtCore.QUrl("https://manual.openlp.org/configure.html"))
