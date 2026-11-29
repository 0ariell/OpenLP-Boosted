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
The :mod:`~openlp.core.ui.shortcutsoverlay` module shows every keyboard shortcut at a glance (Ctrl+/).
"""
from PySide6 import QtCore, QtGui, QtWidgets

from openlp.core.common.actions import ActionList
from openlp.core.common.i18n import translate

COLUMNS = 3


def collect_shortcuts(action_list=None):
    """
    The actions that have a shortcut, grouped by category.

    :return list[tuple[str, list[tuple[str, str]]]]: (category, [(shortcut text, action text), ...])
    """
    action_list = action_list or ActionList.get_instance()
    groups = []
    for category in action_list.categories:
        entries = []
        seen = set()
        for action in category.actions:
            shortcuts = [sequence.toString(QtGui.QKeySequence.SequenceFormat.NativeText)
                         for sequence in action.shortcuts() if not sequence.isEmpty()]
            text = action.text().replace('&', '').strip()
            if not shortcuts or not text or (text, tuple(shortcuts)) in seen:
                continue
            seen.add((text, tuple(shortcuts)))
            entries.append((' / '.join(shortcuts), text))
        if entries:
            groups.append((str(category.name or translate('OpenLP.ShortcutsOverlay', 'General')), entries))
    return groups


class ShortcutsOverlay(QtWidgets.QDialog):
    """
    A window listing the keyboard shortcuts, grouped by category.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('shortcuts_overlay')
        self.setWindowTitle(translate('OpenLP.ShortcutsOverlay', 'Keyboard shortcuts'))
        self.resize(1080, 680)
        layout = QtWidgets.QVBoxLayout(self)
        hint = QtWidgets.QLabel(translate('OpenLP.ShortcutsOverlay',
                                          'Change them in Settings > Configure Shortcuts. Ctrl+K searches '
                                          'everything; type > there to run any command.'), self)
        hint.setObjectName('shortcuts_hint')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        scroll = QtWidgets.QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        layout.addWidget(scroll, stretch=1)
        self.content = QtWidgets.QWidget()
        self.grid = QtWidgets.QGridLayout(self.content)
        self.grid.setHorizontalSpacing(24)
        self.grid.setVerticalSpacing(16)
        scroll.setWidget(self.content)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close, self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def populate(self, groups=None):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        groups = groups if groups is not None else collect_shortcuts()
        for index, (category, entries) in enumerate(groups):
            box = QtWidgets.QGroupBox(category, self.content)
            form = QtWidgets.QFormLayout(box)
            form.setLabelAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
            for shortcut, text in entries:
                key = QtWidgets.QLabel(shortcut, box)
                key.setObjectName('shortcut_key')
                form.addRow(key, QtWidgets.QLabel(text, box))
            self.grid.addWidget(box, index // COLUMNS, index % COLUMNS, QtCore.Qt.AlignmentFlag.AlignTop)
        return len(groups)

    def show_shortcuts(self):
        self.populate()
        self.show()
        self.raise_()
        self.activateWindow()
