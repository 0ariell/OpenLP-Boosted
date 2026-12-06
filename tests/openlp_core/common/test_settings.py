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
Package to test the openlp.core.lib.settings package.
"""
import pytest
import shutil
import tempfile
from pathlib import Path
from unittest.mock import call, patch

from PySide6 import QtCore

from openlp.core.common import settings as modsettings
from openlp.core.common.platform import is_macosx
from openlp.core.common.settings import Settings, media_players_conv, upgrade_dark_theme_to_ui_theme, \
    check_for_variant_migration, convert_pickled_variants
from openlp.core.common.enum import PluginStatus
from openlp.core.ui.style import UiThemes

from tests.utils.constants import RESOURCE_PATH


def test_media_players_conv():
    """Test the media players conversion function"""
    # GIVEN: A list of media players
    media_players = 'phonon,webkit,vlc'

    # WHEN: The media converter function is called
    result = media_players_conv(media_players)

    # THEN: The list should have been converted correctly
    assert result == 'system,webkit,vlc'


def test_default_value(settings):
    """Test reading a setting that doesn't exist yet"""
    # GIVEN: A setting that doesn't exist yet

    # WHEN reading a setting for the first time
    default_value = Settings().value('core/has run wizard')

    # THEN the default value is returned
    assert default_value is False, 'The default value should be False'


def test_save_new_value(settings):
    """Test saving a new setting"""
    # GIVEN: A setting that hasn't been saved yet
    # WHEN a new value is saved into config
    Settings().setValue('core/has run wizard', True)

    # THEN the new value is returned when re-read
    assert Settings().value('core/has run wizard') is True, 'The saved value should have been returned'


def test_set_up_default_values():
    """Test that the default values are updated"""
    # GIVEN: A Settings object with defaults
    # WHEN: set_up_default_values() is called
    Settings.set_up_default_values()

    # THEN: The default values should have been added to the dictionary
    assert 'advanced/default service name' in Settings.__default_settings__


def test_get_default_value():
    """Test that the default value for a setting is returned"""
    # GIVEN: A Settings class with a default value
    Settings.__default_settings__['test/moo'] = 'baa'

    # WHEN: get_default_value() is called
    result = Settings().get_default_value('test/moo')

    # THEN: The correct default value should be returned
    assert result == 'baa'


def test_get_default_value_with_group():
    """Test that the default value for a setting is returned"""
    # GIVEN: A Settings class with a default value
    Settings.__default_settings__['test/moo'] = 'baa'

    # WHEN: get_default_value() is called
    settings = Settings()
    settings.beginGroup('test')
    result = settings.get_default_value('moo')

    # THEN: The correct default value should be returned
    assert result == 'baa'


def test_settings_override():
    """Test the Settings creation and its override usage"""
    # GIVEN: an override for the settings
    screen_settings = {
        'test/extend': 'very wide',
    }
    Settings().extend_default_settings(screen_settings)

    # WHEN reading a setting for the first time
    extend = Settings().value('test/extend')

    # THEN the default value is returned
    assert extend == 'very wide', 'The default value of "very wide" should be returned'


def test_save_existing_setting():
    """Test that saving an existing setting returns the new value"""
    # GIVEN: An existing setting
    Settings().extend_default_settings({'test/existing value': None})
    Settings().setValue('test/existing value', 'old value')

    # WHEN a new value is saved into config
    Settings().setValue('test/existing value', 'new value')

    # THEN the new value is returned when re-read
    assert Settings().value('test/existing value') == 'new value', 'The saved value should be returned'


def test_settings_override_with_group():
    """Test the Settings creation and its override usage - with groups"""
    # GIVEN: an override for the settings
    screen_settings = {
        'test/extend': 'very wide',
    }
    Settings.extend_default_settings(screen_settings)

    # WHEN reading a setting for the first time
    settings = Settings()
    extend = settings.value('test/extend')

    # THEN the default value is returned
    assert 'very wide' == extend, 'The default value defined should be returned'

    # WHEN a new value is saved into config
    Settings().setValue('test/extend', 'very short')

    # THEN the new value is returned when re-read
    assert 'very short' == Settings().value('test/extend'), 'The saved value should be returned'


def test_settings_nonexisting():
    """Test the Settings on query for non-existing value"""
    # GIVEN: A new Settings setup
    with pytest.raises(KeyError) as cm:
        # WHEN reading a setting that doesn't exist
        Settings().value('core/does not exists')

    # THEN: An exception with the non-existing key should be thrown
    assert str(cm.value) != KeyError("'core/does not exists'", 'We should get an exception')


