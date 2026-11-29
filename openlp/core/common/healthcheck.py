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
The :mod:`~openlp.core.common.healthcheck` module checks, at start up, the things that most often go wrong before a
service: the data folder cannot be written to, or there is no second screen for the projector.

Problems are reported to the operator without blocking OpenLP.
"""
import logging
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from openlp.core.common.i18n import translate

log = logging.getLogger(__name__)


@dataclass
class HealthIssue:
    """
    A problem found at start up.

    :param str key: What the problem is about ('data_path', 'screens')
    :param str message: What to tell the user
    """
    key: str
    message: str


def check_data_path(data_path):
    """
    Check that OpenLP can write to its data folder (songs, services, settings backups).
    """
    try:
        path = Path(data_path)
        path.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(prefix='.openlp-write-test-', dir=str(path))
        os.close(handle)
        os.unlink(name)
        return None
    except OSError as error:
        log.warning('The data folder %s cannot be written to: %s', data_path, error)
        return HealthIssue('data_path', translate('OpenLP.HealthCheck',
                                                  'OpenLP cannot save in its data folder ({path}). Songs and settings '
                                                  'changes may be lost.').format(path=data_path))


def check_screens(screens):
    """
    Check that there is a screen for the projection other than the operator's screen.
    """
    try:
        count = len(screens)
    except TypeError:
        return None
    if count == 0:
        return HealthIssue('screens', translate('OpenLP.HealthCheck', 'No screen was found.'))
    if count == 1:
        return HealthIssue('screens', translate('OpenLP.HealthCheck',
                                                'Only one screen found: the projection will cover this screen. '
                                                'Connect the projector, then choose it in Settings > Screens.'))
    return None


def run_health_checks(data_path, screens):
    """
    Run all the start up checks.

    :return list[HealthIssue]: The problems found, most important first
    """
    issues = [check_data_path(data_path), check_screens(screens)]
    return [issue for issue in issues if issue is not None]
