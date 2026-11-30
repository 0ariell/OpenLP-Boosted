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
Package to test the :mod:`~openlp.core.ui.quicksearch` module.
"""
from unittest.mock import MagicMock, patch

import pytest
from PySide6 import QtCore
from PySide6.QtTest import QTest

from openlp.core.lib.plugin import PluginStatus
from openlp.core.ui.quicksearch import QuickAction, QuickResult, QuickSearchDialog, _format_result, run_action, \
    search_all


def _plugin(name, rows=None, active=True, has_search=True):
    plugin = MagicMock()
    plugin.name = name
    plugin.status = PluginStatus.Active if active else PluginStatus.Inactive
    plugin.media_item.has_search = has_search
    plugin.media_item.search.return_value = rows or []
    return plugin


def _manager(plugins):
    manager = MagicMock()
    manager.get_plugin_by_name.side_effect = lambda name: plugins.get(name)
    return manager


def test_format_result_song():
    """Songs show the alternate title as a subtitle"""
    result = _format_result('songs', [3, 'Amazing Grace', 'Old hymn'])
    assert result == QuickResult('songs', 3, 'Amazing Grace', 'Old hymn')


def test_format_result_bible():
    """Bible results show the reference as title and the text as subtitle"""
    result = _format_result('bibles', ['John 3:16', 'For God so loved the world'])
    assert result.item_id == 'John 3:16'
    assert result.title == 'John 3:16'
    assert result.subtitle == 'For God so loved the world'


def test_format_result_long_bible_text_is_shortened():
    result = _format_result('bibles', ['Ps 119', 'x' * 500])
    assert len(result.subtitle) == 120
    assert result.subtitle.endswith('...')


def test_format_result_empty():
    assert _format_result('songs', []) is None


def test_search_all_too_short():
    """Nothing is searched for very short strings"""
    manager = _manager({})
    assert search_all('a', manager) == []
    manager.get_plugin_by_name.assert_not_called()


def test_search_all_groups_and_skips_inactive():
    """Only active, searchable plugins with results are returned, in order"""
    songs = _plugin('songs', [[1, 'Song one', ''], [2, 'Song two', '']])
    bibles = _plugin('bibles', [])
    custom = _plugin('custom', [[5, 'Welcome']], active=False)
    images = _plugin('images', [['/a.png', 'a.png']], has_search=False)
    media = _plugin('media', [['/v.mp4', 'v.mp4']])
    manager = _manager({'songs': songs, 'bibles': bibles, 'custom': custom, 'images': images, 'media': media})

    grouped = search_all('  so  ', manager)

    assert [plugin for plugin, _ in grouped] == [songs, media]
    assert [result.title for result in grouped[0][1]] == ['Song one', 'Song two']
    songs.media_item.search.assert_called_once_with('so', False)
    custom.media_item.search.assert_not_called()


def test_search_all_limits_results():
    songs = _plugin('songs', [[i, f'Song {i}', ''] for i in range(30)])
    grouped = search_all('song', _manager({'songs': songs}), max_per_plugin=5)
    assert len(grouped[0][1]) == 5


def test_search_all_survives_plugin_errors():
    """A failing plugin does not break the whole search"""
    songs = _plugin('songs')
    songs.media_item.search.side_effect = RuntimeError('boom')
    custom = _plugin('custom', [[1, 'Welcome']])
    grouped = search_all('wel', _manager({'songs': songs, 'custom': custom}))
    assert [plugin for plugin, _ in grouped] == [custom]


def test_run_action_live():
    songs = _plugin('songs')
    assert run_action(QuickAction.Live, QuickResult('songs', 7, 'x'), _manager({'songs': songs})) is True
    songs.media_item.go_live.assert_called_once_with(7)


def test_run_action_add_to_service():
    songs = _plugin('songs')
    item = songs.media_item.create_item_from_id.return_value
    assert run_action(QuickAction.AddToService, QuickResult('songs', 7, 'x'), _manager({'songs': songs})) is True
    songs.media_item.create_item_from_id.assert_called_once_with(7)
    songs.media_item.add_to_service.assert_called_once_with(item)


def test_run_action_preview(registry):
    songs = _plugin('songs')
    preview_controller = MagicMock()
    registry.register('preview_controller', preview_controller)
    assert run_action(QuickAction.Preview, QuickResult('songs', 7, 'x'), _manager({'songs': songs})) is True
    service_item = songs.media_item.build_service_item.return_value
    preview_controller.add_service_item.assert_called_once_with(service_item)
    assert service_item.from_plugin is True


def test_run_action_inactive_plugin():
    songs = _plugin('songs', active=False)
    assert run_action(QuickAction.Live, QuickResult('songs', 7, 'x'), _manager({'songs': songs})) is False
    songs.media_item.go_live.assert_not_called()


@pytest.fixture
def dialog(settings):
    return QuickSearchDialog()


def test_dialog_keyboard_actions(dialog, registry, monkeypatch):
    """Enter previews, Ctrl+Enter goes live and Shift+Enter adds to the service"""
    songs = _plugin('songs', [[1, 'Song one', ''], [2, 'Song two', '']])
    registry.register('plugin_manager', _manager({'songs': songs}))
    calls = []
    monkeypatch.setattr('openlp.core.ui.quicksearch.run_action', lambda action, result: calls.append((action, result)))
    dialog.search_input.setText('song')
    dialog.run_search()
    # A header plus two results; the first result is selected
    assert dialog.results_list.count() == 3
    assert dialog.current_result().item_id == 1

    QTest.keyClick(dialog.search_input, QtCore.Qt.Key.Key_Down)
    assert dialog.current_result().item_id == 2
    QTest.keyClick(dialog.search_input, QtCore.Qt.Key.Key_Return, QtCore.Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(dialog.search_input, QtCore.Qt.Key.Key_Return, QtCore.Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(dialog.search_input, QtCore.Qt.Key.Key_Return)
    assert [action for action, _ in calls] == [QuickAction.Live, QuickAction.AddToService, QuickAction.Preview]
    assert all(result.item_id == 2 for _, result in calls)


def test_dialog_no_results(dialog, registry):
    registry.register('plugin_manager', _manager({'songs': _plugin('songs', [])}))
    dialog.search_input.setText('zzz')
    dialog.run_search()
    assert dialog.results_list.count() == 1
    assert dialog.current_result() is None


def test_recents_are_remembered_newest_first_without_duplicates(settings):
    from openlp.core.ui.quicksearch import MAX_RECENTS, load_recents, remember_recent
    assert load_recents(settings) == []
    remember_recent(QuickResult('songs', 1, 'One'), settings)
    remember_recent(QuickResult('bibles', 'John 3:16', 'John 3:16', 'For God'), settings)
    remember_recent(QuickResult('songs', 1, 'One'), settings)
    assert [(r.plugin_name, r.item_id) for r in load_recents(settings)] == [('songs', 1), ('bibles', 'John 3:16')]
    for i in range(20):
        remember_recent(QuickResult('custom', i, str(i)), settings)
    assert len(load_recents(settings)) == MAX_RECENTS


def test_empty_search_shows_recents(dialog, registry, settings):
    from openlp.core.ui.quicksearch import remember_recent
    registry.register('plugin_manager', _manager({'songs': _plugin('songs')}))
    remember_recent(QuickResult('songs', 4, 'Amazing Grace'), settings)
    dialog.search_input.setText('')
    dialog.run_search()
    assert dialog.results_list.count() == 2
    assert dialog.current_result().item_id == 4


def test_trigger_remembers_successful_action(dialog, registry, settings, monkeypatch):
    from openlp.core.ui.quicksearch import load_recents
    songs = _plugin('songs', [[9, 'Nine', '']])
    registry.register('plugin_manager', _manager({'songs': songs}))
    monkeypatch.setattr('openlp.core.ui.quicksearch.run_action', lambda action, result: True)
    dialog.search_input.setText('nine')
    dialog.run_search()
    dialog.trigger(QuickAction.Preview)
    assert [r.item_id for r in load_recents(settings)] == [9]


def test_search_commands_matches_words_ignoring_accents_and_case(qapp):
    from PySide6 import QtGui
    from openlp.core.ui.quicksearch import search_commands
    blank = QtGui.QAction('Show &Black')
    settings_action = QtGui.QAction('&Configurar OpenLP...')
    theme = QtGui.QAction('Show Theme')
    commands = [(blank, 'Live Toolbar'), (settings_action, 'Settings'), (theme, 'Live Toolbar')]
    assert search_commands('black', commands) == [(blank, 'Live Toolbar')]
    assert search_commands('CONFIGURAR', commands) == [(settings_action, 'Settings')]
    assert [a for a, _ in search_commands('show', commands)] == [blank, theme]
    assert [a for a, _ in search_commands('live tool', commands)] == [blank, theme]


def test_collect_commands_walks_menus(qapp):
    from PySide6 import QtWidgets
    from openlp.core.ui.quicksearch import collect_commands
    window = QtWidgets.QMainWindow()
    bar = window.menuBar()
    menu = QtWidgets.QMenu('&Tools', bar)
    sub = QtWidgets.QMenu('Export', menu)
    bar.addMenu(menu)
    menu.addMenu(sub)
    exported = sub.addAction('Export theme')
    plain = menu.addAction('&Open data folder')
    menu.addSeparator()
    commands = dict((action.text(), where) for action, where in collect_commands(window))
    assert commands[plain.text()] == 'Tools'
    assert commands[exported.text()] == 'Tools › Export'


def test_dialog_runs_command(dialog, registry):
    from PySide6 import QtGui
    action = QtGui.QAction('Show Black', dialog)
    triggered = MagicMock()
    action.triggered.connect(triggered)
    with patch('openlp.core.ui.quicksearch.collect_commands', return_value=[(action, 'Live')]):
        dialog.search_input.setText('> black')
        dialog.run_search()
        assert dialog.current_result() is action
        dialog.trigger(QuickAction.Preview)
    triggered.assert_called_once()
