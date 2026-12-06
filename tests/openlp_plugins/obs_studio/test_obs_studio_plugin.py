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
Package to test the openlp.plugins.obs_studio.obs_studio_plugin package.
"""
from unittest.mock import MagicMock, patch

import pytest

from openlp.core.common.registry import Registry
from openlp.core.common.settings import Settings
from openlp.core.state import State
from openlp.core.ui.icons import UiIcons
from openlp.plugins.obs_studio.obs_studio_plugin import ObsStudioPlugin


@pytest.fixture
def plugin(qapp, settings: Settings, state: State, registry: Registry):
    """
    Fixture to provide a ObsStudioPlugin instance whose link to OBS is a mock
    """
    with patch('openlp.plugins.obs_studio.obs_studio_plugin.ObsLink') as MockLink:
        plugin_instance = ObsStudioPlugin()
        plugin_instance.link = MockLink.return_value
    return plugin_instance


def test_class_init_defaults(plugin: ObsStudioPlugin):
    """
    Test that the plugin class is instantiated with the correct defaults
    """
    assert plugin.icon == UiIcons().obs_studio, "Init icon set to obs_studio icon"
    assert plugin.weight == -2, "Init weight set to -2"
    assert State().is_module_active('obs_studio') is True, "Init State() is active"
    assert Registry().get('obs_link') is not None


def test_initialise_connects_when_active(plugin: ObsStudioPlugin, settings: Settings):
    """The connection starts with the saved settings and the saved (or default) rules"""
    settings.setValue('obs_studio/host', '192.168.1.5')
    settings.setValue('obs_studio/port', 4456)
    plugin.is_active = MagicMock(return_value=True)

    plugin.initialise()

    host, port, password, rules = plugin.link.configure.call_args.args
    assert (host, port, password) == ('192.168.1.5', 4456, '')
    assert rules and not any(rule.enabled for rule in rules)
    plugin.link.start.assert_called_once_with()


def test_initialise_does_not_connect_when_inactive(plugin: ObsStudioPlugin):
    plugin.is_active = MagicMock(return_value=False)
    plugin.initialise()
    plugin.link.start.assert_not_called()


def test_finalise_closes_the_connection(plugin: ObsStudioPlugin):
    plugin.finalise()
    plugin.link.stop.assert_called_once_with()


def test_about(plugin: ObsStudioPlugin):
    assert 'OBS Studio' in plugin.about() and 'rules' in plugin.about()
