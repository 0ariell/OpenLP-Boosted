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
Package to test the :mod:`~openlp.plugins.songs.lib.verseorderchips` module.
"""
from unittest.mock import MagicMock

from PySide6 import QtCore
from PySide6.QtTest import QTest

from openlp.plugins.songs.lib.verseorderchips import VerseOrderChips


def _flush():
    QTest.qWait(20)


def test_set_order_and_available(qapp):
    chips = VerseOrderChips()
    chips.set_order('V1 C1 V2')
    assert chips.order() == 'V1 C1 V2'
    chips.set_available(['V1', 'C1'])
    assert [action.text() for action in chips.add_menu.actions()] == ['V1', 'C1']
    assert chips.add_button.isEnabled()


def test_add_remove_and_all_emit_the_order(qapp):
    chips = VerseOrderChips()
    received = MagicMock()
    chips.order_changed.connect(received)
    chips.set_available(['V1', 'C1', 'V2'])

    chips.add_tag('C1')
    _flush()
    received.assert_called_with('C1')

    chips.use_all_verses()
    _flush()
    received.assert_called_with('V1 C1 V2')

    chips.remove_item(chips.list.item(1))
    _flush()
    received.assert_called_with('V1 V2')


def test_delete_key_removes_chip(qapp):
    chips = VerseOrderChips()
    chips.set_order('V1 C1')
    chips.list.setCurrentRow(0)
    QTest.keyClick(chips.list, QtCore.Qt.Key.Key_Delete)
    assert chips.order() == 'C1'


def test_set_order_does_not_rebuild_when_unchanged(qapp):
    chips = VerseOrderChips()
    chips.set_order('V1 C1')
    first = chips.list.item(0)
    chips.set_order('V1  C1')
    assert chips.list.item(0) is first
