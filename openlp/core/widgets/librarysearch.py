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
"""The library's common browse, search and selection surface."""
from PySide6 import QtCore, QtWidgets

from openlp.core.common.i18n import translate
from openlp.core.common.registry import Registry
from openlp.core.lib.plugin import PluginStatus
from openlp.core.ui.icons import UiIcons
from openlp.core.ui.quicksearch import MIN_SEARCH_LENGTH, SEARCH_DELAY_MS, SEARCH_PLUGINS, QuickAction, _normalise, \
    _plugin_title, collect_commands, load_recents, remember_recent, run_action, search_all, search_commands

RESULTS_PER_PLUGIN = 40
RESULT_ROLE = QtCore.Qt.ItemDataRole.UserRole


def library_text(text):
    return translate('OpenLP.LibrarySearch', text)


class LibrarySearchPanel(QtWidgets.QWidget):
    """Search or browse one list, then act on the selected item."""

    def __init__(self, library_view, parent=None):
        super().__init__(parent)
        self.setObjectName('library_search')
        self.library_view = library_view
        self.plugins = {}
        self.commands = []
        self.bible_configuration = None
        self.books = []
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        self.category = QtWidgets.QComboBox(self)
        self.category.setAccessibleName(library_text('Content type'))
        bar.addWidget(self.category, 1)
        self.manage = QtWidgets.QPushButton(library_text('Manage'), self)
        self.manage.setCheckable(True)
        self.manage.toggled.connect(self.set_management_visible)
        bar.addWidget(self.manage)
        layout.addLayout(bar)

        self.search_edit = QtWidgets.QLineEdit(self)
        self.search_edit.setObjectName('library_search_edit')
        self.search_edit.setAccessibleName(library_text('Search the whole library'))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(UiIcons().search, QtWidgets.QLineEdit.ActionPosition.LeadingPosition)
        layout.addWidget(self.search_edit)

        self.bible_controls = QtWidgets.QWidget(self)
        bible_row = QtWidgets.QHBoxLayout(self.bible_controls)
        bible_row.setContentsMargins(0, 0, 0, 0)
        self.version = QtWidgets.QComboBox(self.bible_controls)
        versions_label = QtWidgets.QLabel(library_text('Bible version'), self.bible_controls)
        versions_label.setBuddy(self.version)
        bible_row.addWidget(versions_label)
        bible_row.addWidget(self.version, 1)
        self.import_bible = QtWidgets.QPushButton(library_text('Import Bible'), self.bible_controls)
        self.import_bible.clicked.connect(self.import_bible_clicked)
        bible_row.addWidget(self.import_bible)
        layout.addWidget(self.bible_controls)

        self.results = QtWidgets.QListWidget(self)
        self.results.setObjectName('library_results')
        self.results.setAccessibleName(library_text('Results'))
        self.results.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.results.setWordWrap(True)
        self.results.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.currentItemChanged.connect(self.update_selection)
        self.results.itemActivated.connect(self.activate_item)
        self.results.itemClicked.connect(self.preview_clicked_result)
        self.results.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.results.customContextMenuRequested.connect(self.open_result_menu)
        layout.addWidget(self.results, stretch=1)

        self.status = QtWidgets.QLabel(self)
        self.status.setObjectName('library_results_status')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.actions = QtWidgets.QWidget(self)
        actions_layout = QtWidgets.QHBoxLayout(self.actions)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        self.add = QtWidgets.QPushButton(library_text('Add to service'), self.actions)
        self.add.setObjectName('library_add_to_service')
        self.add.clicked.connect(lambda: self.apply_action(QuickAction.AddToService))
        actions_layout.addWidget(self.add)
        self.result_menu = QtWidgets.QMenu(self)
        self.preview = self.result_menu.addAction(library_text('Preview'))
        self.preview.triggered.connect(lambda: self.apply_action(QuickAction.Preview))
        self.live = self.result_menu.addAction(library_text('Go live'))
        self.live.triggered.connect(lambda: self.apply_action(QuickAction.Live))
        self.edit = self.result_menu.addAction(library_text('Edit'))
        self.edit.triggered.connect(self.edit_selected_result)
        self.more = QtWidgets.QToolButton(self.actions)
        self.more.setText('…')
        self.more.setAccessibleName(library_text('More actions'))
        self.more.setToolTip(library_text('More actions'))
        self.more.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.more.setMenu(self.result_menu)
        actions_layout.addWidget(self.more)
        layout.addWidget(self.actions)

        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(SEARCH_DELAY_MS)
        self.timer.timeout.connect(self.run_search)
        self.search_edit.textChanged.connect(self.schedule_search)
        self.search_edit.returnPressed.connect(self.enter_search)
        self.search_edit.installEventFilter(self)
        self.category.currentIndexChanged.connect(self.refresh_category)
        self.version.activated.connect(self.change_version)
        self.bible_controls.hide()
        self.library_view.hide()
        self.update_selection()

    def refresh(self):
        """Update the categories after plugins have registered their library views."""
        selected = self.category.currentData()
        manager = Registry().get('plugin_manager')
        self.plugins = {}
        if manager:
            for name in SEARCH_PLUGINS:
                plugin = manager.get_plugin_by_name(name)
                if plugin and plugin.status == PluginStatus.Active and getattr(plugin.media_item, 'has_search', False):
                    self.plugins[name] = plugin
        with QtCore.QSignalBlocker(self.category):
            self.category.clear()
            self.category.addItem(library_text('All'), None)
            for name, plugin in self.plugins.items():
                self.category.addItem(_plugin_title(plugin), name)
            index = self.category.findData(selected)
            self.category.setCurrentIndex(max(0, index))
        self.refresh_category()

    def refresh_category(self):
        category = self.category.currentData()
        self.manage.setEnabled(self.manage.isChecked() or bool(self.library_view.count()))
        self.bible_controls.setVisible(category == 'bibles' and not self.manage.isChecked())
        placeholders = {
            'bibles': library_text('Passage or words, e.g. John 3:16'),
            'songs': library_text('Song title or a line of lyrics'),
        }
        self.search_edit.setPlaceholderText(placeholders.get(category, library_text('Search the whole library')))
        self.refresh_bibles()
        if self.manage.isChecked():
            self.select_management_category()
        else:
            self.run_search()

    def refresh_bibles(self):
        plugin = self.plugins.get('bibles') if self.category.currentData() == 'bibles' else None
        if not plugin:
            self.bible_configuration = None
            self.books = []
            return
        media_item = plugin.media_item
        option = media_item.search_options('primary bible')[0]
        actual_bible = media_item.bible.name if media_item.bible else None
        configuration = (tuple(option['list']), actual_bible)
        if configuration == self.bible_configuration:
            return
        self.bible_configuration = configuration
        with QtCore.QSignalBlocker(self.version):
            self.version.clear()
            self.version.addItems(sorted(option['list'], key=str.casefold))
            self.version.setCurrentIndex(self.version.findText(actual_bible or ''))
        self.version.setVisible(bool(option['list']))
        self.version.setEnabled(bool(option['list']))
        online = media_item.bible is not None and media_item.bible.is_web_bible is True
        self.search_edit.setPlaceholderText(library_text('Bible reference, e.g. John 3:16') if online else
                                            library_text('Passage or words, e.g. John 3:16'))
        self.import_bible.setVisible(not option['list'])
        self.books = media_item.library_books()

    def change_version(self, index):
        self.plugins['bibles'].media_item.set_search_option('primary bible', self.version.itemText(index))
        self.refresh_bibles()
        self.run_search()

    def import_bible_clicked(self):
        self.plugins['bibles'].media_item.on_import_click()
        self.refresh_bibles()
        self.run_search()

    def focus_search(self):
        self.manage.setChecked(False)
        self.refresh()
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def set_management_visible(self, visible):
        self.timer.stop()
        self.manage.setText(library_text('Back to library') if visible else library_text('Manage'))
        self.search_edit.setVisible(not visible)
        self.bible_controls.setVisible(not visible and self.category.currentData() == 'bibles')
        self.results.setVisible(not visible)
        self.status.setVisible(not visible)
        self.actions.setVisible(not visible)
        self.library_view.setVisible(visible)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred,
                           QtWidgets.QSizePolicy.Policy.Maximum if visible else QtWidgets.QSizePolicy.Policy.Expanding)
        if visible:
            self.select_management_category()
        else:
            self.refresh()

    def select_management_category(self):
        plugin = self.plugins.get(self.category.currentData())
        if plugin:
            index = self.library_view.indexOf(plugin.media_item)
            if index != -1:
                self.library_view.setCurrentIndex(index)

    def schedule_search(self):
        self.results.clear()
        self.update_selection()
        self.status.setText(library_text('Searching…') if self.search_edit.text().strip() else '')
        self.timer.start()

    def run_search(self):
        self.timer.stop()
        text = self.search_edit.text().strip()
        category = self.category.currentData()
        self.results.clear()
        self.commands = []
        self.update_selection()
        if text.startswith('>'):
            self.show_commands(text[1:].strip())
            return
        if category == 'bibles':
            self.refresh_bibles()
            if not self.version.count():
                self.status.setText(library_text('Import a Bible to search its passages.'))
                return
            if self.browse_bible(text):
                self.select_first_result()
                return
        if not category and len(text) < MIN_SEARCH_LENGTH:
            recents = load_recents() if not text else []
            for result in recents:
                if result.plugin_name in self.plugins:
                    self.add_result(result, _plugin_title(self.plugins[result.plugin_name]))
            if not text and not recents:
                for name, plugin in self.plugins.items():
                    item = QtWidgets.QListWidgetItem(_plugin_title(plugin), self.results)
                    item.setData(RESULT_ROLE, (name,))
            self.status.setText(library_text('Recent items') if recents else
                                library_text('Try a song title, a line of lyrics or a Bible reference.'))
        else:
            for plugin, results in search_all(text, max_per_plugin=RESULTS_PER_PLUGIN,
                                              category=category, library=True):
                for result in results:
                    self.add_result(result, _plugin_title(plugin) if category is None else '')
            if self.results.count():
                self.status.setText(library_text('Results shown: {count}').format(count=self.results.count()))
            elif (category == 'bibles' and self.plugins[category].media_item.bible
                  and self.plugins[category].media_item.bible.is_web_bible is True):
                self.status.setText(library_text('This online Bible can be searched by reference only.'))
            else:
                self.status.setText(library_text('No matches. Try another title, phrase or reference.'))
        self.select_first_result()

    def browse_bible(self, text):
        """Use the result list to choose a book, then a chapter, when no verse range is typed."""
        query = _normalise(text)
        books = [book for book in self.books if _normalise(book).startswith(query)]
        exact = next((book for book in books if _normalise(book) == query), None)
        if exact:
            media_item = self.plugins['bibles'].media_item
            count = media_item.library_chapter_count(exact)
            for chapter in range(1, count + 1):
                self.add_bible_location(f'{exact} {chapter}')
            self.status.setText(library_text('Choose a chapter or type chapter:verse.') if count else
                                library_text('No chapters available for this book.'))
            return True
        if books:
            for book in books:
                self.add_bible_location(book)
            self.status.setText(library_text('Choose a book or type a reference.'))
        return bool(books)

    def add_bible_location(self, reference):
        item = QtWidgets.QListWidgetItem(reference, self.results)
        item.setData(RESULT_ROLE, reference)

    def add_result(self, result, category):
        details = ' · '.join(part for part in (category, result.subtitle) if part)
        item = QtWidgets.QListWidgetItem(f'{result.title}\n{details}' if details else result.title, self.results)
        item.setData(RESULT_ROLE, result)
        item.setToolTip(item.text())

    def show_commands(self, text):
        self.commands = search_commands(text, collect_commands(self.window()))
        for index, (action, location) in enumerate(self.commands):
            title = action.text().replace('&', '')
            item = QtWidgets.QListWidgetItem(f'{title}\n{location}' if location else title, self.results)
            item.setData(RESULT_ROLE, index)
            if not action.isEnabled():
                item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEnabled)
        self.status.setText(library_text('Enter runs the selected command.') if self.commands else
                            library_text('No matches. Try another title, phrase or reference.'))
        self.select_first_result()

    def select_first_result(self):
        for index in range(self.results.count()):
            item = self.results.item(index)
            if item.flags() & QtCore.Qt.ItemFlag.ItemIsEnabled:
                self.results.setCurrentItem(item)
                return

    def update_selection(self, *_args):
        current = self.results.currentItem()
        result = current.data(RESULT_ROLE) if current is not None else None
        is_location = isinstance(result, (str, tuple))
        has_result = result is not None and not isinstance(result, (int, str, tuple))
        for button in (self.preview, self.live):
            button.setEnabled(has_result)
        self.add.setEnabled(has_result or is_location)
        self.edit.setVisible(has_result and result.plugin_name in ('songs', 'custom'))
        self.actions.setVisible(has_result and not self.manage.isChecked())

    def apply_action(self, action):
        item = self.results.currentItem()
        if item is None:
            return
        result = item.data(RESULT_ROLE)
        if isinstance(result, int):
            return
        if isinstance(result, (str, tuple)):
            if action == QuickAction.AddToService:
                self.activate_item(item)
            return
        if run_action(action, result):
            if action == QuickAction.Preview:
                window = Registry().get('main_window')
                if window and not window.preview_controller.panel.isVisible():
                    window.set_preview_panel_visibility(True)
            else:
                remember_recent(result)
                if action == QuickAction.Live and (window := Registry().get('main_window')):
                    window.show_live_workspace()
            if action == QuickAction.AddToService:
                self.status.setText(library_text('Added to service: {title}').format(title=result.title))
        else:
            self.status.setText(library_text('This item is no longer available.'))

    def preview_clicked_result(self, item):
        """Clicking content shows its preview without changing the projected screen."""
        result = item.data(RESULT_ROLE)
        if isinstance(result, (str, tuple)):
            self.activate_item(item)
        elif result is not None and not isinstance(result, int):
            self.apply_action(QuickAction.Preview)

    def open_result_menu(self, point):
        item = self.results.itemAt(point)
        if item is not None:
            self.results.setCurrentItem(item)
            if self.more.isVisible():
                self.result_menu.exec(self.results.viewport().mapToGlobal(point))

    def edit_selected_result(self):
        item = self.results.currentItem()
        if item is not None and self.edit.isVisible():
            result = item.data(RESULT_ROLE)
            self.plugins[result.plugin_name].media_item.on_remote_edit(result.item_id)
            self.run_search()

    def activate_item(self, item):
        result = item.data(RESULT_ROLE)
        if isinstance(result, int):
            self.commands[result][0].trigger()
        elif isinstance(result, str):
            self.choose_bible_location(result)
        elif isinstance(result, tuple):
            self.category.setCurrentIndex(self.category.findData(result[0]))
            self.search_edit.setFocus()
        else:
            self.apply_action(QuickAction.Preview)

    def choose_bible_location(self, reference):
        self.search_edit.setText(reference)
        self.search_edit.setFocus()
        self.run_search()

    def enter_search(self):
        if self.timer.isActive():
            self.run_search()
        if item := self.results.currentItem():
            self.activate_item(item)

    def eventFilter(self, obj, event):
        if obj is self.search_edit and event.type() in (QtCore.QEvent.Type.ShortcutOverride,
                                                        QtCore.QEvent.Type.KeyPress):
            key = event.key()
            if event.type() == QtCore.QEvent.Type.ShortcutOverride and key == QtCore.Qt.Key.Key_Escape:
                event.accept()
                return True
            if event.type() == QtCore.QEvent.Type.KeyPress:
                if key == QtCore.Qt.Key.Key_Escape:
                    self.search_edit.clear()
                    self.run_search()
                    return True
                if key in (QtCore.Qt.Key.Key_Enter, QtCore.Qt.Key.Key_Return):
                    modifiers = event.modifiers()
                    if modifiers in (QtCore.Qt.KeyboardModifier.ControlModifier,
                                     QtCore.Qt.KeyboardModifier.ShiftModifier):
                        if self.timer.isActive():
                            self.run_search()
                        self.apply_action(QuickAction.Live if modifiers == QtCore.Qt.KeyboardModifier.ControlModifier
                                          else QuickAction.AddToService)
                        return True
                if key in (QtCore.Qt.Key.Key_Down, QtCore.Qt.Key.Key_Up):
                    if self.timer.isActive():
                        self.run_search()
                    step = 1 if key == QtCore.Qt.Key.Key_Down else -1
                    row = self.results.currentRow() + step
                    while 0 <= row < self.results.count():
                        if self.results.item(row).flags() & QtCore.Qt.ItemFlag.ItemIsEnabled:
                            self.results.setCurrentRow(row)
                            break
                        row += step
                    return True
        return super().eventFilter(obj, event)
