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
The :mod:`~openlp.core.ui.boosted` module contains the "Boosted" interface theme: a set of design tokens, a matching
Qt palette and a complete application stylesheet.

The theme is designed for the operator's desk: low glare in a dark room, a clear distinction between what is being
prepared (preview, blue) and what the audience sees (live, red), and an unmistakable warning when the screen is hidden.
"""
from dataclasses import dataclass

from PySide6 import QtGui


@dataclass(frozen=True)
class BoostedTokens:
    """
    Semantic colour tokens used by the Boosted theme.
    """
    is_dark: bool
    window: str          # application background
    surface: str         # panels, lists
    surface_raised: str  # headers, toolbars, inputs
    surface_hover: str   # hover state for interactive surfaces
    border: str
    border_strong: str
    text: str
    text_muted: str
    text_disabled: str
    accent: str          # selection, focus, preview
    accent_text: str     # text on top of the accent colour
    accent_soft: str     # translucent accent for selected rows
    live: str            # what the audience sees
    live_soft: str
    warning: str         # screen hidden / blanked
    warning_soft: str
    success: str
    icon: str


DARK = BoostedTokens(
    is_dark=True,
    window='#111317',
    surface='#171a1f',
    surface_raised='#1e2228',
    surface_hover='#272c34',
    border='#2a2f37',
    border_strong='#3a414c',
    text='#e6e8ec',
    text_muted='#9aa2ae',
    text_disabled='#5c636e',
    accent='#4c8dff',
    accent_text='#ffffff',
    accent_soft='rgba(76, 141, 255, 0.22)',
    live='#f04848',
    live_soft='rgba(240, 72, 72, 0.16)',
    warning='#f5a524',
    warning_soft='rgba(245, 165, 36, 0.18)',
    success='#2fbf71',
    icon='#c5cbd4',
)

LIGHT = BoostedTokens(
    is_dark=False,
    window='#eef0f3',
    surface='#ffffff',
    surface_raised='#f6f7f9',
    surface_hover='#e7eaef',
    border='#d9dde3',
    border_strong='#c2c8d1',
    text='#1a1e25',
    text_muted='#5d6673',
    text_disabled='#a3aab4',
    accent='#2f6fe4',
    accent_text='#ffffff',
    accent_soft='rgba(47, 111, 228, 0.16)',
    live='#d92d2d',
    live_soft='rgba(217, 45, 45, 0.10)',
    warning='#c77700',
    warning_soft='rgba(199, 119, 0, 0.14)',
    success='#198754',
    icon='#3b4350',
)


HIGH_CONTRAST = BoostedTokens(
    is_dark=True,
    window='#000000',
    surface='#000000',
    surface_raised='#0d0d0d',
    surface_hover='#262626',
    border='#8c8c8c',
    border_strong='#ffffff',
    text='#ffffff',
    text_muted='#e0e0e0',
    text_disabled='#9e9e9e',
    accent='#ffd60a',
    accent_text='#000000',
    accent_soft='rgba(255, 214, 10, 0.30)',
    live='#ff4d4d',
    live_soft='rgba(255, 77, 77, 0.30)',
    warning='#ffd60a',
    warning_soft='rgba(255, 214, 10, 0.25)',
    success='#3dff8c',
    icon='#ffffff',
)


def get_tokens(is_dark, high_contrast=False):
    """
    Return the token set for the requested variant.

    :param bool is_dark: Whether the dark variant is wanted
    :param bool high_contrast: Whether the high contrast variant is wanted (always dark)
    :rtype: BoostedTokens
    """
    if high_contrast:
        return HIGH_CONTRAST
    return DARK if is_dark else LIGHT


def build_palette(tokens):
    """
    Build a :class:`QtGui.QPalette` that matches the token set, so that widgets drawn by the Fusion style (check boxes,
    radio buttons, sliders...) blend in with the stylesheet.

    :param BoostedTokens tokens: The colour tokens
    :rtype: QtGui.QPalette
    """
    role = QtGui.QPalette.ColorRole
    group = QtGui.QPalette.ColorGroup
    palette = QtGui.QPalette()
    colour = QtGui.QColor
    palette.setColor(role.Window, colour(tokens.window))
    palette.setColor(role.WindowText, colour(tokens.text))
    palette.setColor(role.Base, colour(tokens.surface))
    palette.setColor(role.AlternateBase, colour(tokens.surface_raised))
    palette.setColor(role.ToolTipBase, colour(tokens.surface_raised))
    palette.setColor(role.ToolTipText, colour(tokens.text))
    palette.setColor(role.PlaceholderText, colour(tokens.text_muted))
    palette.setColor(role.Text, colour(tokens.text))
    palette.setColor(role.Button, colour(tokens.surface_raised))
    palette.setColor(role.ButtonText, colour(tokens.text))
    palette.setColor(role.BrightText, colour(tokens.live))
    palette.setColor(role.Link, colour(tokens.accent))
    palette.setColor(role.Highlight, colour(tokens.accent))
    palette.setColor(role.HighlightedText, colour(tokens.accent_text))
    palette.setColor(role.Light, colour(tokens.surface_hover))
    palette.setColor(role.Midlight, colour(tokens.border))
    palette.setColor(role.Mid, colour(tokens.border_strong))
    palette.setColor(role.Dark, colour(tokens.window))
    palette.setColor(role.Shadow, colour('#000000'))
    for disabled_role in (role.WindowText, role.Text, role.ButtonText, role.HighlightedText):
        palette.setColor(group.Disabled, disabled_role, colour(tokens.text_disabled))
    palette.setColor(group.Disabled, role.Light, QtGui.QColor(0, 0, 0, 0))
    return palette


def build_stylesheet(tokens):
    """
    Build the application wide stylesheet for the given tokens.

    :param BoostedTokens tokens: The colour tokens
    :rtype: str
    """
    t = tokens
    return f"""