def test_extend_default_settings():
    """Test that the extend_default_settings method extends the default settings"""
    # GIVEN: A patched __default_settings__ dictionary
    with patch.dict(Settings.__default_settings__,
                    {'test/setting 1': 1, 'test/setting 2': 2, 'test/setting 3': 3}, True):

        # WHEN: Calling extend_default_settings
        Settings.extend_default_settings({'test/setting 3': 4, 'test/extended 1': 1, 'test/extended 2': 2})

        # THEN: The _default_settings__ dictionary_ should have the new keys
        assert Settings.__default_settings__ == {'test/setting 1': 1, 'test/setting 2': 2, 'test/setting 3': 4,
                                                 'test/extended 1': 1, 'test/extended 2': 2}


@patch('openlp.core.common.settings.QtCore.QSettings.contains')
@patch('openlp.core.common.settings.QtCore.QSettings.value')
@patch('openlp.core.common.settings.QtCore.QSettings.setValue')
@patch('openlp.core.common.settings.QtCore.QSettings.remove')
def test_upgrade_single_setting(mocked_remove, mocked_setValue, mocked_value, mocked_contains):
    """Test that the upgrade mechanism for settings works correctly for single value upgrades"""
    # GIVEN: A settings object with an upgrade step to take (99, so that we don't interfere with real ones)
    local_settings = Settings()
    local_settings.__setting_upgrade_99__ = [
        ('single/value', 'single/new value', [(str, '')])
    ]
    modsettings.__version__ = 99
    mocked_value.side_effect = [98, 10]
    mocked_contains.return_value = True

    # WHEN: upgrade_settings() is called
    local_settings.upgrade_settings()

    # THEN: The correct calls should have been made with the correct values
    assert mocked_value.call_count == 2, 'Settings().value() should have been called twice'
    assert mocked_value.call_args_list == [call('settings/version', 0), call('single/value')]
    assert mocked_setValue.call_count == 2, 'Settings().setValue() should have been called twice'
    assert mocked_setValue.call_args_list == [call('single/new value', '10'), call('settings/version', 99)]
    mocked_contains.assert_called_once_with('single/value')
    mocked_remove.assert_called_once_with('single/value')


@patch('openlp.core.common.settings.QtCore.QSettings.contains')
@patch('openlp.core.common.settings.QtCore.QSettings.value')
@patch('openlp.core.common.settings.QtCore.QSettings.setValue')
@patch('openlp.core.common.settings.QtCore.QSettings.remove')
def test_upgrade_setting_value(mocked_remove, mocked_setValue, mocked_value, mocked_contains):
    """Test that the upgrade mechanism for settings correctly uses the new value when it's not a function"""
    # GIVEN: A settings object with an upgrade step to take (99, so that we don't interfere with real ones)
    local_settings = Settings()
    local_settings.__setting_upgrade_99__ = [
        ('values/old value', 'values/new value', [(True, 1)])
    ]
    modsettings.__version__ = 99
    mocked_value.side_effect = [98, 1]
    mocked_contains.return_value = True

    # WHEN: upgrade_settings() is called
    local_settings.upgrade_settings()

    # THEN: The correct calls should have been made with the correct values
    assert mocked_value.call_count == 2, 'Settings().value() should have been called twice'
    assert mocked_value.call_args_list == [call('settings/version', 0), call('values/old value')]
    assert mocked_setValue.call_count == 2, 'Settings().setValue() should have been called twice'
    assert mocked_setValue.call_args_list == [call('values/new value', True), call('settings/version', 99)]
    mocked_contains.assert_called_once_with('values/old value')
    mocked_remove.assert_called_once_with('values/old value')


@patch('openlp.core.common.settings.QtCore.QSettings.contains')
@patch('openlp.core.common.settings.QtCore.QSettings.value')
@patch('openlp.core.common.settings.QtCore.QSettings.setValue')
@patch('openlp.core.common.settings.QtCore.QSettings.remove')
def test_upgrade_multiple_one_invalid(mocked_remove, mocked_setValue, mocked_value, mocked_contains):
    """Test that the upgrade mechanism for settings works correctly for multiple values where one is invalid"""
    # GIVEN: A settings object with an upgrade step to take
    local_settings = Settings()
    local_settings.__setting_upgrade_99__ = [
        (['multiple/value 1', 'multiple/value 2'], 'single/new value', [])
    ]
    modsettings.__version__ = 99
    mocked_value.side_effect = [98, 10]
    mocked_contains.side_effect = [True, False]

    # WHEN: upgrade_settings() is called
    local_settings.upgrade_settings()

    # THEN: The correct calls should have been made with the correct values
    mocked_value.assert_called_once_with('settings/version', 0)
    mocked_setValue.assert_called_once_with('settings/version', 99)
    assert mocked_contains.call_args_list == [call('multiple/value 1'), call('multiple/value 2')]


