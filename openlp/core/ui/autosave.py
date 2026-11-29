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
The :mod:`~openlp.core.ui.autosave` module keeps a recovery copy of the service being edited.

The copy is a *lite* service file (the service items without the media files), so writing it is quick enough to do every
couple of minutes while the service is being edited. If OpenLP does not close properly, the copy is offered back on
the next start.
"""
import json
import logging
import os
import zipfile
from pathlib import Path

from openlp.core.common.applocation import AppLocation
from openlp.core.common.json import OpenLPJSONEncoder

log = logging.getLogger(__name__)

AUTOSAVE_FILE_NAME = 'autosave.oszl'


def get_autosave_path() -> Path:
    """
    The path of the recovery copy
    """
    return AppLocation.get_section_data_path('recovery') / AUTOSAVE_FILE_NAME


def write_autosave(service: list, path: Path = None) -> Path:
    """
    Write the recovery copy of a service.

    The file is written next to its destination and moved into place, so a crash while writing never destroys the
    previous recovery copy.

    :param list service: The service as built for a lite service file (``openlp_core`` entry first)
    :param Path | None path: Where to write it, defaults to :func:`get_autosave_path`
    :return: The path written
    """
    path = path or get_autosave_path()
    partial_path = path.with_name(path.name + '.part')
    content = json.dumps(service, cls=OpenLPJSONEncoder)
    try:
        with zipfile.ZipFile(str(partial_path), 'w', zipfile.ZIP_DEFLATED) as zip_file:
            zip_file.writestr('service_data.osj', content)
        os.replace(str(partial_path), str(path))
    finally:
        if partial_path.exists():
            partial_path.unlink()
    return path


def has_autosave(path: Path = None) -> bool:
    """
    Is there a recovery copy?
    """
    return (path or get_autosave_path()).exists()


def remove_autosave(path: Path = None) -> None:
    """
    Remove the recovery copy, if any. Never raises: a leftover file only means an extra question at the next start.
    """
    try:
        (path or get_autosave_path()).unlink(missing_ok=True)
    except OSError:
        log.exception('Could not remove the service recovery file')