/* ---------- Base ---------- */
QMainWindow, QDialog {{
    background: {t.window};
}}
QWidget {{
    color: {t.text};
}}
QMainWindow::separator {{
    background: {t.window};
    width: 6px;
    height: 6px;
}}
QMainWindow::separator:hover {{
    background: {t.accent_soft};
}}
QSplitter::handle {{
    background: {t.window};
}}
QSplitter::handle:hover {{
    background: {t.accent_soft};
}}
QSplitter::handle:vertical {{ height: 6px; }}
QSplitter::handle:horizontal {{ width: 6px; }}
QToolTip {{
    background: {t.surface_raised};
    color: {t.text};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
    padding: 6px 8px;
}}

/* ---------- Menus ---------- */
QMenuBar {{
    background: {t.window};
    border-bottom: 1px solid {t.border};
    padding: 2px 6px;
}}
QMenuBar::item {{
    background: transparent;
    padding: 6px 10px;
    border-radius: 6px;
}}
QMenuBar::item:selected, QMenuBar::item:pressed {{
    background: {t.surface_hover};
}}
QMenu {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{
    padding: 6px 28px 6px 12px;
    border-radius: 5px;
}}
QMenu::item:selected {{
    background: {t.accent};
    color: {t.accent_text};
}}
QMenu::item:disabled {{
    color: {t.text_disabled};
}}
QMenu::separator {{
    height: 1px;
    background: {t.border};
    margin: 5px 8px;
}}
QMenu::icon {{
    padding-left: 6px;
}}

/* ---------- Docks ---------- */
QDockWidget {{
    titlebar-close-icon: none;
    titlebar-normal-icon: none;
}}
QDockWidget::title {{
    background: {t.window};
    color: {t.text_muted};
    padding: 8px 10px 6px 10px;
    text-align: left;
    font-weight: 600;
}}