def test_from_future(settings):
    """Test the Settings.from_future() method"""
    # GIVEN: A Settings object
    settings.setValue('settings/version', 100)

    # WHEN: from_future() is called
    result = settings.from_future()

    # THEN: The result should be true
    assert result is True, 'The settings should be detected as a newer version'


def test_version_mismatched():
    """Test the Settings.version_mismatched() method"""
    # GIVEN: A Settings object
    local_settings = Settings()

    # WHEN: version_mismatched() is run
    result = local_settings.version_mismatched()

    # THEN: The result should be True
    assert result is True, 'The settings should be upgradeable'


def test_convert_value_setting_none_str():
    """Test the Settings._convert_value() method when a setting is None and the default value is a string"""
    # GIVEN: A settings object
    # WHEN: _convert_value() is run
    result = Settings()._convert_value(None, 'string')

    # THEN: The result should be an empty string
    assert result == '', 'The result should be an empty string'


def test_convert_value_setting_none_list():
    """Test the Settings._convert_value() method when a setting is None and the default value is a list"""
    # GIVEN: A settings object
    # WHEN: _convert_value() is run
    result = Settings()._convert_value(None, [None])

    # THEN: The result should be an empty list
    assert result == [], 'The result should be an empty list'


def test_convert_value_setting_utf8_json():
    """Test the Settings._convert_value() method when a setting is utf8-encoded JSON"""
    # GIVEN: A settings object
    # WHEN: _convert_value() is run
    result = Settings()._convert_value('{"key": "value"}'.encode('utf8'), None)

    # THEN: The result should be a Path object
    assert isinstance(result, dict), 'The result should be a dictionary'


def test_convert_value_setting_json_Path():
    """Test the Settings._convert_value() method when a setting is JSON and represents a Path object"""
    # GIVEN: A settings object
    # WHEN: _convert_value() is run
    result = Settings()._convert_value(
        '{"parts": ["openlp", "core"], "json_meta": {"class": "Path", "version": 1}}', None)

    # THEN: The result should be a Path object
    assert isinstance(result, Path), 'The result should be a Path object'


def test_convert_value_setting_bool_str():
    """Test the Settings._convert_value() method when a setting is supposed to be a boolean"""
    # GIVEN: A settings object
    # WHEN: _convert_value() is run
    result = Settings()._convert_value('false', True)

    # THEN: The result should be False
    assert result is False, 'The result should be False'


def test_upgrade_dark_theme_to_ui_theme_true():
    """Test that the upgrade_dark_theme_to_ui_theme function returns UiTheme.QDarkStyle for True"""
    # GIVEN: The upgrade_dark_theme_to_ui_theme function
    # WHEN: upgrade_dark_theme_to_ui_theme is called with True
    result = upgrade_dark_theme_to_ui_theme(True)

    # THEN: UiTheme.QDarkStyle should be returned
    assert result == UiThemes.QDarkStyle


def test_upgrade_dark_theme_to_ui_theme_false():
    """Test that the upgrade_dark_theme_to_ui_theme function returns UiTheme.BoostedAutomatic for False"""
    # GIVEN: The upgrade_dark_theme_to_ui_theme function
    # WHEN: upgrade_dark_theme_to_ui_theme is called with False
    result = upgrade_dark_theme_to_ui_theme(False)

    # THEN: UiTheme.BoostedAutomatic should be returned
    assert result == UiThemes.BoostedAutomatic


def test_settings_pyqt5_pyside6_migration_ini():
    """Test that an ini file created by PyQt5 can be read by PySide6"""
    # WHEN: The system is using ini configuration
    # GIVEN: an ini file created by PyQt5 loaded by PySide6 (which is used now)
    with tempfile.TemporaryDirectory() as tmpdirname:
        tmp_ini_file_path = tmpdirname + '/OpenLP-3-1-3.ini'
        shutil.copyfile(str(RESOURCE_PATH / 'settings' / 'OpenLP-3-1-3.ini'), tmp_ini_file_path)

        settings = Settings(tmp_ini_file_path, QtCore.QSettings.IniFormat)
        settings = check_for_variant_migration(settings)

        # THEN: The migration of Variant based entries should be converted correctly (mostly enums)
        value = settings.value('custom/status')
        assert value == PluginStatus.Active


