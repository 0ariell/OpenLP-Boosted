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
Package to test the :mod:`~openlp.core.widgets.escapeguard` module.
"""
from unittest.mock import MagicMock

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

from openlp.core.widgets.escapeguard import install_escape_guard


def _window_with_escape_shortcut():
    window = QtWidgets.QMainWindow()
    edit = QtWidgets.QLineEdit(window)
    button = QtWidgets.QPushButton(window)
    window.setCentralWidget(QtWidgets.QWidget())
    layout = QtWidgets.QVBoxLayout(window.centralWidget())
    layout.addWidget(edit)
    layout.addWidget(button)
    action = QtGui.QAction(window)
    action.setShortcut(QtGui.QKeySequence(QtCore.Qt.Key.Key_Escape))
    triggered = MagicMock()
    action.triggered.connect(triggered)
    window.addAction(action)
    window.show()
    window.activateWindow()
    return window, edit, button, triggered


def test_escape_in_text_field_does_not_fire_shortcut(qapp):
    window, edit, button, triggered = _window_with_escape_shortcut()
    assert install_escape_guard(window) == 1
    edit.setFocus()
    QtWidgets.QApplication.processEvents()
    QTest.keyClick(edit, QtCore.Qt.Key.Key_Escape)
    triggered.assert_not_called()


def test_escape_elsewhere_still_fires_shortcut(qapp):
    window, edit, button, triggered = _window_with_escape_shortcut()
    install_escape_guard(window)
    button.setFocus()
    QtWidgets.QApplication.processEvents()
    QTest.keyClick(button, QtCore.Qt.Key.Key_Escape)
    triggered.assert_called_once()


def test_install_only_once_per_field(qapp):
    window, edit, button, triggered = _window_with_escape_shortcut()
    assert install_escape_guard(window) == 1
    assert install_escape_guard(window) == 0
    QtWidgets.QLineEdit(window.centralWidget())
    assert install_escape_guard(window) == 1
