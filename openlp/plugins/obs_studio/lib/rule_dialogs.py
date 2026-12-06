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
The :mod:`~openlp.plugins.obs_studio.lib.rule_dialogs` module has the windows to edit one OBS rule and one action.
"""
from PySide6 import QtCore, QtWidgets

from openlp.core.common.i18n import translate
from openlp.plugins.obs_studio.lib.rules import HIDE_MODES, ITEM_TYPES, PREVIOUS, RECORD_MODES, \
    STREAM_MODES, TRIGGERS, Action, Rule


def trigger_names():
    return {
        'item': translate('ObsStudioPlugin.Rules', 'An item goes live'),
        'slide': translate('ObsStudioPlugin.Rules', 'The slide changes'),
        'hide': translate('ObsStudioPlugin.Rules', 'The screen is hidden'),
        'show': translate('ObsStudioPlugin.Rules', 'The screen is shown again'),
        'clear': translate('ObsStudioPlugin.Rules', 'What was live is cleared'),
    }


def item_type_names():
    return {
        'song': translate('ObsStudioPlugin.Rules', 'Song'),
        'bible': translate('ObsStudioPlugin.Rules', 'Bible verse'),
        'custom': translate('ObsStudioPlugin.Rules', 'Custom slide'),
        'image': translate('ObsStudioPlugin.Rules', 'Image'),
        'media': translate('ObsStudioPlugin.Rules', 'Video or audio'),
        'presentation': translate('ObsStudioPlugin.Rules', 'Presentation'),
        'fullscreen': translate('ObsStudioPlugin.Rules', 'Anything full screen (image, video, presentation)'),
    }


def hide_mode_names():
    return {
        'blank': translate('ObsStudioPlugin.Rules', 'Black'),
        'theme': translate('ObsStudioPlugin.Rules', 'Theme'),
        'desktop': translate('ObsStudioPlugin.Rules', 'Desktop'),
    }


def action_type_names():
    return {
        'scene': translate('ObsStudioPlugin.Rules', 'Change scene'),
        'text': translate('ObsStudioPlugin.Rules', 'Write text in a text source'),
        'refresh_browser': translate('ObsStudioPlugin.Rules', 'Reload a browser source'),
        'item_visible': translate('ObsStudioPlugin.Rules', 'Show or hide a source in a scene'),
        'record': translate('ObsStudioPlugin.Rules', 'Recording'),
        'stream': translate('ObsStudioPlugin.Rules', 'Streaming'),
    }


def describe_action(action):
    """
    A short sentence for an action, for lists.
    """
    scene = translate('ObsStudioPlugin.Rules', '(previous scene)') if action.scene == PREVIOUS else action.scene
    if action.type == 'scene':
        text = translate('ObsStudioPlugin.Rules', 'Scene "{scene}"').format(scene=scene)
        if action.preview_only:
            text += translate('ObsStudioPlugin.Rules', ' (preview only)')
        return text
    if action.type == 'text':
        return translate('ObsStudioPlugin.Rules', 'Text in "{source}": {template}').format(
            source=action.source, template=' '.join(action.template.split())[:40])
    if action.type == 'refresh_browser':
        return translate('ObsStudioPlugin.Rules', 'Reload "{source}"').format(source=action.source)
    if action.type == 'item_visible':
        return translate('ObsStudioPlugin.Rules', '{verb} "{source}" in "{scene}"').format(
            verb=translate('ObsStudioPlugin.Rules', 'Show') if action.visible else
            translate('ObsStudioPlugin.Rules', 'Hide'), source=action.source, scene=action.scene)
    return '{kind}: {mode}'.format(kind=action_type_names().get(action.type, action.type), mode=action.mode)


def describe_when(rule):
    """
    A short sentence for when a rule fires, for lists.
    """
    triggers = trigger_names()
    parts = [', '.join(triggers[trigger] for trigger in TRIGGERS if trigger in rule.triggers)]
    if rule.item_types:
        names = item_type_names()
        parts.append(' / '.join(names[kind].split(' (')[0] for kind in ITEM_TYPES if kind in rule.item_types))
    if rule.hide_modes:
        names = hide_mode_names()
        parts.append(' / '.join(names[mode] for mode in HIDE_MODES if mode in rule.hide_modes))
    if rule.title_contains:
        parts.append(translate('ObsStudioPlugin.Rules', 'title has "{text}"').format(text=rule.title_contains))
    return ' · '.join(part for part in parts if part)


def describe_do(rule):
    text = '; '.join(describe_action(action) for action in rule.actions)
    if not text:
        text = translate('ObsStudioPlugin.Rules', '(nothing)')
    if rule.revert_after_s:
        text += translate('ObsStudioPlugin.Rules', ' — back after {seconds} s').format(seconds=rule.revert_after_s)
    return text


def _editable_combo(parent, items, current=''):
    combo = QtWidgets.QComboBox(parent)
    combo.setEditable(True)
    combo.addItems(items)
    combo.setCurrentText(current)
    return combo


class ActionDialog(QtWidgets.QDialog):
    """
    Edit one action: what to do in OBS.
    """
    def __init__(self, parent, action=None, inventory=None):
        super().__init__(parent)
        action = action or Action()
        inventory = inventory if isinstance(inventory, dict) else {}
        scenes = inventory.get('scenes', [])
        sources = [item['name'] for item in inventory.get('inputs', [])]
        self.setWindowTitle(translate('ObsStudioPlugin.Rules', 'OBS action'))
        self.setMinimumWidth(460)
        layout = QtWidgets.QVBoxLayout(self)
        self.form = QtWidgets.QFormLayout()
        layout.addLayout(self.form)
        self.type_combo = QtWidgets.QComboBox(self)
        for key, name in action_type_names().items():
            self.type_combo.addItem(name, key)
        self.type_combo.setCurrentIndex(max(self.type_combo.findData(action.type), 0))
        self.form.addRow(translate('ObsStudioPlugin.Rules', 'Do:'), self.type_combo)
        self.scene_combo = _editable_combo(self, [translate('ObsStudioPlugin.Rules', '(previous scene)')] + scenes,
                                           translate('ObsStudioPlugin.Rules', '(previous scene)')
                                           if action.scene == PREVIOUS else action.scene)
        self.scene_label = QtWidgets.QLabel(translate('ObsStudioPlugin.Rules', 'Scene:'))
        self.form.addRow(self.scene_label, self.scene_combo)
        self.source_combo = _editable_combo(self, sources, action.source)
        self.source_label = QtWidgets.QLabel(translate('ObsStudioPlugin.Rules', 'Source:'))
        self.form.addRow(self.source_label, self.source_combo)
        self.template_edit = QtWidgets.QPlainTextEdit(action.template, self)
        self.template_edit.setFixedHeight(70)
        self.template_edit.setToolTip(translate(
            'ObsStudioPlugin.Rules', 'You can use {text}, {text_oneline}, {reference}, {title}, {version}, {notes}, '
            '{row} and {count}.'))
        self.template_label = QtWidgets.QLabel(translate('ObsStudioPlugin.Rules', 'Text:'))
        self.form.addRow(self.template_label, self.template_edit)
        self.hint_label = QtWidgets.QLabel(translate(
            'ObsStudioPlugin.Rules', 'Fields: {text}  {text_oneline}  {reference}  {title}  {version}  {notes}'), self)
        self.hint_label.setWordWrap(True)
        self.form.addRow('', self.hint_label)
        self.transition_combo = _editable_combo(self, [''] + inventory.get('transitions', []), action.transition)
        self.transition_label = QtWidgets.QLabel(translate('ObsStudioPlugin.Rules', 'Transition (empty: the current):'))
        self.form.addRow(self.transition_label, self.transition_combo)
        self.duration_spin = QtWidgets.QSpinBox(self)
        self.duration_spin.setRange(0, 20000)
        self.duration_spin.setSingleStep(50)
        self.duration_spin.setSuffix(' ms')
        self.duration_spin.setSpecialValueText(translate('ObsStudioPlugin.Rules', 'as OBS has it'))
        self.duration_spin.setValue(action.duration)
        self.duration_label = QtWidgets.QLabel(translate('ObsStudioPlugin.Rules', 'Duration:'))
        self.form.addRow(self.duration_label, self.duration_spin)
        self.preview_check = QtWidgets.QCheckBox(translate('ObsStudioPlugin.Rules',
                                                           'Only put it in the preview (studio mode)'), self)
        self.preview_check.setChecked(action.preview_only)
        self.form.addRow('', self.preview_check)
        self.visible_check = QtWidgets.QCheckBox(translate('ObsStudioPlugin.Rules', 'Show the source (off: hide it)'),
                                                 self)
        self.visible_check.setChecked(action.visible)
        self.form.addRow('', self.visible_check)
        self.mode_combo = QtWidgets.QComboBox(self)
        self.mode_label = QtWidgets.QLabel(translate('ObsStudioPlugin.Rules', 'What:'))
        self.form.addRow(self.mode_label, self.mode_combo)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                             QtWidgets.QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._mode = action.mode
        self.type_combo.currentIndexChanged.connect(self.update_fields)
        self.update_fields()

    def _kind(self):
        return self.type_combo.currentData()

    def update_fields(self):
        kind = self._kind()
        shown = {
            self.scene_combo: kind in ('scene', 'item_visible'),
            self.source_combo: kind in ('text', 'refresh_browser', 'item_visible'),
            self.template_edit: kind == 'text',
            self.hint_label: kind == 'text',
            self.transition_combo: kind == 'scene',
            self.duration_spin: kind == 'scene',
            self.preview_check: kind == 'scene',
            self.visible_check: kind == 'item_visible',
            self.mode_combo: kind in ('record', 'stream'),
        }
        for widget, visible in shown.items():
            self.form.setRowVisible(widget, visible)
        for label, widget in ((self.scene_label, self.scene_combo), (self.source_label, self.source_combo),
                              (self.template_label, self.template_edit), (self.transition_label, self.transition_combo),
                              (self.duration_label, self.duration_spin), (self.mode_label, self.mode_combo)):
            label.setVisible(shown[widget])
        if kind in ('record', 'stream'):
            self.mode_combo.clear()
            modes = RECORD_MODES if kind == 'record' else STREAM_MODES
            names = {'start': translate('ObsStudioPlugin.Rules', 'Start'),
                     'stop': translate('ObsStudioPlugin.Rules', 'Stop'),
                     'toggle': translate('ObsStudioPlugin.Rules', 'Start or stop'),
                     'chapter': translate('ObsStudioPlugin.Rules', 'Add a chapter marker')}
            for mode in modes:
                self.mode_combo.addItem(names[mode], mode)
            self.mode_combo.setCurrentIndex(max(self.mode_combo.findData(self._mode), 0))

    def action(self):
        scene = self.scene_combo.currentText().strip()
        if scene == translate('ObsStudioPlugin.Rules', '(previous scene)'):
            scene = PREVIOUS
        return Action(type=self._kind(), scene=scene, source=self.source_combo.currentText().strip(),
                      template=self.template_edit.toPlainText(), transition=self.transition_combo.currentText().strip(),
                      duration=self.duration_spin.value(), visible=self.visible_check.isChecked(),
                      mode=self.mode_combo.currentData() or 'start', preview_only=self.preview_check.isChecked())


class RuleDialog(QtWidgets.QDialog):
    """
    Edit one rule: when it fires and what it does in OBS.
    """
    def __init__(self, parent, rule=None, inventory=None):
        super().__init__(parent)
        rule = rule or Rule(name='', actions=[])
        self.inventory = inventory
        self.actions = list(rule.actions)
        self.setWindowTitle(translate('ObsStudioPlugin.Rules', 'OBS rule'))
        self.setMinimumWidth(560)
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        layout.addLayout(form)
        self.name_edit = QtWidgets.QLineEdit(rule.name, self)
        form.addRow(translate('ObsStudioPlugin.Rules', 'Name:'), self.name_edit)
        self.trigger_checks = self._checks(trigger_names(), TRIGGERS, rule.triggers)
        when_box = QtWidgets.QGroupBox(translate('ObsStudioPlugin.Rules', 'When'), self)
        when_layout = QtWidgets.QGridLayout(when_box)
        for index, check in enumerate(self.trigger_checks.values()):
            when_layout.addWidget(check, index // 2, index % 2)
        layout.addWidget(when_box)
        filter_box = QtWidgets.QGroupBox(translate('ObsStudioPlugin.Rules',
                                                   'Only for (none ticked: for everything)'), self)
        filter_layout = QtWidgets.QGridLayout(filter_box)
        self.type_checks = self._checks(item_type_names(), ITEM_TYPES, rule.item_types)
        for index, check in enumerate(self.type_checks.values()):
            filter_layout.addWidget(check, index // 2, index % 2)
        self.mode_checks = self._checks(hide_mode_names(), HIDE_MODES, rule.hide_modes)
        row = (len(self.type_checks) + 1) // 2
        for index, check in enumerate(self.mode_checks.values()):
            filter_layout.addWidget(check, row, index)
        self.title_edit = QtWidgets.QLineEdit(rule.title_contains, self)
        self.title_edit.setPlaceholderText(translate('ObsStudioPlugin.Rules', 'The title contains… (optional)'))
        filter_layout.addWidget(self.title_edit, row + 1, 0, 1, 2)
        layout.addWidget(filter_box)
        actions_box = QtWidgets.QGroupBox(translate('ObsStudioPlugin.Rules', 'Then, in OBS'), self)
        actions_layout = QtWidgets.QHBoxLayout(actions_box)
        self.actions_list = QtWidgets.QListWidget(self)
        self.actions_list.setMinimumHeight(90)
        actions_layout.addWidget(self.actions_list, stretch=1)
        buttons_layout = QtWidgets.QVBoxLayout()
        self.add_action_button = QtWidgets.QPushButton(translate('ObsStudioPlugin.Rules', 'Add…'), self)
        self.edit_action_button = QtWidgets.QPushButton(translate('ObsStudioPlugin.Rules', 'Edit…'), self)
        self.remove_action_button = QtWidgets.QPushButton(translate('ObsStudioPlugin.Rules', 'Remove'), self)
        for button in (self.add_action_button, self.edit_action_button, self.remove_action_button):
            buttons_layout.addWidget(button)
        buttons_layout.addStretch()
        actions_layout.addLayout(buttons_layout)
        layout.addWidget(actions_box)
        timing_form = QtWidgets.QFormLayout()
        layout.addLayout(timing_form)
        self.delay_spin = QtWidgets.QSpinBox(self)
        self.delay_spin.setRange(0, 60000)
        self.delay_spin.setSingleStep(100)
        self.delay_spin.setSuffix(' ms')
        self.delay_spin.setValue(rule.delay_ms)
        timing_form.addRow(translate('ObsStudioPlugin.Rules', 'Wait before doing it:'), self.delay_spin)
        self.revert_spin = QtWidgets.QSpinBox(self)
        self.revert_spin.setRange(0, 3600)
        self.revert_spin.setSuffix(' s')
        self.revert_spin.setSpecialValueText(translate('ObsStudioPlugin.Rules', 'never'))
        self.revert_spin.setValue(rule.revert_after_s)
        timing_form.addRow(translate('ObsStudioPlugin.Rules', 'Go back after:'), self.revert_spin)
        scenes = (inventory or {}).get('scenes', []) if isinstance(inventory, dict) else []
        self.revert_combo = _editable_combo(self, [''] + scenes, rule.revert_scene)
        self.revert_combo.setToolTip(translate('ObsStudioPlugin.Rules',
                                               'Empty: the scene OBS had before. If you change the scene in OBS by '
                                               'hand, OpenLP does not go back.'))
        timing_form.addRow(translate('ObsStudioPlugin.Rules', 'Go back to scene:'), self.revert_combo)
        self.stop_check = QtWidgets.QCheckBox(translate('ObsStudioPlugin.Rules',
                                                        'If this rule applies, do not look at the rules below'), self)
        self.stop_check.setChecked(rule.stop)
        layout.addWidget(self.stop_check)
        self.buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                                  QtWidgets.QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.add_action_button.clicked.connect(self.on_add_action)
        self.edit_action_button.clicked.connect(self.on_edit_action)
        self.remove_action_button.clicked.connect(self.on_remove_action)
        self.actions_list.itemDoubleClicked.connect(lambda item: self.on_edit_action())
        self.refresh_actions()

    @staticmethod
    def _checks(names, keys, selected):
        checks = {}
        for key in keys:
            check = QtWidgets.QCheckBox(names[key])
            check.setChecked(key in selected)
            checks[key] = check
        return checks

    def refresh_actions(self):
        self.actions_list.clear()
        for action in self.actions:
            self.actions_list.addItem(describe_action(action))

    def on_add_action(self):
        dialog = ActionDialog(self, None, self.inventory)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.actions.append(dialog.action())
            self.refresh_actions()

    def on_edit_action(self):
        row = self.actions_list.currentRow()
        if row < 0:
            return
        dialog = ActionDialog(self, self.actions[row], self.inventory)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.actions[row] = dialog.action()
            self.refresh_actions()
            self.actions_list.setCurrentRow(row)

    def on_remove_action(self):
        row = self.actions_list.currentRow()
        if row >= 0:
            del self.actions[row]
            self.refresh_actions()

    def accept(self):
        triggers = [key for key, check in self.trigger_checks.items() if check.isChecked()]
        if not triggers:
            QtWidgets.QToolTip.showText(QtCore.QCursor.pos(), translate(
                'ObsStudioPlugin.Rules', 'Tick when the rule should fire.'), self)
            return
        super().accept()

    def rule(self, enabled=True):
        return Rule(
            name=self.name_edit.text().strip() or translate('ObsStudioPlugin.Rules', 'New rule'), enabled=enabled,
            triggers=[key for key, check in self.trigger_checks.items() if check.isChecked()],
            item_types=[key for key, check in self.type_checks.items() if check.isChecked()],
            hide_modes=[key for key, check in self.mode_checks.items() if check.isChecked()],
            title_contains=self.title_edit.text().strip(), actions=list(self.actions), delay_ms=self.delay_spin.value(),
            revert_after_s=self.revert_spin.value(), revert_scene=self.revert_combo.currentText().strip(),
            stop=self.stop_check.isChecked())
