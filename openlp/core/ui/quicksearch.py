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
The :mod:`~openlp.core.ui.quicksearch` module provides a global "quick search" popup.

From anywhere in the application the operator presses Ctrl+K, types a few letters of a song title, a Bible reference
(e.g. "John 3:16"), a custom slide or a file name and acts on the result with the keyboard:

* ``Enter``: show it in the preview panel
* ``Ctrl+Enter``: send it straight to the live screen
* ``Shift+Enter``: add it to the end of the service
"""
import json
import logging
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any

from PySide6 import QtCore, QtGui, QtWidgets

from openlp.core.common.actions import ActionList
from openlp.core.common.i18n import translate
from openlp.core.common.registry import Registry
from openlp.core.lib import ServiceItemContext
from openlp.core.lib.plugin import PluginStatus


log = logging.getLogger(__name__)

# Plugins searched, in the order their results are shown
SEARCH_PLUGINS = ['songs', 'bibles', 'custom', 'images', 'media', 'presentations']
MAX_RESULTS_PER_PLUGIN = 8
MIN_SEARCH_LENGTH = 2
SEARCH_DELAY_MS = 180
MAX_RECENTS = 8
RECENTS_SETTING = 'advanced/quick search recents'
COMMAND_PREFIX = '>'
MAX_COMMANDS = 30


class QuickAction:
    """
    What to do with the selected result.
    """
    Preview = 'preview'
    Live = 'live'
    AddToService = 'add'


@dataclass
class QuickResult:
    """
    A single quick search result.
    """
    plugin_name: str
    item_id: Any
    title: str
    subtitle: str = ''


def _format_result(plugin_name, row):
    """
    Turn a row returned by a media item's ``search()`` method into a :class:`QuickResult`.

    Plugins return slightly different shapes:
    * songs: ``[id, title, alternate_title]``
    * bibles: ``[reference, verse_text]``
    * custom: ``[id, title]``
    * images / media / presentations: ``[file_path, display_name]``
    """
    if not row:
        return None
    item_id = row[0]
    title = str(row[1]) if len(row) > 1 and row[1] else str(item_id)
    subtitle = ''
    if plugin_name == 'songs' and len(row) > 2 and row[2]:
        subtitle = str(row[2])
    elif plugin_name == 'bibles':
        # Show the reference as title and the start of the text as a subtitle
        title, subtitle = str(item_id), title
        if len(row) > 2:
            item_id = [row[2], item_id]
            subtitle = f'{row[2]} · {subtitle}'
        if len(subtitle) > 120:
            subtitle = subtitle[:117] + '...'
    return QuickResult(plugin_name, item_id, title, subtitle)


def _plugin_title(plugin):
    """
    The translated, plural name of a plugin (e.g. "Songs"), used as a heading for its results.
    """
    try:
        title = plugin.name_strings['plural']
    except (AttributeError, KeyError, TypeError):
        title = None
    return title if isinstance(title, str) and title else str(plugin.name)


def search_all(text, plugin_manager=None, max_per_plugin=MAX_RESULTS_PER_PLUGIN, category=None, library=False):
    """
    Search every active plugin that supports searching.

    :param str text: The text to search for
    :param plugin_manager: The plugin manager to use (defaults to the registered one)
    :param int max_per_plugin: The maximum number of results to return for each plugin
    :param str | None category: Limit the query to one content type
    :param bool library: Use the library's browse and ranking behavior
    :return: A list of ``(plugin, [QuickResult, ...])`` tuples, only for plugins that found something
    """
    text = text.strip()
    if category is None and len(text) < MIN_SEARCH_LENGTH:
        return []
    plugin_manager = plugin_manager or Registry().get('plugin_manager')
    grouped = []
    for name in ((category,) if category else SEARCH_PLUGINS):
        plugin = plugin_manager.get_plugin_by_name(name)
        if not plugin or plugin.status != PluginStatus.Active or not plugin.media_item or \
                not getattr(plugin.media_item, 'has_search', False):
            continue
        try:
            if library and name == 'bibles':
                rows = plugin.media_item.search_library(text, max_per_plugin, references_only=category is None)
            elif library and name == 'songs':
                rows = plugin.media_item.search_library(text, max_per_plugin)
            else:
                rows = plugin.media_item.search(text, False) or []
        except Exception:
            log.exception('Quick search failed for plugin %s', name)
            continue
        results = [result for result in (_format_result(name, row) for row in rows[:max_per_plugin]) if result]
        if results:
            grouped.append((plugin, results))
    return grouped


def _normalise(text):
    """
    Lower case text without accents and mnemonics, for matching what the user types.
    """
    text = unicodedata.normalize('NFKD', (text or '').replace('&', ''))
    return ''.join(char for char in text if not unicodedata.combining(char)).lower()


def _walk_menu(menu, path=''):
    for action in menu.actions():
        if action.isSeparator():
            continue
        submenu = action.menu()
        if submenu is not None:
            yield from _walk_menu(submenu, (path + ' › ' if path else '') + action.text().replace('&', ''))
        else:
            yield action, path


def collect_commands(main_window=None):
    """
    All the commands the user can run: the actions in the menus and those that have shortcuts.

    :return list[tuple[QtGui.QAction, str]]: The action and where it lives (menu path or category)
    """
    commands = []
    seen = set()

    def add(action, where):
        if id(action) in seen or not action.text().replace('&', '').strip() or not action.isVisible():
            return
        seen.add(id(action))
        commands.append((action, str(where) if where else ''))

    if main_window is not None and main_window.menuBar() is not None:
        for menu_action in main_window.menuBar().actions():
            if menu_action.menu() is not None:
                for action, path in _walk_menu(menu_action.menu(), menu_action.text().replace('&', '')):
                    add(action, path)
    for category in ActionList.get_instance().categories:
        for action in category.actions:
            add(action, category.name)
    return commands


def search_commands(text, commands):
    """
    Find the commands matching every word of ``text`` (accents and case are ignored).

    :return list[tuple[QtGui.QAction, str]]:
    """
    words = _normalise(text).split()
    found = []
    for action, where in commands:
        haystack = _normalise(action.text() + ' ' + where + ' ' + action.toolTip())
        if all(word in haystack for word in words):
            found.append((action, where))
    # Commands whose name starts with what was typed first
    first = words[0] if words else ''
    found.sort(key=lambda command: (not _normalise(command[0].text()).startswith(first), _normalise(command[0].text())))
    return found[:MAX_COMMANDS]


def load_recents(settings=None):
    """
    The results that were used most recently, newest first.

    :return list[QuickResult]:
    """
    settings = settings or Registry().get('settings')
    try:
        raw = json.loads(settings.value(RECENTS_SETTING) or '[]')
        return [QuickResult(**entry) for entry in raw][:MAX_RECENTS]
    except (TypeError, ValueError):
        return []


def remember_recent(result, settings=None):
    """
    Put a result at the top of the recently used list.
    """
    settings = settings or Registry().get('settings')
    recents = [recent for recent in load_recents(settings)
               if (recent.plugin_name, recent.item_id) != (result.plugin_name, result.item_id)]
    recents.insert(0, result)
    try:
        settings.setValue(RECENTS_SETTING, json.dumps([asdict(recent) for recent in recents[:MAX_RECENTS]]))
    except TypeError:
        # An id that cannot be stored (should not happen: ids are numbers, references or paths as text)
        log.warning('Could not remember the quick search result %s', result)


def run_action(action, result, plugin_manager=None):
    """
    Preview, send live or add to the service the given result.

    :param str action: One of the :class:`QuickAction` values
    :param QuickResult result: The selected result
    :return: True if the action was carried out
    """
    plugin_manager = plugin_manager or Registry().get('plugin_manager')
    plugin = plugin_manager.get_plugin_by_name(result.plugin_name)
    if not plugin or plugin.status != PluginStatus.Active or not plugin.media_item:
        return False
    media_item = plugin.media_item
    if action == QuickAction.Live:
        media_item.go_live(result.item_id)
        return True
    item = media_item.create_item_from_id(result.item_id)
    if not item:
        return False
    if action == QuickAction.AddToService:
        media_item.add_to_service(item)
        return True
    service_item = media_item.build_service_item(item, context=ServiceItemContext.Preview)
    if not service_item:
        return False
    service_item.from_plugin = True
    Registry().get('preview_controller').add_service_item(service_item)
    return True


class QuickSearchDialog(QtWidgets.QDialog):
    """
    A frameless popup for searching the whole library from the keyboard.
    """
    def __init__(self, parent=None):
        super().__init__(parent, QtCore.Qt.WindowType.FramelessWindowHint | QtCore.Qt.WindowType.Dialog)
        self.setObjectName('quick_search')
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setup_ui()
        self.retranslate_ui()
        self.search_timer = QtCore.QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(SEARCH_DELAY_MS)
        self.search_timer.timeout.connect(self.run_search)
        self.search_input.textChanged.connect(self.search_timer.start)
        self.results_list.itemActivated.connect(lambda _item: self.trigger(QuickAction.Preview))
        self.search_input.installEventFilter(self)

    def setup_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.panel = QtWidgets.QFrame(self)
        self.panel.setObjectName('quick_search_panel')
        outer.addWidget(self.panel)
        layout = QtWidgets.QVBoxLayout(self.panel)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        self.search_input = QtWidgets.QLineEdit(self.panel)
        self.search_input.setObjectName('quick_search_input')
        self.search_input.setClearButtonEnabled(True)
        layout.addWidget(self.search_input)
        self.results_list = QtWidgets.QListWidget(self.panel)
        self.results_list.setObjectName('quick_search_results')
        self.results_list.setUniformItemSizes(False)
        self.results_list.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results_list.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.results_list, stretch=1)
        self.hint_label = QtWidgets.QLabel(self.panel)
        self.hint_label.setObjectName('quick_search_hint')
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)
        shadow = QtWidgets.QGraphicsDropShadowEffect(self.panel)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 12)
        shadow.setColor(QtGui.QColor(0, 0, 0, 140))
        self.panel.setGraphicsEffect(shadow)
        self.resize(680, 460)

    def retranslate_ui(self):
        self.search_input.setPlaceholderText(
            translate('OpenLP.QuickSearch', 'Search songs, Bible references, slides, images and media...  '
                                            '(type > for commands)'))
        self.hint_label.setText(
            translate('OpenLP.QuickSearch',
                      '<b>Enter</b> preview &nbsp;·&nbsp; <b>Ctrl+Enter</b> go live &nbsp;·&nbsp; '
                      '<b>Shift+Enter</b> add to service &nbsp;·&nbsp; <b>Esc</b> close'))
        self.empty_text = translate('OpenLP.QuickSearch', 'No results. Try part of a title or a reference like '
                                                          '"John 3:16".')

    def open_search(self):
        """
        Show the popup, centred near the top of the main window.
        """
        parent = self.parentWidget()
        if parent:
            geometry = parent.geometry()
            width = min(680, max(420, geometry.width() - 80))
            self.resize(width, 460)
            self.move(geometry.x() + (geometry.width() - width) // 2, geometry.y() + 90)
        self.search_input.selectAll()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search_input.setFocus()
        self.run_search()

    def run_search(self):
        """
        Search all the plugins and fill the result list.
        """
        self.search_timer.stop()
        text = self.search_input.text()
        self.results_list.clear()
        if not text.strip():
            self.show_recents()
            return
        if text.lstrip().startswith(COMMAND_PREFIX):
            self.show_commands(text.lstrip()[len(COMMAND_PREFIX):])
            return
        if len(text.strip()) < MIN_SEARCH_LENGTH:
            return
        grouped = search_all(text)
        if not grouped:
            placeholder = QtWidgets.QListWidgetItem(self.empty_text)
            placeholder.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
            self.results_list.addItem(placeholder)
            return
        for plugin, results in grouped:
            header = QtWidgets.QListWidgetItem(_plugin_title(plugin))
            header.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
            font = header.font()
            font.setBold(True)
            font.setPointSizeF(max(font.pointSizeF() - 1, 7))
            header.setFont(font)
            self.results_list.addItem(header)
            icon = getattr(plugin, 'icon', None)
            for result in results:
                text = result.title if not result.subtitle else f'{result.title}\n{result.subtitle}'
                item = QtWidgets.QListWidgetItem(text)
                if isinstance(icon, QtGui.QIcon):
                    item.setIcon(icon)
                item.setData(QtCore.Qt.ItemDataRole.UserRole, result)
                item.setToolTip(text)
                self.results_list.addItem(item)
        self._select_next(0, 1)

    def show_commands(self, text):
        """
        List the commands (menu entries and actions with shortcuts) that match the text after ">".
        """
        commands = search_commands(text, collect_commands(self.parentWidget()))
        if not commands:
            placeholder = QtWidgets.QListWidgetItem(translate('OpenLP.QuickSearch', 'No command matches.'))
            placeholder.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
            self.results_list.addItem(placeholder)
            return
        for action, where in commands:
            label = action.text().replace('&', '')
            shortcut = action.shortcut().toString(QtGui.QKeySequence.SequenceFormat.NativeText)
            line = '{label}    {shortcut}'.format(label=label, shortcut=shortcut) if shortcut else label
            item = QtWidgets.QListWidgetItem(line + ('\n' + where if where else ''))
            if not action.icon().isNull():
                item.setIcon(action.icon())
            if not action.isEnabled():
                item.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
            item.setData(QtCore.Qt.ItemDataRole.UserRole, action)
            self.results_list.addItem(item)
        self._select_next(0, 1)

    def show_recents(self):
        """
        Show the recently used results, so that a song used a minute ago is one key away.
        """
        recents = load_recents()
        if not recents:
            return
        header = QtWidgets.QListWidgetItem(translate('OpenLP.QuickSearch', 'Recently used'))
        header.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
        font = header.font()
        font.setBold(True)
        header.setFont(font)
        self.results_list.addItem(header)
        plugin_manager = Registry().get('plugin_manager')
        for result in recents:
            plugin = plugin_manager.get_plugin_by_name(result.plugin_name)
            if not plugin or plugin.status != PluginStatus.Active:
                continue
            text = result.title if not result.subtitle else f'{result.title}\n{result.subtitle}'
            item = QtWidgets.QListWidgetItem(text)
            icon = getattr(plugin, 'icon', None)
            if isinstance(icon, QtGui.QIcon):
                item.setIcon(icon)
            item.setData(QtCore.Qt.ItemDataRole.UserRole, result)
            self.results_list.addItem(item)
        self._select_next(0, 1)

    def selectable_rows(self):
        return [row for row in range(self.results_list.count())
                if self.results_list.item(row).flags() & QtCore.Qt.ItemFlag.ItemIsSelectable]

    def _select_next(self, start, step):
        rows = self.selectable_rows()
        if not rows:
            return
        if step > 0:
            candidates = [row for row in rows if row >= start]
            row = candidates[0] if candidates else rows[0]
        else:
            candidates = [row for row in rows if row <= start]
            row = candidates[-1] if candidates else rows[-1]
        self.results_list.setCurrentRow(row)

    def current_result(self):
        item = self.results_list.currentItem()
        if item is None:
            return None
        return item.data(QtCore.Qt.ItemDataRole.UserRole)

    def trigger(self, action):
        """
        Carry out the action on the selected result and close the popup.
        """
        if self.search_timer.isActive():
            self.run_search()
        result = self.current_result()
        if isinstance(result, QtGui.QAction):
            # A command: run it, whatever modifier was used
            self.hide()
            result.trigger()
            return
        if not isinstance(result, QuickResult):
            return
        self.hide()
        try:
            if run_action(action, result):
                remember_recent(result)
        except Exception:
            log.exception('Quick search action %s failed', action)

    def eventFilter(self, obj, event):
        if obj is self.search_input and event.type() == QtCore.QEvent.Type.KeyPress:
            key = event.key()
            modifiers = event.modifiers()
            if key in (QtCore.Qt.Key.Key_Down, QtCore.Qt.Key.Key_Tab):
                self._select_next(self.results_list.currentRow() + 1, 1)
                return True
            if key in (QtCore.Qt.Key.Key_Up, QtCore.Qt.Key.Key_Backtab):
                self._select_next(self.results_list.currentRow() - 1, -1)
                return True
            if key in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter):
                if modifiers & QtCore.Qt.KeyboardModifier.ControlModifier:
                    self.trigger(QuickAction.Live)
                elif modifiers & QtCore.Qt.KeyboardModifier.ShiftModifier:
                    self.trigger(QuickAction.AddToService)
                else:
                    self.trigger(QuickAction.Preview)
                return True
            if key == QtCore.Qt.Key.Key_Escape:
                self.hide()
                return True
        return super().eventFilter(obj, event)
