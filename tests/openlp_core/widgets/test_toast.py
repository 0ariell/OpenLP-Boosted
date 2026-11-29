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
Package to test the :mod:`~openlp.core.widgets.toast` and :mod:`~openlp.core.widgets.emptystate` modules.
"""
from unittest.mock import MagicMock

from PySide6 import QtWidgets

from openlp.core.widgets.toast import Toast


def test_toast_shows_message_and_action(qapp):
    parent = QtWidgets.QWidget()
    parent.resize(800, 600)
    toast = Toast(parent)
    callback = MagicMock()

    toast.show_message('Item deleted', 'Undo', callback)

    assert toast.label.text() == 'Item deleted'
    assert not toast.action_button.isHidden()
    toast.action_button.click()
    callback.assert_called_once()
    assert toast.isHidden()


def test_toast_without_action_hides_button(qapp):
    parent = QtWidgets.QWidget()
    toast = Toast(parent)
    toast.show_message('Saved')
    assert toast.action_button.isHidden()
    toast.dismiss()
    assert toast.isHidden()


def test_empty_state_views(settings):
    from openlp.core.widgets.views import ListPreviewWidget
    parent = QtWidgets.QWidget()
    parent.resize(300, 200)
    view = ListPreviewWidget(parent, 1.5)
    assert view.is_empty()
    view.empty_text = 'Nothing here'
    view.resize(300, 200)
    view.show()
    view.repaint()  # must not raise while painting the hint
