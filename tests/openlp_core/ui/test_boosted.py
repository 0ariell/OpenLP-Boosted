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
Package to test the :mod:`~openlp.core.ui.boosted` module and its integration in :mod:`~openlp.core.ui.style`.
"""
from unittest.mock import MagicMock, patch

import pytest
from PySide6 import QtGui

from openlp.core.ui.boosted import DARK, LIGHT, build_palette, build_stylesheet, get_tokens
from openlp.core.ui.style import UiThemes, get_application_stylesheet, get_icon_color, get_library_stylesheet, \
    is_boosted_theme, is_ui_theme_dark, set_default_theme


def test_get_tokens():
    """The dark and light token sets are returned for the matching flag"""
    assert get_tokens(True) is DARK
    assert get_tokens(False) is LIGHT
    assert DARK.is_dark is True
    assert LIGHT.is_dark is False


@pytest.mark.parametrize('tokens', [DARK, LIGHT])
def test_build_stylesheet_contains_tokens(tokens):
    """The generated stylesheet uses the token colours and styles the live controller"""
    stylesheet = build_stylesheet(tokens)
    assert tokens.window in stylesheet
    assert tokens.live in stylesheet
    assert tokens.warning in stylesheet
    assert 'QLabel#controller_badge[mode="live"]' in stylesheet
    assert 'QFrame#quick_search_panel' in stylesheet
    # No unformatted placeholders must leak into the stylesheet
    assert '{t.' not in stylesheet


def test_build_palette(qapp):
    """The palette matches the tokens"""
    palette = build_palette(DARK)
    assert palette.color(QtGui.QPalette.ColorRole.Window).name() == DARK.window
    assert palette.color(QtGui.QPalette.ColorRole.Highlight).name() == DARK.accent
    assert palette.color(QtGui.QPalette.ColorRole.Text).name() == DARK.text


@pytest.mark.parametrize('theme,expected', [(UiThemes.BoostedDark, True), (UiThemes.BoostedLight, True),
                                            (UiThemes.BoostedAutomatic, True), (UiThemes.DefaultDark, False),
                                            (UiThemes.Automatic, False)])
def test_is_boosted_theme(theme, expected, mock_settings):
    """is_boosted_theme() is only true for the Boosted themes"""
    mock_settings.value.return_value = theme
    assert is_boosted_theme() is expected


@patch('openlp.core.ui.style.is_win', return_value=False)
@patch('openlp.core.ui.style.is_macosx', return_value=False)
def test_boosted_automatic_defaults_to_dark_on_linux(mocked_is_macosx, mocked_is_win, mock_settings):
    """Boosted automatic uses the dark variant when the system theme cannot be detected"""
    mock_settings.value.return_value = UiThemes.BoostedAutomatic
    assert is_ui_theme_dark() is True


def test_boosted_light_is_not_dark(mock_settings):
    """Boosted light is a light theme"""
    mock_settings.value.return_value = UiThemes.BoostedLight
    assert is_ui_theme_dark() is False


def test_get_application_stylesheet_boosted(mock_settings):
    """The Boosted stylesheet is returned for the Boosted theme"""
    mock_settings.value.return_value = UiThemes.BoostedDark
    assert get_application_stylesheet() == build_stylesheet(DARK)
    assert get_library_stylesheet() == ''


def test_get_icon_color(mock_settings):
    """Icons follow the theme's icon colour"""
    mock_settings.value.return_value = UiThemes.BoostedLight
    assert get_icon_color() == LIGHT.icon
    mock_settings.value.return_value = UiThemes.BoostedDark
    assert get_icon_color() == DARK.icon
    mock_settings.value.return_value = UiThemes.DefaultLight
    assert get_icon_color() is None


@patch('openlp.core.ui.style.apply_boosted_theme')
def test_set_default_theme_boosted(mocked_apply, mock_settings):
    """set_default_theme() applies the Boosted theme"""
    mock_settings.value.return_value = UiThemes.BoostedLight
    app = MagicMock()
    set_default_theme(app)
    mocked_apply.assert_called_once()
    assert mocked_apply.call_args.args[:3] == (app, False, False)


@patch('openlp.core.ui.style.apply_boosted_theme')
def test_set_default_theme_high_contrast(mocked_apply, mock_settings):
    """The high contrast variant is dark and asks for the high contrast tokens"""
    mock_settings.value.return_value = UiThemes.BoostedHighContrast
    app = MagicMock()
    set_default_theme(app)
    assert mocked_apply.call_args.args[:3] == (app, True, True)


def test_high_contrast_stylesheet(mock_settings):
    from openlp.core.ui.boosted import HIGH_CONTRAST
    mock_settings.value.return_value = UiThemes.BoostedHighContrast
    assert get_application_stylesheet() == build_stylesheet(HIGH_CONTRAST)
    assert get_icon_color() == HIGH_CONTRAST.icon


def test_apply_boosted_theme_scales_font(qapp):
    from PySide6 import QtWidgets
    from openlp.core.ui.boosted import apply_boosted_theme
    app = QtWidgets.QApplication.instance()
    original = app.font()
    try:
        apply_boosted_theme(app, True, font_scale=100)
        base = app.font().pointSizeF()
        apply_boosted_theme(app, True, font_scale=150)
        assert abs(app.font().pointSizeF() - base * 1.5) < 0.01
    finally:
        app.setFont(original)
