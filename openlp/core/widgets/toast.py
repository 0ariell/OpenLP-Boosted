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
The :mod:`~openlp.core.widgets.toast` module provides short, non blocking notifications ("toasts").

A toast floats over the bottom of the main window for a few seconds and can carry one action, such as "Undo". It
replaces message boxes for anything that does not need an answer, so the operator is never stopped in the middle of a
service.
"""
from PySide6 import QtCore, QtWidgets

TOAST_DURATION_MS = 5000
TOAST_MARGIN = 24


class Toast(QtWidgets.QFrame):
    """
    A single notification with an optional action button.
    """
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName('toast')
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 8, 8)
        layout.setSpacing(12)
        self.label = QtWidgets.QLabel(self)
        self.label.setObjectName('toast_label')
        self.label.setWordWrap(True)
        layout.addWidget(self.label, stretch=1)
        self.action_button = QtWidgets.QPushButton(self)
        self.action_button.setObjectName('toast_action')
        self.action_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.action_button.clicked.connect(self._on_action)
        layout.addWidget(self.action_button)
        self.close_button = QtWidgets.QToolButton(self)
        self.close_button.setObjectName('toast_close')
        self.close_button.setText('✕')
        self.close_button.setAutoRaise(True)
        self.close_button.clicked.connect(self.dismiss)
        layout.addWidget(self.close_button)
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.dismiss)
        self._callback = None
        self.hide()
        if parent is not None:
            parent.installEventFilter(self)

    def show_message(self, text, action_text=None, callback=None, duration=TOAST_DURATION_MS):
        """
        Show a message, replacing the one that is showing, if any.

        :param str text: The message
        :param str | None action_text: The text of the action button, e.g. "Undo"
        :param callable | None callback: Called when the action button is clicked
        :param int duration: How long the message stays (ms)
        """
        self.label.setText(text)
        self._callback = callback
        self.action_button.setText(action_text or '')
        self.action_button.setVisible(bool(action_text and callback))
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()
        self.timer.start(duration)

    def dismiss(self):
        self.timer.stop()
        self._callback = None
        self.hide()

    def _on_action(self):
        callback = self._callback
        self.dismiss()
        if callback:
            callback()

    def _reposition(self):
        parent = self.parentWidget()
        if parent is None:
            return
        width = min(max(self.sizeHint().width(), 440), max(parent.width() - 2 * TOAST_MARGIN, 200))
        self.resize(width, self.sizeHint().height())
        self.move((parent.width() - width) // 2, parent.height() - self.height() - TOAST_MARGIN * 2)

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == QtCore.QEvent.Type.Resize and self.isVisible():
            self._reposition()
        return False
