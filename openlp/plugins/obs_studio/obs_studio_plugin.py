##########################################################################
# OpenLP - Open Source Lyrics Projection                                 #
# ---------------------------------------------------------------------- #
# Copyright (c) 2025 OpenLP Developers                                   #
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
The :mod:`~openlp.plugins.obs_studio.obs_studio_plugin` module contains
the Plugin class for the OBS Studio plugin.
"""
import logging

from openlp.core.common.i18n import translate
from openlp.core.common.registry import Registry
from openlp.core.lib.plugin import Plugin, StringContent
from openlp.core.state import State
from openlp.core.ui.icons import UiIcons
from openlp.plugins.obs_studio.lib.link import ObsLink
from openlp.plugins.obs_studio.lib.obs_studio_tab import ObsStudioTab, load_rules

log = logging.getLogger(__name__)


class ObsStudioPlugin(Plugin):
    """
    This plugin enables the user to control scenes in OBS Studio.
    """
    log.info('OBS Studio Plugin loaded')

    def __init__(self):
        """
        Create and set up the OBS Studio plugin.
        """
        super().__init__('obs_studio', settings_tab_class=ObsStudioTab)
        self.icon = UiIcons().obs_studio
        self.icon_path = self.icon
        self.weight = -2
        State().add_service('obs_studio', self.weight, is_plugin=True)
        State().update_pre_conditions('obs_studio', self.check_pre_conditions())
        # The connection to OBS and the rules; the settings page talks to it through the Registry
        self.link = ObsLink()
        Registry().register('obs_link', self.link)

    def initialise(self):
        """
        Initialise the plugin: connect to OBS (and keep the connection) when the plugin is on.
        """
        log.info('OBS Studio Plugin Initialising')
        super().initialise()
        self.link.configure(self.settings.value('obs_studio/host'), int(self.settings.value('obs_studio/port')),
                            self.settings.value('obs_studio/password'), load_rules(self.settings))
        if self.is_active():
            self.link.start()

    def set_plugin_text_strings(self):
        """
        Called to define all translatable texts of the plugin
        """
        # Name PluginList
        self.text_strings[StringContent.Name] = {
            'singular': translate('ObsStudioPlugin', 'OBS Studio',
                                  'name singular'),
            'plural': translate('ObsStudioPlugin', 'OBS Studio',
                                'name plural')
        }
        # Name for MediaDockManager, SettingsManager
        self.text_strings[StringContent.VisibleName] = {
            'title': translate('ObsStudioPlugin', 'OBS Studio',
                               'container title')
        }
        # Middle Header Bar
        tooltips = {
            'load': '',
            'import': '',
            'new': '',
            'edit': '',
            'delete': '',
            'preview': '',
            'live': '',
            'service': '',
        }
        self.set_plugin_ui_text_strings(tooltips)

    @staticmethod
    def about():
        """
        Provides information for the plugin manager to display.

        :return: A translatable string with some basic information about the
        OBS Studio plugin
        """
        return translate('ObsStudioPlugin', '<strong>OBS Studio Plugin</strong><br/>Connects OpenLP to OBS Studio '
                         '(28 or newer, with its WebSocket server on). When something goes live in OpenLP, OBS '
                         'changes scene, shows the verse or the lyrics big, and goes back after the time you choose, '
                         'following the rules you set.')

    def finalise(self):
        """
        Tidy up on exit.
        """
        log.info('OBS Studio Plugin Finalising')
        self.link.stop()
        super().finalise()