/* ---------- Toolbars & tool buttons ---------- */
QToolBar {{
    background: transparent;
    border: none;
    padding: 2px;
    spacing: 2px;
}}
QToolBar::separator {{
    background: {t.border};
    width: 1px;
    height: 1px;
    margin: 4px 6px;
}}
QToolButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 4px;
}}
QToolButton:hover {{
    background: {t.surface_hover};
    border-color: {t.border};
}}
QToolButton:pressed {{
    background: {t.border};
}}
QToolButton:checked {{
    background: {t.accent_soft};
    border-color: {t.accent};
}}
QToolButton:disabled {{
    color: {t.text_disabled};
}}
QToolButton[popupMode="1"] {{
    padding-right: 18px;
}}
QToolButton::menu-button {{
    border: none;
    width: 16px;
}}

/* ---------- Buttons ---------- */
QPushButton {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
    padding: 6px 14px;
    min-height: 18px;
}}
QPushButton:hover {{
    background: {t.surface_hover};
}}
QPushButton:pressed {{
    background: {t.border};
}}
QPushButton:default, QPushButton[primary="true"] {{
    background: {t.accent};
    border-color: {t.accent};
    color: {t.accent_text};
    font-weight: 600;
}}
QPushButton:default:hover, QPushButton[primary="true"]:hover {{
    border-color: {t.text};
}}
QPushButton:disabled {{
    color: {t.text_disabled};
    border-color: {t.border};
}}

/* ---------- Inputs ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QTimeEdit, QDateEdit, QComboBox {{
    background: {t.surface};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: {t.accent};
    selection-color: {t.accent_text};
}}
QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover,
QTimeEdit:hover, QComboBox:hover {{
    border-color: {t.text_muted};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QTimeEdit:focus, QComboBox:focus {{
    border: 1px solid {t.accent};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    color: {t.text_disabled};
    background: {t.surface_raised};
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
    selection-background-color: {t.accent};
    selection-color: {t.accent_text};
    padding: 4px;
    outline: 0;
}}

/* ---------- Lists, trees, tables ---------- */
QListView, QListWidget, QTreeView, QTreeWidget, QTableView, QTableWidget {{
    background: {t.surface};
    alternate-background-color: {t.surface_raised};
    border: 1px solid {t.border};
    border-radius: 8px;
    outline: 0;
    selection-background-color: {t.accent_soft};
    selection-color: {t.text};
}}
QListView::item, QTreeView::item {{
    padding: 4px 6px;
    border-radius: 4px;
}}
QListView::item:hover, QTreeView::item:hover {{
    background: {t.surface_hover};
}}
QListView::item:selected, QTreeView::item:selected {{
    background: {t.accent_soft};
    color: {t.text};
}}
QTableView::item:selected {{
    background: {t.accent_soft};
    color: {t.text};
}}
QHeaderView::section {{
    background: {t.surface_raised};
    color: {t.text_muted};
    border: none;
    border-bottom: 1px solid {t.border};
    padding: 6px 8px;
    font-weight: 600;
}}
QTableView QHeaderView::section:vertical {{
    background: {t.surface_raised};
    border: none;
    border-right: 1px solid {t.border};
    padding: 2px 6px;
}}
QTableCornerButton::section {{
    background: {t.surface_raised};
    border: none;
}}

