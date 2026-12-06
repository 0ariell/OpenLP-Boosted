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
The :mod:`~openlp.plugins.obs_studio.lib.obs_studio_tab` module is the OBS page of the settings: the connection to OBS,
the rules that say what OBS does when something goes live, and a log of what happened.
"""
from PySide6 import QtCore, QtWidgets

from openlp.core.common.i18n import translate
from openlp.core.common.registry import Registry
from openlp.core.live_events import LiveEvent
from openlp.core.lib.settingstab import SettingsTab
from openlp.core.ui.icons import UiIcons
from openlp.plugins.obs_studio.lib.rule_dialogs import RuleDialog, describe_do, describe_when
from openlp.plugins.obs_studio.lib.rules import PRESETS, build_plan, default_rules, rules_from_json, rules_to_json

RULES_SETTING = 'obs_studio/rules'


def load_rules(settings):
    """
    The saved rules, or the ready-made ones (switched off) the first time.
    """
    saved = settings.value(RULES_SETTING)
    return rules_from_json(saved) if saved else default_rules()


def describe_state(state):
    """
    One line saying how the connection to OBS is, for the settings page and the status bar.
    """
    if state.connected:
        text = translate('ObsStudioPlugin.ObsStudioTab', 'Connected to OBS {version}').format(version=state.version)
        if state.scene:
            text += translate('ObsStudioPlugin.ObsStudioTab', ' · scene: {scene}').format(scene=state.scene)
        return text
    return state.error or translate('ObsStudioPlugin.ObsStudioTab', 'Not connected')


class ObsStudioTab(SettingsTab):
    """
    The OBS settings page.
    """
    def __init__(self, parent, title, visible_title=None, icon_path=None):
        self.rules = []
        self.inventory = None
        self.link = None
        super().__init__(parent, title, visible_title, icon_path)

    def setup_ui(self):
        self.setObjectName('ObsStudioTab')
        super().setup_ui()
        # Left: connection and log
        self.connection_group_box = QtWidgets.QGroupBox(self.left_column)
        connection_layout = QtWidgets.QFormLayout(self.connection_group_box)
        self.host_label = QtWidgets.QLabel(self.connection_group_box)
        self.host_line_edit = QtWidgets.QLineEdit(self.connection_group_box)
        self.host_line_edit.setMaxLength(64)
        connection_layout.addRow(self.host_label, self.host_line_edit)
        self.port_label = QtWidgets.QLabel(self.connection_group_box)
        self.port_spin_box = QtWidgets.QSpinBox(self.connection_group_box)
        self.port_spin_box.setRange(1, 65535)
        connection_layout.addRow(self.port_label, self.port_spin_box)
        self.password_label = QtWidgets.QLabel(self.connection_group_box)
        self.password_line_edit = QtWidgets.QLineEdit(self.connection_group_box)
        self.password_line_edit.setMaxLength(64)
        self.password_line_edit.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        connection_layout.addRow(self.password_label, self.password_line_edit)
        self.connect_button = QtWidgets.QPushButton(self.connection_group_box)
        connection_layout.addRow(self.connect_button)
        self.status_label = QtWidgets.QLabel(self.connection_group_box)
        self.status_label.setObjectName('obs_status_label')
        self.status_label.setWordWrap(True)
        connection_layout.addRow(self.status_label)
        self.left_layout.addWidget(self.connection_group_box)
        self.overlay_group_box = QtWidgets.QGroupBox(self.left_column)
        overlay_layout = QtWidgets.QVBoxLayout(self.overlay_group_box)
        self.overlay_label = QtWidgets.QLabel(self.overlay_group_box)
        self.overlay_label.setWordWrap(True)
        self.overlay_label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        overlay_layout.addWidget(self.overlay_label)
        self.copy_overlay_button = QtWidgets.QPushButton(self.overlay_group_box)
        overlay_layout.addWidget(self.copy_overlay_button)
        self.left_layout.addWidget(self.overlay_group_box)
        self.log_group_box = QtWidgets.QGroupBox(self.left_column)
        log_layout = QtWidgets.QVBoxLayout(self.log_group_box)
        self.log_edit = QtWidgets.QPlainTextEdit(self.log_group_box)
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumBlockCount(200)
        self.log_edit.setMinimumHeight(110)
        log_layout.addWidget(self.log_edit)
        self.left_layout.addWidget(self.log_group_box, stretch=1)
        # Right: the rules
        self.rules_group_box = QtWidgets.QGroupBox(self.right_column)
        rules_layout = QtWidgets.QVBoxLayout(self.rules_group_box)
        self.rules_table = QtWidgets.QTableWidget(0, 3, self.rules_group_box)
        self.rules_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.rules_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.rules_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.rules_table.verticalHeader().setVisible(False)
        self.rules_table.horizontalHeader().setStretchLastSection(True)
        self.rules_table.setWordWrap(True)
        rules_layout.addWidget(self.rules_table, stretch=1)
        buttons = QtWidgets.QGridLayout()
        self.add_button = QtWidgets.QPushButton(self.rules_group_box)
        self.add_menu = QtWidgets.QMenu(self.add_button)
        self.add_button.setMenu(self.add_menu)
        self.edit_button = QtWidgets.QPushButton(self.rules_group_box)
        self.copy_button = QtWidgets.QPushButton(self.rules_group_box)
        self.delete_button = QtWidgets.QPushButton(self.rules_group_box)
        self.up_button = QtWidgets.QPushButton(UiIcons().arrow_up, '', self.rules_group_box)
        self.down_button = QtWidgets.QPushButton(UiIcons().arrow_down, '', self.rules_group_box)
        self.test_button = QtWidgets.QPushButton(self.rules_group_box)
        for index, button in enumerate((self.add_button, self.edit_button, self.copy_button, self.delete_button,
                                        self.up_button, self.down_button, self.test_button)):
            buttons.addWidget(button, index // 4, index % 4)
        rules_layout.addLayout(buttons)
        self.rules_hint_label = QtWidgets.QLabel(self.rules_group_box)
        self.rules_hint_label.setWordWrap(True)
        rules_layout.addWidget(self.rules_hint_label)
        self.right_layout.addWidget(self.rules_group_box, stretch=1)
        self.connect_button.clicked.connect(self.on_connect_clicked)
        self.copy_overlay_button.clicked.connect(self.on_copy_overlay_clicked)
        self.edit_button.clicked.connect(self.on_edit_clicked)
        self.rules_table.itemDoubleClicked.connect(lambda item: self.on_edit_clicked())
        self.rules_table.itemChanged.connect(self.on_rule_checked)
        self.copy_button.clicked.connect(self.on_copy_clicked)
        self.delete_button.clicked.connect(self.on_delete_clicked)
        self.up_button.clicked.connect(lambda: self.move_rule(-1))
        self.down_button.clicked.connect(lambda: self.move_rule(1))
        self.test_button.clicked.connect(self.on_test_clicked)
        self.rules_table.itemSelectionChanged.connect(self.update_buttons)

    def retranslate_ui(self):
        translated = translate('ObsStudioPlugin.ObsStudioTab', 'OBS Studio')
        self.tab_title_visible = translated
        self.connection_group_box.setTitle(translate('ObsStudioPlugin.ObsStudioTab', 'Connection to OBS'))
        self.host_label.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Address:'))
        self.port_label.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Port:'))
        self.password_label.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Password:'))
        self.connect_button.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Connect and test'))
        self.overlay_group_box.setTitle(translate('ObsStudioPlugin.ObsStudioTab', 'Big verse and lyrics in OBS'))
        self.copy_overlay_button.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Copy the overlay address'))
        self.log_group_box.setTitle(translate('ObsStudioPlugin.ObsStudioTab', 'What happened'))
        self.rules_group_box.setTitle(translate('ObsStudioPlugin.ObsStudioTab', 'When something goes live…'))
        self.rules_table.setHorizontalHeaderLabels([
            '', translate('ObsStudioPlugin.ObsStudioTab', 'When'),
            translate('ObsStudioPlugin.ObsStudioTab', 'OBS does')])
        self.add_button.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Add'))
        self.edit_button.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Edit…'))
        self.copy_button.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Duplicate'))
        self.delete_button.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Delete'))
        self.test_button.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Try it'))
        self.up_button.setToolTip(translate('ObsStudioPlugin.ObsStudioTab', 'Move up (rules are checked in order)'))
        self.down_button.setToolTip(translate('ObsStudioPlugin.ObsStudioTab', 'Move down'))
        self.test_button.setToolTip(translate('ObsStudioPlugin.ObsStudioTab',
                                              'Run the selected rule now with a sample verse, to see what OBS does.'))
        self.rules_hint_label.setText(translate(
            'ObsStudioPlugin.ObsStudioTab', 'The first rule that applies wins. The ready-made rules are switched off: '
            'tick them once the scenes and sources exist in OBS (see "Connect and test" to list them).'))
        presets = {
            'verse': translate('ObsStudioPlugin.ObsStudioTab', 'Bible verse big'),
            'song': translate('ObsStudioPlugin.ObsStudioTab', 'Song lyrics'),
            'fullscreen': translate('ObsStudioPlugin.ObsStudioTab', 'Full screen item'),
            'black': translate('ObsStudioPlugin.ObsStudioTab', 'Screen black → waiting scene'),
            'show': translate('ObsStudioPlugin.ObsStudioTab', 'Screen shown again → back'),
        }
        self.add_menu.clear()
        self.add_menu.addAction(translate('ObsStudioPlugin.ObsStudioTab', 'New empty rule…'), self.on_add_clicked)
        self.add_menu.addSeparator()
        for key, name in presets.items():
            self.add_menu.addAction(name, lambda checked=False, preset=key: self.on_add_preset(preset))

    # --- the link and its answers -------------------------------------------------------------------------------

    def initialise(self):
        self.link = Registry().get('obs_link')
        if self.link is not None:
            self.link.state_changed.connect(self.on_state_changed)
            self.link.log_added.connect(self.log_edit.appendPlainText)
            self.link.inventory_ready.connect(self.on_inventory_ready)

    def on_state_changed(self, state):
        self.status_label.setText(describe_state(state))
        self.status_label.setProperty('state', 'ok' if state.connected else 'down')
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        if state.connected and self.inventory is None:
            self.link.fetch_inventory()

    def on_inventory_ready(self, inventory):
        if isinstance(inventory, dict):
            self.inventory = inventory

    def on_connect_clicked(self):
        """
        Use the connection settings of the form now (without saving) and list what OBS has.
        """
        if self.link is None:
            return
        self.inventory = None
        self.link.configure(self.host_line_edit.text().strip() or 'localhost', self.port_spin_box.value(),
                            self.password_line_edit.text(), self.rules)
        if self.link.running:
            self.link._client.reconnect_now() if self.link._client is not None else None
        else:
            self.link.start()
        self.status_label.setText(translate('ObsStudioPlugin.ObsStudioTab', 'Connecting…'))

    def overlay_url(self):
        server = Registry().get('web_server')
        port = server.port if server is not None and server.port else self.settings.value('api/port')
        return 'http://127.0.0.1:{port}/obs/overlay'.format(port=port)

    def on_copy_overlay_clicked(self):
        QtWidgets.QApplication.clipboard().setText(self.overlay_url())

    # --- rules ----------------------------------------------------------------------------------------------------

    def fill_table(self, select=None):
        self.rules_table.blockSignals(True)
        self.rules_table.setRowCount(len(self.rules))
        for row, rule in enumerate(self.rules):
            check = QtWidgets.QTableWidgetItem()
            check.setFlags(QtCore.Qt.ItemFlag.ItemIsUserCheckable | QtCore.Qt.ItemFlag.ItemIsEnabled |
                           QtCore.Qt.ItemFlag.ItemIsSelectable)
            check.setCheckState(QtCore.Qt.CheckState.Checked if rule.enabled else QtCore.Qt.CheckState.Unchecked)
            check.setToolTip(rule.name)
            self.rules_table.setItem(row, 0, check)
            self.rules_table.setItem(row, 1, QtWidgets.QTableWidgetItem('{name}\n{when}'.format(
                name=rule.name, when=describe_when(rule))))
            self.rules_table.setItem(row, 2, QtWidgets.QTableWidgetItem(describe_do(rule)))
        self.rules_table.resizeColumnToContents(0)
        self.rules_table.setColumnWidth(1, max(self.rules_table.width() // 3, 160))
        self.rules_table.resizeRowsToContents()
        self.rules_table.blockSignals(False)
        if select is not None and 0 <= select < len(self.rules):
            self.rules_table.selectRow(select)
        self.update_buttons()

    def selected_row(self):
        rows = self.rules_table.selectionModel().selectedRows() if self.rules_table.selectionModel() else []
        return rows[0].row() if rows else -1

    def update_buttons(self):
        row = self.selected_row()
        for button in (self.edit_button, self.copy_button, self.delete_button, self.test_button):
            button.setEnabled(row >= 0)
        self.up_button.setEnabled(row > 0)
        self.down_button.setEnabled(0 <= row < len(self.rules) - 1)

    def on_rule_checked(self, item):
        if item.column() == 0 and 0 <= item.row() < len(self.rules):
            self.rules[item.row()].enabled = item.checkState() == QtCore.Qt.CheckState.Checked

    def edit_rule(self, rule):
        dialog = RuleDialog(self, rule, self.inventory)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            return dialog.rule(enabled=rule.enabled if rule is not None else True)
        return None

    def on_add_clicked(self):
        rule = self.edit_rule(None)
        if rule is not None:
            self.rules.append(rule)
            self.fill_table(len(self.rules) - 1)

    def on_add_preset(self, key):
        scenes = (self.inventory or {}).get('scenes', [])
        rule = PRESETS[key]()
        rule.enabled = True
        # Offer the scenes OBS really has, when it has a scene with the preset's name or only one that fits
        for action in rule.actions:
            if action.type == 'scene' and scenes and action.scene not in scenes and action.scene != '<previous>':
                action.scene = scenes[0]
        self.rules.append(rule)
        self.fill_table(len(self.rules) - 1)
        self.on_edit_clicked()

    def on_edit_clicked(self):
        row = self.selected_row()
        if row < 0:
            return
        rule = self.edit_rule(self.rules[row])
        if rule is not None:
            self.rules[row] = rule
            self.fill_table(row)

    def on_copy_clicked(self):
        row = self.selected_row()
        if row >= 0:
            copy = type(self.rules[row]).from_dict(self.rules[row].to_dict())
            copy.name = translate('ObsStudioPlugin.ObsStudioTab', '{name} (copy)').format(name=copy.name)
            self.rules.insert(row + 1, copy)
            self.fill_table(row + 1)

    def on_delete_clicked(self):
        row = self.selected_row()
        if row >= 0:
            del self.rules[row]
            self.fill_table(min(row, len(self.rules) - 1))

    def move_rule(self, step):
        row = self.selected_row()
        target = row + step
        if row >= 0 and 0 <= target < len(self.rules):
            self.rules[row], self.rules[target] = self.rules[target], self.rules[row]
            self.fill_table(target)

    def on_test_clicked(self):
        """
        Run the selected rule with a sample, so the result can be seen in OBS straight away.
        """
        row = self.selected_row()
        if row < 0 or self.link is None:
            return
        sample = LiveEvent(kind='item', plugin='bibles', item_type='bible', title='John 3:16', row=0, count=1,
                           text='For God so loved the world that he gave his one and only Son',
                           reference='John 3:16', version='NIV', uid='sample')
        self.link.run_plan(build_plan(self.rules[row], sample))
        self.log_edit.appendPlainText(translate('ObsStudioPlugin.ObsStudioTab',
                                                'Tried "{name}" with a sample verse').format(name=self.rules[row].name))

    # --- settings -------------------------------------------------------------------------------------------------

    def load(self):
        self.host_line_edit.setText(self.settings.value('obs_studio/host'))
        self.port_spin_box.setValue(int(self.settings.value('obs_studio/port')))
        self.password_line_edit.setText(self.settings.value('obs_studio/password'))
        self.rules = load_rules(self.settings)
        self.fill_table()
        self.overlay_label.setText(translate(
            'ObsStudioPlugin.ObsStudioTab',
            'Add a Browser Source in OBS with this address (width 1920, height 1080) to get the verse or the lyrics '
            'with animation and a transparent background:<br/><b>{url}</b><br/>Options: ?mode=lower (lower third), '
            '?mode=full, ?size=6, ?color=ffffff, ?hide_after=10').format(url=self.overlay_url()))
        if self.link is not None:
            self.on_state_changed(self.link.state)

    def save(self):
        self.settings.setValue('obs_studio/host', self.host_line_edit.text().strip() or 'localhost')
        self.settings.setValue('obs_studio/port', self.port_spin_box.value())
        self.settings.setValue('obs_studio/password', self.password_line_edit.text())
        self.settings.setValue(RULES_SETTING, rules_to_json(self.rules))
        if self.link is not None:
            self.link.configure(self.host_line_edit.text().strip() or 'localhost', self.port_spin_box.value(),
                                self.password_line_edit.text(), self.rules)
            plugin = Registry().get('plugin_manager').get_plugin_by_name('obs_studio') \
                if Registry().get('plugin_manager') is not None else None
            if plugin is not None and plugin.is_active() and not self.link.running:
                self.link.start()

    def resizeEvent(self, event=None):
        """
        The default splits the page in two equal halves; the rules need most of the room.
        """
        QtWidgets.QWidget.resizeEvent(self, event)
        width = self.width() - self.tab_layout.spacing() - \
            self.tab_layout.contentsMargins().left() - self.tab_layout.contentsMargins().right()
        self.left_column.setFixedWidth(max(int(width * 0.38), self.left_column.minimumSizeHint().width()))
