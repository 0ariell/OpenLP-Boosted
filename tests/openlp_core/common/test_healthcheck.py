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
Package to test the :mod:`~openlp.core.common.healthcheck` module.
"""
from unittest.mock import MagicMock, patch

from openlp.core.common.healthcheck import check_data_path, check_screens, run_health_checks


def _screens(count):
    screens = MagicMock()
    screens.__len__.return_value = count
    return screens


def test_check_data_path_writable(tmp_path):
    assert check_data_path(tmp_path / 'data') is None
    assert not [p for p in (tmp_path / 'data').iterdir()]


def test_check_data_path_not_writable(tmp_path):
    with patch('openlp.core.common.healthcheck.tempfile.mkstemp', side_effect=PermissionError('read only')):
        issue = check_data_path(tmp_path)
    assert issue.key == 'data_path'
    assert str(tmp_path) in issue.message


def test_check_screens():
    assert check_screens(_screens(2)) is None
    assert check_screens(_screens(1)).key == 'screens'
    assert check_screens(_screens(0)).key == 'screens'


def test_run_health_checks_orders_issues(tmp_path):
    with patch('openlp.core.common.healthcheck.tempfile.mkstemp', side_effect=OSError('nope')):
        issues = run_health_checks(tmp_path, _screens(1))
    assert [issue.key for issue in issues] == ['data_path', 'screens']
    assert run_health_checks(tmp_path, _screens(3)) == []
