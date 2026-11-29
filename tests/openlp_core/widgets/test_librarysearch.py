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
Package to test the :mod:`~openlp.core.widgets.librarysearch` module.
"""
from unittest.mock import MagicMock, patch

from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

from openlp.core.lib.plugin import PluginStatus
from openlp.core.ui.quicksearch import QuickAction, QuickResult
from openlp.core.widgets.librarysearch import LibrarySearchPanel, ResultCard


def _plugin(name):
    plugin = MagicMock()
    plugin.name = name
    plugin.name_strings = {'plural': name.title()}
    plugin.status = PluginStatus.Active
    plugin.media_item.has_search = True
    plugin.icon = None
    return plugin


def _panel(registry):
    songs, bibles = _plugin('songs'), _plugin('bibles')
    manager = MagicMock()
    manager.get_plugin_by_name.side_effect = {'songs': songs, 'bibles': bibles}.get
    registry.register('plugin_manager', manager)
    library_view = QtWidgets.QWidget()
    panel = LibrarySearchPanel(library_view)
    grouped = [(songs, [QuickResult('songs', 1, 'Amazing Grace'), QuickResult('songs', 2, 'Grace Alone')]),
               (bibles, [QuickResult('bibles', 'Eph 2:8', 'Eph 2:8', 'For by grace')])]
    return panel, library_view, grouped


def _cards(panel):
    return [panel.results.itemWidget(panel.results.item(i)) for i in range(panel.results.count())
            if panel.results.itemWidget(panel.results.item(i))]


def test_search_shows_cards_and_hides_library(settings, registry):
    panel, library_view, grouped = _panel(registry)
    with patch('openlp.core.widgets.librarysearch.search_all', return_value=grouped):
        panel.search_edit.setText('grace')
        panel.run_search()
    assert [card.result.title for card in _cards(panel)] == ['Amazing Grace', 'Grace Alone', 'Eph 2:8']
    assert library_view.isHidden()
    assert not panel.results.isHidden()
    # Chips: All + one per searchable plugin, built once
    assert [chip.text() for chip in panel.chip_group.buttons()] == ['All', 'Songs', 'Bibles']


def test_filter_chip_limits_results(settings, registry):
    panel, _, grouped = _panel(registry)
    with patch('openlp.core.widgets.librarysearch.search_all', return_value=grouped):
        panel.search_edit.setText('grace')
        panel.run_search()
        panel.chip_group.buttons()[2].setChecked(True)
    assert [card.result.item_id for card in _cards(panel)] == ['Eph 2:8']


def test_escape_clears_search_and_shows_library_again(settings, registry):
    panel, library_view, grouped = _panel(registry)
    with patch('openlp.core.widgets.librarysearch.search_all', return_value=grouped):
        panel.search_edit.setText('grace')
        panel.run_search()
        QTest.keyClick(panel.search_edit, QtCore.Qt.Key.Key_Escape)
    assert panel.search_edit.text() == ''
    assert not library_view.isHidden()


def test_card_actions(settings, registry):
    on_action = MagicMock()
    result = QuickResult('songs', 1, 'Amazing Grace')
    card = ResultCard(result, None, on_action)
    card.action_buttons[1].click()
    on_action.assert_called_once_with(QuickAction.Live, result)


def test_card_action_runs_and_remembers(settings, registry):
    panel, _, _ = _panel(registry)
    result = QuickResult('songs', 1, 'Amazing Grace')
    with patch('openlp.core.widgets.librarysearch.run_action', return_value=True) as mocked_run, \
            patch('openlp.core.widgets.librarysearch.remember_recent') as mocked_remember:
        panel.on_card_action(QuickAction.AddToService, result)
    mocked_run.assert_called_once_with(QuickAction.AddToService, result)
    mocked_remember.assert_called_once_with(result)
