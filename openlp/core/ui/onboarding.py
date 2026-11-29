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
The :mod:`~openlp.core.ui.onboarding` module shows a short "first service" checklist to new users.

The four steps tick themselves as the user does them (add an item, go live, hide the screen, save), so the essentials
are learnt by doing, without a manual. The card can be closed at any time and does not come back once done or closed.
"""
from PySide6 import QtCore, QtWidgets

from openlp.core.common.i18n import translate
from openlp.core.common.registry import Registry

SETTING = 'advanced/onboarding done'
CHECK_INTERVAL_MS = 1000
CARD_MARGIN = 16


def get_steps():
    """
    The steps of the checklist: (key, text).
    """
    return [
        ('add', translate('OpenLP.Onboarding', 'Add a song to the service: Ctrl+K, type a title, Shift+Enter')),
        ('live', translate('OpenLP.Onboarding', 'Open Live, select an item in the service and choose Project')),
        ('hide', translate('OpenLP.Onboarding', 'Hide the screen with "Black" (or Esc), then show it again')),
        ('save', translate('OpenLP.Onboarding', 'Save the service: Ctrl+S')),
    ]


def check_steps(service_manager, live_controller, state):
    """
    Work out which steps are done. ``state`` keeps what was seen before (e.g. that the screen was hidden once).

    :return dict[str, bool]:
    """
    if service_manager is not None and service_manager.service_items:
        state['add'] = True
    if live_controller is not None and getattr(live_controller, 'service_item', None) is not None:
        state['live'] = True
    if live_controller is not None and getattr(live_controller, '_current_hide_mode', None) is not None:
        state['hide'] = True
    if service_manager is not None and service_manager.file_name() and not service_manager.is_modified():
        state['save'] = True
    return {key: bool(state.get(key)) for key, _ in get_steps()}


class OnboardingCard(QtWidgets.QFrame):
    """
    A small floating card with the checklist, in the bottom right corner of the main window.
    """
    def __init__(self, main_window):
        super().__init__(main_window)
        self.setObjectName('onboarding_card')
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)
        self.state = {}
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 10, 12)
        header = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel(translate('OpenLP.Onboarding', 'Your first service'), self)
        title.setObjectName('onboarding_title')
        header.addWidget(title, stretch=1)
        close = QtWidgets.QToolButton(self)
        close.setObjectName('toast_close')
        close.setText('✕')
        close.setAutoRaise(True)
        close.setToolTip(translate('OpenLP.Onboarding', 'Close checklist'))
        close.clicked.connect(self.finish)
        header.addWidget(close)
        layout.addLayout(header)
        self.step_labels = {}
        for key, text in get_steps():
            label = QtWidgets.QLabel(self)
            label.setObjectName('onboarding_step')
            label.setWordWrap(True)
            label.setProperty('step_text', text)
            layout.addWidget(label)
            self.step_labels[key] = label
        self.setFixedWidth(330)
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(CHECK_INTERVAL_MS)
        self.timer.timeout.connect(self.refresh)
        main_window.installEventFilter(self)

    def start(self):
        if all(self.refresh().values()):
            return
        self._reposition()
        self.show()
        self.raise_()
        self.timer.start()

    def refresh(self):
        try:
            service_manager = Registry().get('service_manager')
            live_controller = Registry().get('live_controller')
        except KeyError:
            service_manager = live_controller = None
        done = check_steps(service_manager, live_controller, self.state)
        for key, label in self.step_labels.items():
            mark = '✓' if done[key] else '○'
            label.setText('{mark}  {text}'.format(mark=mark, text=label.property('step_text')))
            label.setProperty('done', done[key])
            label.style().unpolish(label)
            label.style().polish(label)
        self.adjustSize()
        self._reposition()
        if all(done.values()):
            self.timer.stop()
            Registry().get('main_window').notify(
                translate('OpenLP.Onboarding', 'Well done! You know the essentials. Ctrl+/ lists every shortcut.'))
            self.finish()
        return done

    def finish(self):
        self.timer.stop()
        Registry().get('settings').setValue(SETTING, True)
        self.hide()

    def _reposition(self):
        parent = self.parentWidget()
        if parent is not None:
            status = parent.statusBar().height() if parent.statusBar() else 0
            self.move(parent.width() - self.width() - CARD_MARGIN,
                      parent.height() - self.height() - status - CARD_MARGIN)

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == QtCore.QEvent.Type.Resize:
            self._reposition()
        return False


def start_onboarding_if_needed(main_window, requested=False):
    """
    Show the checklist to users who have not done or closed it yet.

    :return OnboardingCard | None:
    """
    if not requested and Registry().get('settings').value(SETTING):
        return None
    card = OnboardingCard(main_window)
    card.start()
    return card
