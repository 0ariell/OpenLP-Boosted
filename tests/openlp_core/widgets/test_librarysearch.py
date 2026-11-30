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
from openlp.core.widgets.librarysearch import RESULT_ROLE, LibrarySearchPanel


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
    library_view = QtWidgets.QToolBox()
    library_view.addItem(QtWidgets.QWidget(), 'Songs')
    bibles.media_item.search_options.return_value = [{'list': ['KJV'], 'selected': 'KJV'}]
    bibles.media_item.bible.name = 'KJV'
    bibles.media_item.library_books.return_value = ['John']
    bibles.media_item.library_chapter_count.return_value = 21
    panel = LibrarySearchPanel(library_view)
    panel.refresh()
    grouped = [(songs, [QuickResult('songs', 1, 'Amazing Grace'), QuickResult('songs', 2, 'Grace Alone')]),
               (bibles, [QuickResult('bibles', 'Eph 2:8', 'Eph 2:8', 'For by grace')])]
    return panel, library_view, grouped


def test_search_selects_result_and_shows_shared_actions(settings, registry):
    panel, library_view, grouped = _panel(registry)
    with patch('openlp.core.widgets.librarysearch.search_all', return_value=grouped):
        panel.search_edit.setText('grace')
        panel.run_search()
    assert panel.results.count() == 3
    assert panel.results.currentItem().data(RESULT_ROLE).title == 'Amazing Grace'
    assert library_view.isHidden()
    assert panel.add.isEnabled()


def test_select_bible_exposes_version_and_searches_only_bible(settings, registry):
    panel, _, grouped = _panel(registry)
    with patch('openlp.core.widgets.librarysearch.search_all', return_value=grouped[1:]) as search:
        panel.category.setCurrentIndex(panel.category.findData('bibles'))
        panel.search_edit.setText('grace')
        panel.run_search()
    assert search.call_args.kwargs['category'] == 'bibles'
    assert panel.results.currentItem().data(RESULT_ROLE).item_id == 'Eph 2:8'
    assert panel.version.currentText() == 'KJV'
    assert panel.books == ['John']


def test_escape_clears_search_without_switching_views(settings, registry):
    panel, library_view, grouped = _panel(registry)
    with patch('openlp.core.widgets.librarysearch.search_all', return_value=grouped):
        panel.search_edit.setText('grace')
        panel.run_search()
        QTest.keyClick(panel.search_edit, QtCore.Qt.Key.Key_Escape)
    assert panel.search_edit.text() == ''
    assert library_view.isHidden()


def test_management_tools_are_explicit(settings, registry):
    panel, library_view, _ = _panel(registry)
    panel.manage.click()
    assert not library_view.isHidden()
    assert panel.results.isHidden()
    panel.manage.click()
    assert library_view.isHidden()


def test_shared_action_acts_on_selected_row(settings, registry):
    panel, _, grouped = _panel(registry)
    with patch('openlp.core.widgets.librarysearch.search_all', return_value=grouped):
        panel.search_edit.setText('grace')
        panel.run_search()
    panel.results.setCurrentRow(1)
    result = grouped[0][1][1]
    with patch('openlp.core.widgets.librarysearch.run_action', return_value=True) as run, \
            patch('openlp.core.widgets.librarysearch.remember_recent') as remember:
        panel.add.click()
    run.assert_called_once_with(QuickAction.AddToService, result)
    remember.assert_called_once_with(result)


def test_browse_bible_books_and_chapters_in_same_list(settings, registry):
    panel, _, _ = _panel(registry)
    panel.category.setCurrentIndex(panel.category.findData('bibles'))
    assert panel.results.currentItem().text() == 'John'
    panel.results.itemClicked.emit(panel.results.currentItem())
    assert panel.results.count() == 21
    assert panel.results.currentItem().text() == 'John 1'
