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
The :mod:`~openlp.core.widgets.emptystate` module draws a short, helpful message in empty lists, so that an empty panel
tells the user what to do next instead of just being blank.
"""
from PySide6 import QtCore, QtGui, QtWidgets

EMPTY_STATE_MARGIN = 24


def paint_empty_state(view, text):
    """
    Paint ``text`` centred in the viewport of an empty item view. Call it from the view's ``paintEvent``.

    :param QtWidgets.QAbstractScrollArea view: The view
    :param str text: What to say; can contain line breaks
    """
    if not text:
        return
    viewport = view.viewport()
    painter = QtGui.QPainter(viewport)
    try:
        colour = view.palette().color(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.Text)
        painter.setPen(colour)
        rect = viewport.rect().adjusted(EMPTY_STATE_MARGIN, EMPTY_STATE_MARGIN, -EMPTY_STATE_MARGIN,
                                        -EMPTY_STATE_MARGIN)
        painter.drawText(rect, QtCore.Qt.AlignmentFlag.AlignCenter | QtCore.Qt.TextFlag.TextWordWrap, text)
    finally:
        painter.end()


class EmptyStateMixin:
    """
    Mix into a :class:`QtWidgets.QAbstractItemView` subclass to show ``empty_text`` when it has no items.
    Subclasses implement :meth:`is_empty`.
    """
    empty_text = ''

    def is_empty(self):
        raise NotImplementedError()

    def paint_empty_state_if_needed(self):
        if self.is_empty():
            paint_empty_state(self, self.empty_text)


def set_empty_text(view: QtWidgets.QAbstractItemView, text: str):
    """
    Set the empty state text of a view that uses :class:`EmptyStateMixin` and repaint it.
    """
    view.empty_text = text
    view.viewport().update()