@pytest.mark.skipif(not is_macosx(), reason='This test only works on macOs')
def test_settings_pyqt5_pyside6_migration_plist():
    """Test that an plist file created by PyQt5 can be read by PySide6"""
    # WHEN: The system is mac and therefore using plist format as the native format
    # GIVEN: an plist file created by PyQt5 loaded by PySide6 (which is used now)
    with tempfile.TemporaryDirectory() as tmpdirname:
        tmp_plist_file_path = tmpdirname + '/org.openlp.OpenLP-3-1-3.plist'
        shutil.copyfile(str(RESOURCE_PATH / 'settings' / 'org.openlp.OpenLP-3-1-3.plist'), tmp_plist_file_path)

        settings = Settings(tmp_plist_file_path, QtCore.QSettings.NativeFormat)
        settings = check_for_variant_migration(settings)

        # THEN: The migration of Variant based entries should be converted correctly (mostly enums)
        value = settings.value('custom/status')
        assert value == PluginStatus.Active


def test_settings_pyqt5_pyside6_migration_ini_missing():
    """Test that the ini migration can handle that there is no existing file"""
    # WHEN: The system is using ini configuration but no ini file already exists
    # GIVEN: an settings instance
    tmp_ini_file_path = str(RESOURCE_PATH / 'settings' / 'files-does-not-exists.ini')
    settings = Settings(tmp_ini_file_path, QtCore.QSettings.IniFormat)
    ret_settings = check_for_variant_migration(settings)

    # THEN: The returned settings object should be the same as the original
    assert settings == ret_settings


def test_settings_enum_round_trip(settings):
    """Enums are stored as plain values and rebuilt when read back"""
    # WHEN: A (non-int) enum is stored and read back through a new Settings object
    settings.setValue('advanced/ui_theme_name', UiThemes.BoostedLight)
    settings.sync()
    raw = QtCore.QSettings(settings.fileName(), QtCore.QSettings.Format.IniFormat)
    stored = raw.value('advanced/ui_theme_name')

    # THEN: The file holds the plain string and the value comes back as the enum
    assert stored == 'light:boosted'
    assert settings.value('advanced/ui_theme_name') is UiThemes.BoostedLight


def test_settings_unreadable_value_falls_back_to_default(settings):
    """A value that cannot be converted must not crash OpenLP, the default is used instead"""
    # GIVEN: A setting holding a value that cannot be converted to the type of the default
    settings.setValue('core/loop delay', 'not a number')

    # WHEN: The value is read
    value = settings.value('core/loop delay')

    # THEN: The default value is returned
    assert value == settings.get_default_value('core/loop delay')


def test_convert_pickled_variants_pyside6(tmp_path):
    """Enums pickled by PySide6 are converted to plain values and a backup is made"""
    # GIVEN: An ini file with an enum pickled by PySide6
    ini_file = tmp_path / 'OpenLP.ini'
    ini_file.write_text(
        '[advanced]\nui_theme_name=@Variant(\\0\\0\\0\\x7f\\0\\0\\0\\x18PySide::PyObjectWrapper\\0\\0\\0\\0\\x43'
        '\\x80\\x4'
        '\\x95\\x38\\0\\0\\0\\0\\0\\0\\0\\x8c\\x14openlp.core.ui.style\\x94\\x8c\\bUiThemes\\x94\\x93\\x94\\x8c\\f'
        'dark:boosted\\x94\\x85\\x94R\\x94.)\n[core]\nloop%20delay=5\n', encoding='utf-8')

    # WHEN: The file is converted
    converted = convert_pickled_variants(ini_file)

    # THEN: The entry is a plain value, other entries are untouched and the original is kept
    assert converted == 1
    content = ini_file.read_text(encoding='utf-8')
    assert 'ui_theme_name=dark:boosted' in content
    assert 'loop%20delay=5' in content
    assert (tmp_path / 'OpenLP.ini.bak').exists()