/* ---------- Tabs ---------- */
QTabWidget::pane {{
    border: 1px solid {t.border};
    border-radius: 8px;
    top: -1px;
    background: {t.surface};
}}
QTabBar::tab {{
    background: transparent;
    color: {t.text_muted};
    padding: 7px 14px;
    border: none;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:hover {{
    color: {t.text};
}}
QTabBar::tab:selected {{
    color: {t.text};
    border-bottom: 2px solid {t.accent};
}}

/* ---------- Library sections (QToolBox) ---------- */
QToolBox::tab {{
    background: {t.surface_raised};
    color: {t.text_muted};
    border: 1px solid {t.border};
    border-radius: 6px;
    padding: 4px 8px;
    font-weight: 600;
}}
QToolBox::tab:hover {{
    background: {t.surface_hover};
    color: {t.text};
}}
QToolBox::tab:selected {{
    background: {t.accent_soft};
    border-color: {t.accent};
    color: {t.text};
}}

/* ---------- Group boxes & check boxes ---------- */
QGroupBox {{
    border: 1px solid {t.border};
    border-radius: 8px;
    margin-top: 14px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
    color: {t.text_muted};
}}

/* ---------- Scroll bars ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle {{
    background: {t.border_strong};
    border-radius: 3px;
    min-height: 28px;
    min-width: 28px;
}}
QScrollBar::handle:hover {{
    background: {t.text_muted};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0;
    height: 0;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}

/* ---------- Sliders & progress ---------- */
QSlider::groove:horizontal {{
    height: 4px;
    background: {t.border_strong};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {t.accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {t.text};
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 7px;
}}
QProgressBar {{
    background: {t.surface_raised};
    border: 1px solid {t.border};
    border-radius: 5px;
    text-align: center;
    max-height: 10px;
}}
QProgressBar::chunk {{
    background: {t.accent};
    border-radius: 4px;
}}

/* ---------- Status bar ---------- */
QStatusBar {{
    background: {t.window};
    border-top: 1px solid {t.border};
    color: {t.text_muted};
}}
QStatusBar QLabel {{
    color: {t.text_muted};
    padding: 0 8px;
}}

/* ---------- Slide controllers (preview / live) ---------- */
QWidget#controller_header {{
    background: {t.surface_raised};
    border: 1px solid {t.border};
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}}
QWidget#controller_header[mode="live"] {{
    border-top: 2px solid {t.live};
}}
QWidget#controller_header[mode="hidden"] {{
    border-top: 2px solid {t.warning};
}}
QWidget#controller_header[mode="preview"] {{
    border-top: 2px solid {t.accent};
}}
QLabel#controller_badge {{
    border-radius: 4px;
    padding: 3px 9px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#controller_badge[mode="preview"] {{
    background: {t.accent_soft};
    color: {t.accent};
}}
QLabel#controller_badge[mode="live"] {{
    background: {t.live};
    color: #ffffff;
}}
QLabel#controller_badge[mode="hidden"] {{
    background: {t.warning};
    color: #111317;
}}
QLabel#controller_title {{
    color: {t.text};
    font-weight: 600;
    padding-left: 6px;
}}
QLabel#controller_next {{
    color: {t.text_muted};
    padding-left: 34px;
    font-style: italic;
}}
QLabel#controller_timer {{
    color: {t.text_muted};
    font-family: "DejaVu Sans Mono", "Consolas", "Menlo", monospace;
    padding: 0 4px;
}}
QLabel#controller_notes {{
    background: {t.warning_soft};
    color: {t.text};
    border-left: 3px solid {t.warning};
    border-radius: 4px;
    padding: 4px 8px;
    margin-top: 4px;
}}
QLabel#controller_status {{
    color: {t.warning};
    font-weight: 600;
    padding-right: 8px;
}}
QToolBar#slide_controller_toolbar {{
    background: {t.surface_raised};
    border: 1px solid {t.border};
    border-top: none;
    border-bottom-left-radius: 8px;
    border-bottom-right-radius: 8px;
    padding: 4px 6px;
}}
QToolBar#slide_controller_toolbar QToolButton {{
    padding: 5px 8px;
}}
QToolBar#slide_controller_toolbar QToolButton:checked {{
    background: {t.accent_soft};
    border-color: {t.accent};
    color: {t.text};
}}
QToolBar#slide_controller_toolbar QToolButton#blank_screen_button:checked,
QToolBar#slide_controller_toolbar QToolButton#theme_screen_button:checked,
QToolBar#slide_controller_toolbar QToolButton#desktop_screen_button:checked {{
    background: {t.warning_soft};
    border-color: {t.warning};
}}
QToolBar#slide_controller_toolbar QToolButton#show_screen_button:checked {{
    background: {t.live_soft};
    border-color: {t.live};
}}
QToolBar#slide_controller_toolbar QToolButton#go_live_button {{
    background: {t.live};
    border-color: {t.live};
    color: #ffffff;
    font-weight: 700;
    padding: 5px 12px;
}}
QToolBar#slide_controller_toolbar QToolButton#go_live_button:hover {{
    border-color: {t.text};
}}
QFrame#preview_frame {{
    background: #000000;
    border: 1px solid {t.border};
    border-radius: 8px;
}}
QFrame#preview_frame[mode="live"] {{
    border: 2px solid {t.live};
}}
QFrame#preview_frame[mode="hidden"] {{
    border: 2px dashed {t.warning};
}}

