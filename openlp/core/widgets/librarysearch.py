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
The :mod:`~openlp.core.widgets.librarysearch` module provides one search box for the whole library.

Above the per plugin views, the operator types once and gets results from songs, Bibles, custom slides, images, media
and presentations, filtered with chips and shown as cards with direct actions (preview, go live, add to service).
"""
from PySide6 import QtCore, QtGui, QtWidgets

from openlp.core.common.i18n import translate
from openlp.core.common.registry import Registry
from openlp.core.ui.icons import UiIcons
from openlp.core.ui.quicksearch import MIN_SEARCH_LENGTH, SEARCH_DELAY_MS, QuickAction, _plugin_title, \
    remember_recent, run_action, search_all

ALL_FILTER = '*'
RESULTS_PER_PLUGIN = 25


class ResultCard(QtWidgets.QFrame):
    """
    One search result: title, subtitle and the three actions.
    """
    def __init__(self, result, icon, on_action, parent=None):
        super().__init__(parent)
        self.setObjectName('library_card')
        self.result = result
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 6, 6)
        layout.setSpacing(6)
        if isinstance(icon, QtGui.QIcon):
            icon_label = QtWidgets.QLabel(self)
            icon_label.setPixmap(icon.pixmap(18, 18))
            layout.addWidget(icon_label)
        texts = QtWidgets.QVBoxLayout()
        texts.setSpacing(0)
        title = QtWidgets.QLabel(result.title, self)
        title.setObjectName('library_card_title')
        texts.addWidget(title)
        if result.subtitle:
            subtitle = QtWidgets.QLabel(result.subtitle, self)
            subtitle.setObjectName('library_card_subtitle')
            texts.addWidget(subtitle)
        for label in (title,) + ((subtitle,) if result.subtitle else ()):
            label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
            label.setToolTip(label.text())
        layout.addLayout(texts, stretch=1)
        self.action_buttons = []
        for action, icon_name, tip in (
                (QuickAction.Preview, 'preview', translate('OpenLP.LibrarySearch', 'Preview')),
                (QuickAction.Live, 'live', translate('OpenLP.LibrarySearch', 'Go live')),
                (QuickAction.AddToService, 'add', translate('OpenLP.LibrarySearch', 'Add to service'))):
            button = QtWidgets.QToolButton(self)
            button.setObjectName('library_card_' + action)
            button.setIcon(getattr(UiIcons(), icon_name))
            button.setToolTip(tip)
            button.setAutoRaise(True)
            button.clicked.connect(lambda checked=False, act=action: on_action(act, self.result))
            layout.addWidget(button)
            self.action_buttons.append(button)
        # The actions appear when the pointer is over the card, so that the title has room in a narrow library
        self._show_actions(False)

    def _show_actions(self, visible):
        for button in self.action_buttons:
            button.setVisible(visible)

    def enterEvent(self, event):
        self._show_actions(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._show_actions(False)
        super().leaveEvent(event)

    def mouseDoubleClickEvent(self, event):
        # Double click previews, like everywhere else in the library
        self.findChild(QtWidgets.QToolButton, 'library_card_' + QuickAction.Preview).click()


class LibrarySearchPanel(QtWidgets.QWidget):
    """
    A search box and filter chips for the whole library, with the results as cards.

    :param QtWidgets.QWidget library_view: The per plugin library view, hidden while results are shown
    """
    def __init__(self, library_view, parent=None):
        super().__init__(parent)
        self.setObjectName('library_search')
        self.library_view = library_view
        self.current_filter = ALL_FILTER
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)
        self.search_edit = QtWidgets.QLineEdit(self)
        self.search_edit.setObjectName('library_search_edit')
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(UiIcons().search, QtWidgets.QLineEdit.ActionPosition.LeadingPosition)
        self.search_edit.setPlaceholderText(translate('OpenLP.LibrarySearch', 'Search the whole library'))
        layout.addWidget(self.search_edit)
        self.chips = QtWidgets.QWidget(self)
        self.chips_layout = FlowLayout(self.chips)
        layout.addWidget(self.chips)
        self.chip_group = QtWidgets.QButtonGroup(self)
        self.chip_group.setExclusive(True)
        self.results = QtWidgets.QListWidget(self)
        self.results.setObjectName('library_results')
        self.results.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.results.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.results.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.results, stretch=1)
        self.status = QtWidgets.QLabel(self)
        self.status.setObjectName('library_results_status')
        layout.addWidget(self.status)
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(SEARCH_DELAY_MS)
        self.timer.timeout.connect(self.run_search)
        self.search_edit.textChanged.connect(self.timer.start)
        self.search_edit.returnPressed.connect(self.run_search)
        self.search_edit.installEventFilter(self)
        self._set_results_visible(False)

    def build_chips(self):
        """
        Create the filter chips for the active, searchable plugins.
        """
        for button in self.chip_group.buttons():
            self.chip_group.removeButton(button)
            button.deleteLater()
        self._add_chip(ALL_FILTER, translate('OpenLP.LibrarySearch', 'All'))
        for plugin in self._searchable_plugins():
            self._add_chip(plugin.name, _plugin_title(plugin))
        first = self.chip_group.buttons()[0]
        first.blockSignals(True)
        first.setChecked(True)
        first.blockSignals(False)
        self.current_filter = ALL_FILTER

    def _add_chip(self, name, text):
        chip = QtWidgets.QToolButton(self.chips)
        chip.setObjectName('library_chip')
        chip.setText(text)
        chip.setCheckable(True)
        chip.setProperty('filter', name)
        chip.toggled.connect(lambda checked, key=name: checked and self.set_filter(key))
        self.chip_group.addButton(chip)
        self.chips_layout.addWidget(chip)

    def _searchable_plugins(self):
        from openlp.core.lib.plugin import PluginStatus
        from openlp.core.ui.quicksearch import SEARCH_PLUGINS
        try:
            manager = Registry().get('plugin_manager')
        except KeyError:
            return []
        plugins = []
        for name in SEARCH_PLUGINS:
            plugin = manager.get_plugin_by_name(name)
            if plugin and plugin.status == PluginStatus.Active and getattr(plugin.media_item, 'has_search', False):
                plugins.append(plugin)
        return plugins

    def set_filter(self, name):
        self.current_filter = name
        self.run_search()

    def _set_results_visible(self, visible):
        self.results.setVisible(visible)
        self.status.setVisible(visible)
        self.chips.setVisible(visible)
        if self.library_view is not None:
            self.library_view.setVisible(not visible)

    def run_search(self):
        """
        Search the library and show the results as cards.
        """
        self.timer.stop()
        text = self.search_edit.text().strip()
        self.results.clear()
        if len(text) < MIN_SEARCH_LENGTH:
            self._set_results_visible(False)
            return
        if not self.chip_group.buttons():
            self.build_chips()
        self._set_results_visible(True)
        grouped = search_all(text, max_per_plugin=RESULTS_PER_PLUGIN)
        count = 0
        for plugin, results in grouped:
            if self.current_filter not in (ALL_FILTER, plugin.name):
                continue
            if self.current_filter == ALL_FILTER:
                header = QtWidgets.QListWidgetItem(_plugin_title(plugin))
                header.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
                font = header.font()
                font.setBold(True)
                header.setFont(font)
                self.results.addItem(header)
            for result in results:
                item = QtWidgets.QListWidgetItem(self.results)
                card = ResultCard(result, getattr(plugin, 'icon', None), self.on_card_action, self.results)
                item.setSizeHint(card.sizeHint())
                self.results.setItemWidget(item, card)
                count += 1
        if count:
            self.status.setText(translate('OpenLP.LibrarySearch', '{count} results · Esc to go back').format(
                count=count))
        else:
            self.status.setText(translate('OpenLP.LibrarySearch', 'Nothing found. Bible passages are found by '
                                                                  'reference, e.g. "John 3:16".'))

    def on_card_action(self, action, result):
        if run_action(action, result):
            remember_recent(result)

    def eventFilter(self, obj, event):
        """
        Escape in the search box clears the search. It must not reach the "blank screen" shortcut while there is
        something to clear.
        """
        if obj is self.search_edit and self.search_edit.text():
            if event.type() == QtCore.QEvent.Type.ShortcutOverride and event.key() == QtCore.Qt.Key.Key_Escape:
                event.accept()
                return True
            if event.type() == QtCore.QEvent.Type.KeyPress and event.key() == QtCore.Qt.Key.Key_Escape:
                self.search_edit.clear()
                self.run_search()
                return True
        return super().eventFilter(obj, event)


class FlowLayout(QtWidgets.QLayout):
    """
    A layout that places widgets in rows, wrapping to the next row when there is no more room (for the chips).
    """
    def __init__(self, parent=None, spacing=4):
        super().__init__(parent)
        self._items = []
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return QtCore.Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QtCore.QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _do_layout(self, rect, test_only):
        x, y, line_height = rect.x(), rect.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self.spacing()
            if next_x - self.spacing() > rect.right() and line_height > 0:
                x = rect.x()
                y += line_height + self.spacing()
                next_x = x + hint.width() + self.spacing()
                line_height = 0
            if not test_only:
                item.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y()
