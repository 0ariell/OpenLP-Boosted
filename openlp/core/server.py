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
from pathlib import Path
from typing import Optional

from PySide6 import QtCore, QtNetwork

from openlp.core.common.mixins import LogMixin
from openlp.core.common.registry import Registry

# The maximum amount of time to wait before giving up, 120s
MAX_WAIT_TIME_MS = 120000
# The running instance answers this to a new connection once its window is in front
SHOWN = b'shown\n'


class Server(QtCore.QObject, LogMixin):
    """
    The local server to handle OpenLP running in more than one instance and allows file
    handles to be transferred from the new to the existing one.
    """
    def __init__(self):
        super(Server, self).__init__()
        self.out_socket = QtNetwork.QLocalSocket()
        self.server: Optional[QtNetwork.QLocalServer] = None
        self.file_name: Optional[Path | str] = None
        self.id = 'OpenLPDual'
        self._ms_waited = 0

    def is_another_instance_running(self) -> bool:
        """
        Check the see if an other instance is running
        :return: True of False
        """
        # Is there another instance running?
        self.out_socket.connectToServer(self.id)
        return self.out_socket.waitForConnected()

    def wait_until_shown(self, timeout_ms: int = 2000) -> bool:
        """
        Ask the running instance to bring its window to the front (it does on every connection) and wait for its answer.

        :return: True when the window of the running instance is now in front. False when it did not answer: it can be
            still starting, or waiting for a question the operator has not seen.
        """
        received = bytes(self.out_socket.readAll())  # the answer may be here already
        while b'\n' not in received and self.out_socket.waitForReadyRead(timeout_ms):
            received += bytes(self.out_socket.readAll())
        return received.startswith(SHOWN)

    def post_to_server(self, args: list):
        """
        Post the file name to the over instance
        :param args: The passed arguments including maybe a file name
        """
        if 'OpenLP' in args:
            args.remove('OpenLP')
        # Command line switches meant for Qt (such as --disable-web-security) are not files
        args = [arg for arg in args if not arg.startswith('-')]
        # Yes, there is.
        if len(args):
            self.out_stream = QtCore.QTextStream(self.out_socket)
            self.out_stream.setEncoding(QtCore.QStringConverter.Encoding.Utf8)
            # One file name per line, the server reads it line by line
            self.out_socket.write(str.encode("".join(args) + '\n'))
            if not self.out_socket.waitForBytesWritten(10):
                raise Exception(str(self.out_socket.errorString()))
            self.out_socket.disconnectFromServer()

    def start_server(self) -> bool:
        """
        Start the socket server to allow inter app communication
        :return:
        """
        self.out_socket = None
        self.out_stream = None
        self.in_socket = None
        self.in_stream = None
        self.server = QtNetwork.QLocalServer()
        # After a crash the socket file can still exist, which would stop this instance from listening
        QtNetwork.QLocalServer.removeServer(self.id)
        if not self.server.listen(self.id):
            self.log_warning('Could not start the single instance server: {error}'.format(
                error=self.server.errorString()))
        self.server.newConnection.connect(self._on_new_connection)
        return True

    def _on_new_connection(self):
        """
        Handle a new connection to the server
        :return:
        """
        if self.in_socket:
            self.in_socket.readyRead.disconnect(self._on_ready_read)
        self.in_socket = self.server.nextPendingConnection()
        if not self.in_socket:
            return
        self.in_stream = QtCore.QTextStream(self.in_socket)
        self.in_stream.setEncoding(QtCore.QStringConverter.Encoding.Utf8)
        self.in_socket.readyRead.connect(self._on_ready_read)
        # Someone tried to start OpenLP again: show this one instead
        if self._bring_to_front():
            self.in_socket.write(SHOWN)
            self.in_socket.flush()

    def _bring_to_front(self) -> bool:
        """
        Show the main window, even when it is minimized or behind other windows. False while there is none yet.
        """
        try:
            main_window = Registry().get('main_window')
        except KeyError:
            main_window = None
        if main_window is None or not main_window.isVisible():
            return False
        main_window.setWindowState(main_window.windowState() & ~QtCore.Qt.WindowState.WindowMinimized)
        main_window.raise_()
        main_window.activateWindow()
        return True

    @QtCore.Slot()
    def _on_ready_read(self):
        """
        Read a record passed to the server and pass to the service manager to handle
        :return:
        """
        if not self.file_name:
            self.file_name = self.in_stream.readLine()
            self.log_debug(f'file name = "{self.file_name}"')
        try:
            service_manager = Registry().get('service_manager')
        except KeyError:
            service_manager = None
        if service_manager:
            file_name, self.file_name = self.file_name, None
            service_manager.load_service(Path(file_name))
        elif self._ms_waited > MAX_WAIT_TIME_MS:
            self.log_error('OpenLP is taking too long to start up, abandoning file load')
        else:
            self.log_info('Service manager is not loaded yet, waiting 500ms')
            self._ms_waited += 500
            QtCore.QTimer.singleShot(500, self._on_ready_read)

    def close_server(self):
        """
        Shutdown to local socket server and make sure the server is removed.
        :return:
        """
        if self.server:
            self.server.close()
        # Make sure the server file is removed.
        QtNetwork.QLocalServer.removeServer(self.id)
