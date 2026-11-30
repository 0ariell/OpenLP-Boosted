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
Main API views for OpenLP.
"""

import os
from pathlib import Path

from flask import Blueprint, render_template, request, send_from_directory
from openlp.core.common.applocation import AppLocation
from openlp.core.common.mime import get_mime_type

main_views = Blueprint('main', __name__, template_folder='templates')


BOOSTED_SPANISH = {
    'Stage': 'Escenario',
    'Mobile Control': 'Control móvil',
    'Local time': 'Hora local',
    'Connecting…': 'Conectando…',
    'Projection': 'Proyección',
    'Show': 'Mostrar',
    'Black': 'Negro',
    'Theme': 'Tema',
    'Desktop': 'Escritorio',
    'Unlock controls': 'Habilitar controles',
    'Username': 'Usuario',
    'Password': 'Contraseña',
    'Sign in': 'Iniciar sesión',
    'Current slide': 'Diapositiva actual',
    'Waiting for OpenLP…': 'Esperando a OpenLP…',
    'Previous slide': 'Diapositiva anterior',
    'Next slide': 'Diapositiva siguiente',
    'Up next': 'A continuación',
    'Notes': 'Notas',
    'Service': 'Servicio',
    'The service is empty.': 'El servicio está vacío.',
    'Open stage view': 'Abrir vista de escenario',
    'Slide without text': 'Diapositiva sin texto',
    'Nothing on air.': 'No hay nada en vivo.',
    'Connected': 'Conectado',
    'Disconnected · content may be out of date': 'Sin conexión · el contenido puede estar desactualizado',
    'Invalid username or password.': 'Usuario o contraseña incorrectos.',
    'Sign in again to unlock controls.': 'Volvé a iniciar sesión para habilitar los controles.',
    'Could not confirm the command. Check the live view before trying again.':
        'No se pudo confirmar el comando. Comprobá la vista en vivo antes de volver a intentarlo.',
}


@main_views.route('/boosted', defaults={'stage': False})
@main_views.route('/boosted/stage', defaults={'stage': True})
def boosted_view(stage):
    """Serve the bundled operator and stage views."""
    language = request.accept_languages.best_match(('en', 'es'), default='en')
    strings = BOOSTED_SPANISH if language == 'es' else {}
    response = render_template('boosted.html', stage=stage, lang=language, strings=strings)
    return response, {'Vary': 'Accept-Language'}


@main_views.route('/boosted/assets/<filename>')
def boosted_asset(filename):
    """Serve bundled assets independently of the downloaded remote."""
    return send_from_directory(Path(__file__).parent / 'boosted_assets', filename)

# The Boosted remote and stage view ship with OpenLP, so they work offline and always match this version's API
BOOSTED_PATH = Path(__file__).parent / 'boosted'


@main_views.route('/boosted/')
@main_views.route('/boosted/remote')
def boosted_remote():
    """
    Serve the built in remote control (for a phone or tablet).
    """
    return send_from_directory(str(BOOSTED_PATH), 'remote.html', mimetype='text/html')


@main_views.route('/boosted/stage')
def boosted_stage():
    """
    Serve the built in stage view: current slide, next slide, clock.
    """
    return send_from_directory(str(BOOSTED_PATH), 'stage.html', mimetype='text/html')


@main_views.route('/', defaults={'path': ''})
@main_views.route('/<path>')
def index(path):
    """
    Serve the main index file or other files from the remotes directory.

    :param path: The path to the file.
    :type path: Path
    :return: The requested file or index.html.
    :rtype: flask.Response
    """
    directory = AppLocation.get_section_data_path('remotes')
    if os.path.isfile(directory / path):
        return send_from_directory(str(directory),
                                   path, mimetype=get_mime_type(path))
    return send_from_directory(str(directory),
                               'index.html', mimetype='text/html')


@main_views.route('/assets/<path:path>')
def assets(path):
    """
    Serve assets.

    :param path: The path to the asset file.
    :type path: str
    :return: The asset file.
    :rtype: flask.Response
    """
    directory = AppLocation.get_section_data_path('remotes')
    return send_from_directory(str(directory / 'assets'),
                               path, mimetype=get_mime_type(path))


@main_views.route('/media/<path:path>')
def media(path):
    """
    Serve media files.

    :param path: The path to the media file.
    :type path: str
    :return: The media file.
    :rtype: flask.Response
    """
    directory = AppLocation.get_section_data_path('remotes')
    return send_from_directory(str(directory / 'media'),
                               path, mimetype=get_mime_type(path))


@main_views.route('/stage/<path>/')
def stages(path):
    """
    Serve stage HTML file.

    :param path: The path to the stage directory.
    :type path: Path
    :return: The stage HTML file.
    :rtype: flask.Response
    """
    directory = AppLocation.get_section_data_path('stages')
    return send_from_directory(str(directory / path),
                               'stage.html', mimetype='text/html')


@main_views.route('/stage/<path:path>/<file>')
def stage_assets(path, file):
    """
    Serve stage asset files.

    :param path: The path to the stage directory.
    :type path: Path
    :param file: The asset file name.
    :type file: str
    :return: The stage asset file.
    :rtype: flask.Response
    """
    directory = AppLocation.get_section_data_path('stages')
    return send_from_directory(str(directory / path),
                               file, mimetype=get_mime_type(file))