/* ---------- Keyboard focus: always visible ---------- */
QToolButton:focus, QPushButton:focus, QCheckBox:focus, QRadioButton:focus {{
    border: 1px solid {t.accent};
}}
QListView:focus, QTreeView:focus, QTableView:focus {{
    border: 1px solid {t.accent};
}}

/* ---------- Command bar ---------- */
QToolBar#command_bar {{
    background: {t.window};
    border: none;
    border-bottom: 1px solid {t.border};
    padding: 4px 8px;
    spacing: 4px;
}}
QToolBar#command_bar QToolButton {{
    padding: 5px 10px;
}}
QLabel#command_bar_label {{
    color: {t.text_muted};
    padding: 0 4px 0 10px;
    font-weight: 600;
}}
QToolBar#command_bar QToolButton#layout_button {{
    border: 1px solid {t.border};
    border-radius: 0;
    margin: 0 -1px 0 0;
}}
QToolBar#command_bar QToolButton#layout_button:checked {{
    background: {t.accent_soft};
    border-color: {t.accent};
}}
QToolBar#command_bar QToolButton#screen_button {{
    border: 1px solid {t.border};
    font-weight: 600;
}}
QToolBar#command_bar QToolButton#screen_button[mode="live"]:checked {{
    background: {t.live};
    border-color: {t.live};
    color: #ffffff;
}}
QToolBar#command_bar QToolButton#screen_button[mode="theme"]:checked,
QToolBar#command_bar QToolButton#screen_button[mode="black"]:checked,
QToolBar#command_bar QToolButton#screen_button[mode="desktop"]:checked {{
    background: {t.warning};
    border-color: {t.warning};
    color: #111317;
}}
QLabel#screen_status_label[state="warning"], QLabel#save_status_label[state="unsaved"] {{
    color: {t.warning};
}}
QLabel#screen_status_label[state="ok"], QLabel#save_status_label[state="saved"] {{
    color: {t.text_muted};
}}

/* ---------- Service ---------- */
QLabel#service_progress_label {{
    color: {t.text_muted};
    padding: 4px 8px;
    font-weight: 600;
}}

/* ---------- Library search ---------- */
QToolButton#library_chip {{
    border: 1px solid {t.border_strong};
    border-radius: 12px;
    padding: 3px 10px;
    color: {t.text_muted};
}}
QToolButton#library_chip:checked {{
    background: {t.accent_soft};
    border-color: {t.accent};
    color: {t.text};
}}
QListWidget#library_results {{
    background: transparent;
    border: none;
}}
QListWidget#library_results::item {{
    padding: 2px 0;
}}
QListWidget#library_results::item:hover {{
    background: transparent;
}}
QFrame#library_card {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 8px;
}}
QFrame#library_card:hover {{
    border-color: {t.accent};
}}
QLabel#library_card_title {{
    font-weight: 600;
}}
QLabel#library_card_subtitle, QLabel#library_results_status {{
    color: {t.text_muted};
}}

/* ---------- Shortcuts overlay ---------- */
QLabel#shortcut_key {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-bottom-width: 2px;
    border-radius: 4px;
    padding: 1px 6px;
    font-family: "DejaVu Sans Mono", "Consolas", "Menlo", monospace;
}}
QLabel#shortcuts_hint {{
    color: {t.text_muted};
}}

/* ---------- First service checklist ---------- */
QFrame#onboarding_card {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-top: 3px solid {t.accent};
    border-radius: 10px;
}}
QLabel#onboarding_title {{
    font-weight: 700;
}}
QLabel#onboarding_step {{
    color: {t.text_muted};
    padding: 2px 0;
}}
QLabel#onboarding_step[done="true"] {{
    color: {t.success};
}}

