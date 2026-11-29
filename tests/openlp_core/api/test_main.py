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

from openlp.core.api.main import get_mime_type


def test_get_mime_type():
    assert get_mime_type('index.html') == 'text/html'
    assert get_mime_type('stage.js') == 'application/javascript'
    assert get_mime_type('stage.css') == 'text/css'


def test_bundled_remote_pages():
    """Both views and their assets are available without a downloaded web remote."""
    from openlp.core.api import app

    with app.test_client() as client:
        operator = client.get('/boosted')
        stage = client.get('/boosted/stage')

        assert operator.status_code == stage.status_code == 200
        assert b'id="display-controls"' in operator.data
        assert b'href="/boosted/stage"' in operator.data
        assert b'id="clock"' in stage.data
        assert b'id="display-controls"' not in stage.data
        assert client.get('/boosted/assets/remote.css').status_code == 200
        assert client.get('/boosted/assets/remote.js').status_code == 200
        assert client.get('/boosted/assets/missing.js').status_code == 404


def test_bundled_stage_uses_browser_language():
    from openlp.core.api import app

    with app.test_client() as client:
        stage = client.get('/boosted/stage', headers={'Accept-Language': 'es-AR,es;q=0.9,en;q=0.7'})

    assert b'<html lang="es">' in stage.data
    assert b'<h1>Escenario</h1>' in stage.data
    assert 'Accept-Language' in stage.vary
