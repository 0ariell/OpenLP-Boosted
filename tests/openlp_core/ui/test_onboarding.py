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
Package to test the :mod:`~openlp.core.ui.onboarding` module.
"""
from unittest.mock import MagicMock

from PySide6 import QtWidgets

from openlp.core.ui.onboarding import OnboardingCard, SETTING, check_steps, start_onboarding_if_needed


def _service_manager(items=0, file_name=None, modified=True):
    manager = MagicMock()
    manager.service_items = [object()] * items
    manager.file_name.return_value = file_name
    manager.is_modified.return_value = modified
    return manager


def test_check_steps_remembers_progress():
    state = {}
    live = MagicMock(service_item=None, _current_hide_mode=None)
    assert check_steps(_service_manager(), live, state) == {'add': False, 'live': False, 'hide': False,
                                                            'save': False}
    live.service_item = object()
    live._current_hide_mode = 1
    check_steps(_service_manager(items=1), live, state)
    # The screen is shown again: hiding it once is enough
    live._current_hide_mode = None
    done = check_steps(_service_manager(items=1, file_name='a.osz', modified=False), live, state)
    assert done == {'add': True, 'live': True, 'hide': True, 'save': True}


def test_onboarding_not_shown_when_done(settings, registry):
    settings.setValue(SETTING, True)
    assert start_onboarding_if_needed(QtWidgets.QMainWindow()) is None


def test_onboarding_card_finishes_when_all_done(settings, registry):
    window = QtWidgets.QMainWindow()
    main_window = MagicMock()
    registry.register('main_window', main_window)
    registry.register('service_manager', _service_manager(items=1, file_name='a.osz', modified=False))
    registry.register('live_controller', MagicMock(service_item=object(), _current_hide_mode=1))
    card = OnboardingCard(window)

    card.refresh()

    assert settings.value(SETTING) is True
    main_window.notify.assert_called_once()
    assert card.isHidden()


def test_onboarding_card_close_button(settings, registry):
    window = QtWidgets.QMainWindow()
    registry.register('service_manager', _service_manager())
    registry.register('live_controller', MagicMock(service_item=None, _current_hide_mode=None))
    card = start_onboarding_if_needed(window)
    assert card is not None and not card.isHidden()
    card.findChild(QtWidgets.QToolButton).click()
    assert card.isHidden()
    assert settings.value(SETTING) is True