/* ---------- Verse order chips ---------- */
QListWidget#verse_order_chip_list {{
    padding: 2px;
}}
QListWidget#verse_order_chip_list::item {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
}}
QListWidget#verse_order_chip_list::item:selected {{
    border-color: {t.accent};
    background: {t.accent_soft};
}}

/* ---------- Settings search ---------- */
QLabel[search_match="true"], QAbstractButton[search_match="true"] {{
    background: {t.warning_soft};
    border-radius: 4px;
}}
QGroupBox[search_match="true"] {{
    border-color: {t.warning};
}}

/* ---------- Toasts ---------- */
QFrame#toast {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-left: 3px solid {t.accent};
    border-radius: 8px;
}}
QLabel#toast_label {{
    color: {t.text};
}}
QPushButton#toast_action {{
    background: transparent;
    border: 1px solid {t.accent};
    color: {t.accent};
    font-weight: 600;
    padding: 4px 12px;
}}
QPushButton#toast_action:hover {{
    background: {t.accent_soft};
}}
QToolButton#toast_close {{
    color: {t.text_muted};
    border: none;
}}

/* ---------- Quick search ---------- */
QToolButton#quick_search_button {{
    background: {t.surface};
    border: 1px solid {t.border_strong};
    border-radius: 6px;
    color: {t.text_muted};
    padding: 4px 12px;
    margin: 2px 6px;
}}
QToolButton#quick_search_button:hover {{
    border-color: {t.accent};
    color: {t.text};
}}
QFrame#quick_search_panel {{
    background: {t.surface_raised};
    border: 1px solid {t.border_strong};
    border-radius: 12px;
}}
QLineEdit#quick_search_input {{
    background: transparent;
    border: none;
    border-bottom: 1px solid {t.border};
    border-radius: 0;
    padding: 12px 14px;
    font-size: 16px;
}}
QListWidget#quick_search_results {{
    background: transparent;
    border: none;
    padding: 4px;
}}
QListWidget#quick_search_results::item {{
    padding: 8px 10px;
    border-radius: 6px;
}}
QListWidget#quick_search_results::item:selected {{
    background: {t.accent};
    color: {t.accent_text};
}}
QLabel#quick_search_hint {{
    color: {t.text_muted};
    padding: 8px 14px;
    border-top: 1px solid {t.border};
}}
"""


def apply_boosted_theme(app, is_dark, high_contrast=False, font_scale=100):
    """
    Apply the Boosted theme (style, palette, text size) to the application.

    :param QtWidgets.QApplication app: The application
    :param bool is_dark: Use the dark variant
    :param bool high_contrast: Use the high contrast variant
    :param int font_scale: Size of the interface text, in percent
    """
    tokens = get_tokens(is_dark, high_contrast)
    app.setStyle('Fusion')
    app.setPalette(build_palette(tokens))
    font = app.font()
    size = max(font.pointSizeF(), 10)
    if font_scale and font_scale != 100:
        size = size * max(min(font_scale, 200), 70) / 100
    font.setPointSizeF(size)
    app.setFont(font)
    return tokens


def repolish(widget):
    """
    Re-apply the stylesheet to a widget after one of its dynamic properties changed.

    :param QtWidgets.QWidget widget: The widget to refresh
    """
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


# Colours of the song sections, by the first letter of the (translated) tag: verse, chorus, bridge, pre-chorus...
SECTION_COLOURS = {'V': '#4c8dff', 'C': '#f5a524', 'B': '#2fbf71', 'P': '#b07cff', 'I': '#22b8cf', 'E': '#f06595'}
OTHER_SECTION_COLOURS = ['#22b8cf', '#f06595', '#94d82d', '#ff922b']


def section_colour(letter):
    """
    The colour for a section label, from its first letter. Letters not in :data:`SECTION_COLOURS` (other languages)
    still get a stable colour.
    """
    if not letter or not letter.isalpha():
        return None
    letter = letter.upper()
    return SECTION_COLOURS.get(letter, OTHER_SECTION_COLOURS[ord(letter) % len(OTHER_SECTION_COLOURS)])
