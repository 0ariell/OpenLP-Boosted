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
The :mod:`~openlp.core.web.legacy` module lets the existing API (``/api/v2/...``, the classic remote) keep working on
the new server.

Those routes are Flask views. Instead of rewriting each of them, the new server hands the requests it has no faster
answer for to the Flask application, in a thread pool, and sends back what it answers.
"""
import asyncio
import logging

from aiohttp import web
from multidict import CIMultiDict
from werkzeug.test import EnvironBuilder, run_wsgi_app

log = logging.getLogger(__name__)

# Headers that belong to the connection, not to the answer
HOP_BY_HOP = {'connection', 'keep-alive', 'transfer-encoding', 'content-length', 'upgrade'}


def make_legacy_handler(wsgi_app):
    """
    Create a request handler that passes every request to a WSGI application (the Flask API).
    """
    def run(environ):
        app_iter, status, headers = run_wsgi_app(wsgi_app, environ, buffered=True)
        try:
            body = b''.join(app_iter)
        finally:
            close = getattr(app_iter, 'close', None)
            if close:
                close()
        return int(status.split(' ', 1)[0]), headers, body

    async def handler(request):
        body = await request.read()
        builder = EnvironBuilder(
            path=request.path, query_string=request.query_string, method=request.method, data=body,
            headers=[(key, value) for key, value in request.headers.items() if key.lower() != 'content-length'],
            content_type=request.content_type if request.body_exists else None,
            base_url='{scheme}://{host}'.format(scheme=request.scheme, host=request.host))
        environ = builder.get_environ()
        try:
            status, headers, payload = await asyncio.get_running_loop().run_in_executor(None, run, environ)
        except Exception:
            log.exception('The API failed to answer %s %s', request.method, request.path)
            return web.Response(status=500, text='Internal server error')
        response_headers = CIMultiDict((key, value) for key, value in headers if key.lower() not in HOP_BY_HOP)
        return web.Response(status=status, headers=response_headers, body=payload)

    return handler