def test_convert_pickled_variants_refuses_other_classes(tmp_path):
    """Only OpenLP enums are ever unpickled"""
    # GIVEN: An ini file with a pickled object of another kind
    import collections
    import pickle
    payload = ''.join('\\x{:x}'.format(b) for b in pickle.dumps(collections.OrderedDict()))
    ini_file = tmp_path / 'OpenLP.ini'
    ini_file.write_text('[x]\nkey=@Variant(\\0\\0\\0\\x7f\\0\\0\\0\\tPyObject\\0\\0\\0\\0A{})\n'.format(payload))

    # WHEN: The file is converted
    converted = convert_pickled_variants(ini_file)

    # THEN: Nothing is converted
    assert converted == 0


def test_default_shortcuts_are_valid_key_sequences(settings):
    """Shortcuts combining a modifier with a key must be real sequences ("Shift+Return", not "Shift+$")"""
    # GIVEN: The default shortcuts (settings fixture initialises them)
    expected = {
        'shortcuts/listViewSongsLiveItem': 'Shift+Return',
        'shortcuts/aboutItem': 'Ctrl+F1',
        'shortcuts/settingsPluginListItem': 'Alt+F7',
        'shortcuts/quickSearchItem': 'Ctrl+K',
    }

    # THEN: They read back as the expected key sequences
    for key, text in expected.items():
        sequences = [sequence.toString() for sequence in settings.value(key)]
        assert text in sequences, key


def test_presentations_check_state_settings_round_trip(settings):
    """Check state settings are stored as plain values and still compare equal to the Qt enum"""
    settings.setValue('presentations/override app', QtCore.Qt.CheckState.Checked)
    settings.sync()
    assert settings.value('presentations/override app') == QtCore.Qt.CheckState.Checked


def test_escape_blanks_the_screen_by_default(settings):
    """Escape must black out the screen and never show the desktop"""
    blank = [sequence.toString() for sequence in settings.value('shortcuts/blankScreen')]
    desktop = [sequence.toString() for sequence in settings.value('shortcuts/desktopScreen')]
    assert 'Esc' in blank
    assert 'Esc' not in desktop


def test_every_shortcut_action_has_a_default(settings):
    """
    Every action created with ``can_shortcuts=True`` needs a 'shortcuts/<name>' default, otherwise OpenLP crashes when
    the action is created. Scan the sources for literal action names.
    """
    import re
    from openlp.core.common.applocation import AppLocation
    source_root = AppLocation.get_directory(AppLocation.AppDir)
    call = re.compile(r"(?:create_action|add_toolbar_action)\(\s*(?:[\w.]+,\s*)?'(\w+)'(?!\s*\+)(.*?)\)\s*$",
                      re.S | re.M)
    missing = []
    for path in source_root.rglob('*.py'):
        text = path.read_text(encoding='utf-8')
        for match in call.finditer(text):
            name, rest = match.group(1), match.group(2)
            if 'can_shortcuts=True' in rest.split('\n\n')[0]:
                if 'shortcuts/' + name not in settings.__default_settings__:
                    missing.append('{path}: {name}'.format(path=path.name, name=name))
    assert not missing, missing


def test_adopt_boosted_interface_moves_old_settings_once(settings):
    """
    Settings from a plain OpenLP get the Boosted look and layout once; a later choice of the operator is kept
    """
    # GIVEN the look and the window layout of a plain OpenLP
    settings.setValue('advanced/ui_theme_name', UiThemes.DefaultDark)
    settings.setValue('user interface/main window state', QtCore.QByteArray(b'old'))
    settings.remove('boosted/interface adopted')

    # WHEN the settings are adopted
    settings.adopt_boosted_interface()

    # THEN the Boosted look is used and the old layout is forgotten
    assert settings.value('advanced/ui_theme_name') == UiThemes.BoostedAutomatic
    assert not settings.contains('user interface/main window state')
    # AND when the operator goes back to the old look, it is not changed again
    settings.setValue('advanced/ui_theme_name', UiThemes.DefaultLight)
    settings.adopt_boosted_interface()
    assert settings.value('advanced/ui_theme_name') == UiThemes.DefaultLight


def test_adopt_boosted_interface_keeps_a_boosted_choice(settings):
    """
    A Boosted variant already chosen (e.g. light) is not replaced
    """
    settings.setValue('advanced/ui_theme_name', UiThemes.BoostedLight)
    settings.setValue('user interface/main window state', QtCore.QByteArray(b'mine'))
    settings.remove('boosted/interface adopted')

    settings.adopt_boosted_interface()

    assert settings.value('advanced/ui_theme_name') == UiThemes.BoostedLight
    assert settings.contains('user interface/main window state')
