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
