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
The :mod:`~openlp.core.web.hub` module keeps the browsers that are connected and sends them every change.
"""
import asyncio

QUEUE_SIZE = 16


class ClientHub(object):
    """
    The connected clients (WebSocket and server-sent events). Used only inside the server's asyncio loop.

    Every client has a small queue. When a slow client (a phone that went to sleep) falls behind, its oldest message is
    dropped: only the latest state matters, so nobody waits for it and memory never grows.
    """
    def __init__(self):
        self.clients = set()
        self.latest = None

    def add(self):
        queue = asyncio.Queue(maxsize=QUEUE_SIZE)
        self.clients.add(queue)
        if self.latest is not None:
            queue.put_nowait(self.latest)
        return queue

    def remove(self, queue):
        self.clients.discard(queue)

    def broadcast(self, text):
        """
        Send ``text`` to everybody and remember it for the clients that connect later.
        """
        self.latest = text
        for queue in list(self.clients):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(text)

    def __len__(self):
        return len(self.clients)
