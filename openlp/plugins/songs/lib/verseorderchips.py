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
The :mod:`~openlp.plugins.songs.lib.verseorderchips` module shows the verse order of a song as chips.

Typing "V1 C1 V2 C1 B1 C1" by hand is error prone. The chips show the same order: they can be dragged to reorder,
double clicked (or Delete) to remove, and verses are added from a menu that lists the song's verses. The text field
stays, and both are kept in sync.
"""
from PySide6 import QtCore, QtGui, QtWidgets

from openlp.core.common.i18n import translate
from openlp.core.ui.boosted import section_colour


class VerseOrderChips(QtWidgets.QWidget):
    """
    The verse order as a row of chips.
    """
    order_changed = QtCore.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('verse_order_chips')
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Fixed)
        self.list = QtWidgets.QListWidget(self)
        self.list.setObjectName('verse_order_chip_list')
        self.list.setFlow(QtWidgets.QListView.Flow.LeftToRight)
        self.list.setWrapping(True)
        self.list.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        self.list.setSpacing(3)
        self.list.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.InternalMove)
        self.list.setDefaultDropAction(QtCore.Qt.DropAction.MoveAction)
        self.list.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setFixedHeight(40)
        self.list.setToolTip(translate('SongsPlugin.VerseOrderChips',
                                       'Drag to reorder. Double click or press Delete to remove.'))
        self.list.model().rowsMoved.connect(self._emit_order)
        self.list.itemDoubleClicked.connect(self.remove_item)
        self.list.installEventFilter(self)
        layout.addWidget(self.list, stretch=1)
        self.add_button = QtWidgets.QToolButton(self)
        self.add_button.setObjectName('verse_order_add_button')
        self.add_button.setText(translate('SongsPlugin.VerseOrderChips', 'Add'))
        self.add_button.setToolTip(translate('SongsPlugin.VerseOrderChips', 'Add a verse to the order'))
        self.add_button.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.add_menu = QtWidgets.QMenu(self.add_button)
        self.add_button.setMenu(self.add_menu)
        layout.addWidget(self.add_button, alignment=QtCore.Qt.AlignmentFlag.AlignTop)
        self.all_button = QtWidgets.QToolButton(self)
        self.all_button.setObjectName('verse_order_all_button')
        self.all_button.setText(translate('SongsPlugin.VerseOrderChips', 'All in order'))
        self.all_button.setToolTip(translate('SongsPlugin.VerseOrderChips',
                                             'Use every verse once, in the order of the list'))
        self.all_button.clicked.connect(self.use_all_verses)
        layout.addWidget(self.all_button, alignment=QtCore.Qt.AlignmentFlag.AlignTop)
        self.available = []

    def order(self):
        """
        The order shown by the chips, as text (e.g. "V1 C1 V2").
        """
        return ' '.join(self.list.item(row).text() for row in range(self.list.count()))

    def set_order(self, text):
        """
        Show the given order (as typed in the verse order field) without emitting :attr:`order_changed`.
        """
        if text.split() == self.order().split():
            return
        self.list.clear()
        for tag in text.split():
            self._add_chip(tag)

    def set_available(self, tags):
        """
        Set the verses that can be added (e.g. ["V1", "C1", "V2"]).
        """
        self.available = list(tags)
        self.add_menu.clear()
        for tag in self.available:
            self.add_menu.addAction(tag, lambda checked=False, value=tag: self.add_tag(value))
        self.add_button.setEnabled(bool(self.available))
        self.all_button.setEnabled(bool(self.available))

    def add_tag(self, tag):
        self._add_chip(tag)
        self._emit_order()

    def use_all_verses(self):
        self.list.clear()
        for tag in self.available:
            self._add_chip(tag)
        self._emit_order()

    def remove_item(self, item):
        self.list.takeItem(self.list.row(item))
        self._emit_order()

    def _add_chip(self, tag):
        item = QtWidgets.QListWidgetItem(tag)
        item.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled | QtCore.Qt.ItemFlag.ItemIsSelectable |
                      QtCore.Qt.ItemFlag.ItemIsDragEnabled)
        colour = section_colour(tag[:1])
        if colour:
            item.setForeground(QtGui.QColor(colour))
        font = item.font()
        font.setBold(True)
        item.setFont(font)
        item.setSizeHint(QtCore.QSize(max(36, 14 + 9 * len(tag)), 24))
        self.list.addItem(item)

    def _emit_order(self, *args):
        # rowsMoved is emitted once the model has been changed, so the order can be read straight away
        self.order_changed.emit(self.order())

    def eventFilter(self, obj, event):
        if obj is self.list and event.type() == QtCore.QEvent.Type.KeyPress and \
                event.key() in (QtCore.Qt.Key.Key_Delete, QtCore.Qt.Key.Key_Backspace):
            item = self.list.currentItem()
            if item is not None:
                self.remove_item(item)
                return True
        return super().eventFilter(obj, event)
