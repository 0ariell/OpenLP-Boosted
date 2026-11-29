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
Package to test the :mod:`~openlp.core.ui.autosave` module and the service recovery in the service manager.
"""
import json
import zipfile
from unittest.mock import MagicMock, patch

from PySide6 import QtWidgets

from openlp.core.lib.serviceitem import ItemCapabilities
from openlp.core.ui.autosave import has_autosave, remove_autosave, write_autosave
from tests.openlp_core.ui.test_servicemanager import _add_song_service_item, service_manager  # noqa: F401


def _read_service(path):
    with zipfile.ZipFile(str(path)) as zip_file:
        return json.loads(zip_file.read('service_data.osj'))


def test_write_and_remove_autosave(tmp_path):
    """The recovery copy is a zip with the service data and can be removed"""
    path = tmp_path / 'autosave.oszl'
    service = [{'openlp_core': {'lite-service': True}}, {'serviceitem': {'header': {'title': 'x'}}}]

    write_autosave(service, path)

    assert has_autosave(path)
    assert _read_service(path)[1]['serviceitem']['header']['title'] == 'x'
    assert not list(tmp_path.glob('*.part'))
    remove_autosave(path)
    assert not has_autosave(path)


def test_write_autosave_keeps_previous_copy_on_failure(tmp_path):
    """A failure while writing leaves the previous recovery copy untouched"""
    path = tmp_path / 'autosave.oszl'
    write_autosave([{'openlp_core': {}}, {'serviceitem': {'header': {'title': 'old'}}}], path)

    # WHEN: writing fails half way
    with patch('openlp.core.ui.autosave.os.replace', side_effect=OSError('disk full')):
        try:
            write_autosave([{'openlp_core': {}}, {'serviceitem': {'header': {'title': 'new'}}}], path)
        except OSError:
            pass

    # THEN: the old copy is still readable and no partial file remains
    assert _read_service(path)[1]['serviceitem']['header']['title'] == 'old'
    assert not list(tmp_path.glob('*.part'))


def test_service_manager_autosave_only_when_modified(service_manager, settings, tmp_path):  # noqa: F811
    """The recovery copy is written for a modified service, once per change"""
    path = tmp_path / 'autosave.oszl'
    with patch('openlp.core.ui.servicemanager.get_autosave_path', return_value=path), \
            patch('openlp.core.ui.autosave.get_autosave_path', return_value=path):
        # An unmodified service is not written
        service_manager.autosave()
        assert not path.exists()

        # A modified one is
        _add_song_service_item(service_manager)
        service_manager.set_modified(True)
        service_manager.autosave()
        assert path.exists()
        titles = [item['serviceitem']['header']['title'] for item in _read_service(path) if 'serviceitem' in item]
        assert titles == ['Test item']

        # And not again until it changes
        path.unlink()
        service_manager._last_autosave = None
        service_manager.autosave()
        assert not path.exists()


def test_service_manager_autosave_disabled(service_manager, settings, tmp_path):  # noqa: F811
    """An interval of 0 turns the recovery copy off"""
    settings.setValue('advanced/autosave interval', 0)
    path = tmp_path / 'autosave.oszl'
    with patch('openlp.core.ui.servicemanager.get_autosave_path', return_value=path), \
            patch('openlp.core.ui.autosave.get_autosave_path', return_value=path):
        _add_song_service_item(service_manager)
        service_manager.set_modified(True)
        service_manager.autosave()
    assert not path.exists()


def test_recover_autosave_declined(service_manager, settings, tmp_path):  # noqa: F811
    """Declining the recovery removes the copy and restores nothing"""
    path = tmp_path / 'autosave.oszl'
    write_autosave([{'openlp_core': {'lite-service': True}}], path)
    with patch('openlp.core.ui.servicemanager.get_autosave_path', return_value=path), \
            patch('openlp.core.ui.servicemanager.has_autosave', return_value=True), \
            patch('openlp.core.ui.servicemanager.remove_autosave') as mocked_remove, \
            patch('openlp.core.ui.servicemanager.QtWidgets.QMessageBox.question',
                  return_value=QtWidgets.QMessageBox.StandardButton.No):
        assert service_manager.recover_autosave() is False
    mocked_remove.assert_called_once()


def test_recover_autosave_accepted(service_manager, settings, tmp_path):  # noqa: F811
    """Accepting the recovery loads the service and marks it as modified and unsaved"""
    path = tmp_path / 'autosave.oszl'
    write_autosave([{'openlp_core': {'lite-service': True}}], path)
    service_manager.service_path = tmp_path
    service_manager.load_file = MagicMock()
    with patch('openlp.core.ui.servicemanager.get_autosave_path', return_value=path), \
            patch('openlp.core.ui.servicemanager.QtWidgets.QMessageBox.question',
                  return_value=QtWidgets.QMessageBox.StandardButton.Yes), \
            patch.object(service_manager, 'autosave'):
        assert service_manager.recover_autosave() is True
    service_manager.load_file.assert_called_once_with(tmp_path / 'recovered.oszl')
    assert service_manager.is_modified()
    assert service_manager.file_name() is None


def _titles(service_manager):  # noqa: F811
    return [item['service_item'].title for item in service_manager.service_items]


def _add_titled_item(service_manager, title):  # noqa: F811
    service_item = _add_song_service_item(service_manager)
    service_item.title = title
    return service_item


def test_undo_delete_item(service_manager, settings):  # noqa: F811
    """A deleted item comes back, at its place, with Undo"""
    # GIVEN: A service with three items and the second one selected
    for title in ('one', 'two', 'three'):
        _add_titled_item(service_manager, title)
    service_manager.find_service_item = MagicMock(return_value=(1, -1))
    service_manager.repaint_service_list = MagicMock()

    # WHEN: The second item is deleted and the delete is undone
    service_manager.delete_item()
    assert _titles(service_manager) == ['one', 'three']
    assert service_manager.undo_action.isEnabled()
    assert service_manager.undo() is True

    # THEN: The item is back and the change is reported
    assert _titles(service_manager) == ['one', 'two', 'three']
    assert service_manager.is_modified()
    assert not service_manager.undo_action.isEnabled()
    service_manager.main_window.notify.assert_called()


def test_undo_move_item(service_manager, settings):  # noqa: F811
    """Moving an item can be undone"""
    for title in ('one', 'two', 'three'):
        _add_titled_item(service_manager, title)
    service_manager.find_service_item = MagicMock(return_value=(2, -1))
    service_manager.repaint_service_list = MagicMock()

    service_manager.on_service_top()
    assert _titles(service_manager) == ['three', 'one', 'two']
    service_manager.undo()

    assert _titles(service_manager) == ['one', 'two', 'three']


def test_undo_rename_item(service_manager, settings):  # noqa: F811
    """A rename can be undone"""
    service_item = _add_titled_item(service_manager, 'old name')
    service_item.add_capability(ItemCapabilities.CanEditTitle)
    service_manager.find_service_item = MagicMock(return_value=(0, -1))
    service_manager.repaint_service_list = MagicMock()

    with patch('openlp.core.ui.servicemanager.QtWidgets.QInputDialog.getText', return_value=('new name', True)):
        service_manager.on_service_item_rename()
    assert service_item.title == 'new name'
    service_manager.undo()

    assert service_item.title == 'old name'


def test_undo_is_limited_and_empty_undo_does_nothing(service_manager, settings):  # noqa: F811
    """Only the latest changes are kept and undoing with nothing to undo is harmless"""
    assert service_manager.undo() is False
    for i in range(40):
        service_manager.push_undo(str(i))
    assert len(service_manager._undo_stack) == 30


def test_save_keeps_items_with_missing_files_in_the_open_service(service_manager, settings, tmp_path):  # noqa: F811
    """Saving must not delete items whose files are missing from the service that is open"""
    # GIVEN: A service with an item whose only file is missing and one that is fine
    missing_item = _add_titled_item(service_manager, 'missing')
    ok_item = _add_titled_item(service_manager, 'fine')
    missing_item.missing_frames = MagicMock(return_value=True)
    ok_item.missing_frames = MagicMock(return_value=False)
    service_manager.set_file_name(tmp_path / 'service.osz')
    service_manager.get_write_file_list = MagicMock(return_value=([], ['/gone/file.png']))
    service_manager.repaint_service_list = MagicMock()

    # WHEN: The service is saved after confirming the warning
    with patch('openlp.core.ui.servicemanager.QtWidgets.QMessageBox.critical',
               return_value=QtWidgets.QMessageBox.StandardButton.Ok):
        assert service_manager.save_file() is True

    # THEN: Both items are still in the open service, and only the good one was written to the file
    assert _titles(service_manager) == ['missing', 'fine']
    with zipfile.ZipFile(str(tmp_path / 'service.osz')) as zip_file:
        data = json.loads(zip_file.read('service_data.osj'))
    assert [entry['serviceitem']['header']['title'] for entry in data if 'serviceitem' in entry] == ['fine']


def test_delete_several_selected_items_and_undo(service_manager, settings):  # noqa: F811
    """Selected items are deleted together and come back together with one undo"""
    # GIVEN: A painted service list with four items, the first and third selected
    for title in ('one', 'two', 'three', 'four'):
        _add_titled_item(service_manager, title)
    service_manager._repaint_service_list()
    top_level = [service_manager.service_manager_list.topLevelItem(i) for i in range(4)]
    service_manager.service_manager_list.clearSelection()
    top_level[0].setSelected(True)
    top_level[2].setSelected(True)

    # WHEN: Delete is used
    service_manager.delete_item()

    # THEN: Both are gone, and a single undo brings both back
    assert _titles(service_manager) == ['two', 'four']
    service_manager.repaint_service_list = MagicMock()
    service_manager.undo()
    assert _titles(service_manager) == ['one', 'two', 'three', 'four']


def test_service_list_allows_extended_selection(service_manager):  # noqa: F811
    assert service_manager.service_manager_list.selectionMode() == \
        QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection


def test_clean_template_name():
    from openlp.core.ui.servicemanager import clean_template_name
    assert clean_template_name('  Sunday / morning?  ') == 'Sunday morning'
    assert clean_template_name('') == ''


def test_save_and_use_template(service_manager, settings, tmp_path):  # noqa: F811
    """A service saved as a template starts a new, unsaved service with the same items"""
    # GIVEN: A service with two items and a templates folder
    _add_titled_item(service_manager, 'Welcome')
    _add_titled_item(service_manager, 'Blessing')
    service_manager.repaint_service_list = MagicMock()
    with patch.object(type(service_manager), 'templates_path', return_value=tmp_path):
        # WHEN: It is saved as a template, and a new service is created from it
        path = service_manager.save_as_template(name='Sunday morning')
        assert path == tmp_path / 'Sunday morning.oszl'
        assert service_manager.list_templates() == [path]
        service_manager.new_file()
        assert service_manager.service_items == []
        service_manager.process_service_items = MagicMock(
            side_effect=lambda items: [_add_titled_item(service_manager, entry['serviceitem']['header']['title'])
                                       for entry in items if 'serviceitem' in entry])
        assert service_manager.new_from_template(path) is True

    # THEN: The items are back in a new service that has no file yet and needs saving
    assert _titles(service_manager) == ['Welcome', 'Blessing']
    assert service_manager.file_name() is None
    assert service_manager.is_modified()


def test_save_as_template_with_empty_service(service_manager, settings, tmp_path):  # noqa: F811
    with patch.object(type(service_manager), 'templates_path', return_value=tmp_path):
        assert service_manager.save_as_template(name='Empty') is None
    assert not list(tmp_path.iterdir())


def test_templates_menu_lists_templates(service_manager, settings, tmp_path):  # noqa: F811
    (tmp_path / 'B service.oszl').write_bytes(b'')
    (tmp_path / 'a service.oszl').write_bytes(b'')
    with patch.object(type(service_manager), 'templates_path', return_value=tmp_path):
        service_manager.populate_templates_menu()
    texts = [action.text() for action in service_manager.templates_menu.actions() if action.text()]
    assert texts[:2] == ['a service', 'B service']


def test_compute_item_states():
    from openlp.core.ui.servicemanager import compute_item_states
    items = [{'service_item': MagicMock(unique_identifier=uid)} for uid in ('a', 'b', 'c', 'd')]
    assert compute_item_states(items, 'b') == ['done', 'live', 'next', '']
    assert compute_item_states(items, 'd') == ['done', 'done', 'done', 'live']
    assert compute_item_states(items, None) == ['', '', '', '']
    assert compute_item_states(items, 'zzz') == ['', '', '', '']


def test_update_item_states_shows_progress(service_manager, settings, registry):  # noqa: F811
    for title in ('one', 'two', 'three'):
        _add_titled_item(service_manager, title)
    service_manager._repaint_service_list()
    live = MagicMock()
    live.service_item = service_manager.service_items[1]['service_item']
    service_manager._live_controller = live

    service_manager.update_item_states()

    from openlp.core.ui.servicemanager import ITEM_STATE_ROLE
    states = [service_manager.service_manager_list.topLevelItem(i).data(0, ITEM_STATE_ROLE) for i in range(3)]
    assert states == ['done', 'live', 'next']
    assert service_manager.progress_label.text() == 'Item 2 of 3 · Untimed items: 3'
    assert not service_manager.progress_label.isHidden()
