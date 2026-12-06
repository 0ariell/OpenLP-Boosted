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
The voice follower: listens to the microphone, recognizes the words in a background thread and moves the live song
along with a :class:`~openlp.core.voice.tracker.LyricTracker`.

Modes: ``off``; ``assisted`` (it only suggests the next slide, the operator confirms); ``auto`` (it changes the slide).
Nothing here blocks the interface: audio is read in small pieces on the GUI thread and handed to a worker thread.
"""
import logging
import queue
import threading
from array import array
from typing import Callable, List, Optional

from PySide6 import QtCore

from openlp.core.common.registry import Registry
from openlp.core.voice.engine import VoskEngine, find_model, vocabulary_for
from openlp.core.voice.tracker import LyricTracker

log = logging.getLogger(__name__)

MODES = ('off', 'assisted', 'auto')


def audio_level(data: bytes) -> float:
    """Peak of 16-bit little-endian samples, 0..1."""
    samples = array('h')
    samples.frombytes(data[:len(data) - len(data) % 2])
    return min(1.0, max((abs(sample) for sample in samples), default=0) / 32768)


class VoiceFollower(QtCore.QObject):
    transcript = QtCore.Signal(str)
    status = QtCore.Signal(str)
    level = QtCore.Signal(float)
    suggestion = QtCore.Signal(int)
    slide_requested = QtCore.Signal(int)
    error = QtCore.Signal(str)
    mode_changed = QtCore.Signal(str)

    def __init__(self, parent=None, engine_factory: Optional[Callable] = None):
        super().__init__(parent)
        self.mode = 'off'
        self.engine_factory = engine_factory or self._default_engine
        self.switch_at = 'start'
        self._queue = queue.Queue(maxsize=200)
        self._lock = threading.Lock()
        self._slides: List[str] = []
        self._generation = 0
        self._manual_slide = None
        self._thread = None
        self._source = None
        self._device = None
        self._stop = threading.Event()
        self.slide_requested.connect(self._change_slide, QtCore.Qt.ConnectionType.QueuedConnection)

    # --- control -----------------------------------------------------------------------------------------------
    def set_mode(self, mode: str):
        if mode not in MODES or mode == self.mode:
            return
        self.mode = mode
        if mode == 'off':
            self._shutdown()
        else:
            self._startup()
        self.mode_changed.emit(mode)

    def cycle_mode(self):
        self.set_mode(MODES[(MODES.index(self.mode) + 1) % len(MODES)])

    def _startup(self):
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._work, name='openlp-voice', daemon=True)
        self._thread.start()
        self._open_microphone()
        bus = Registry().get('live_event_bus')
        if bus is not None:
            bus.subscribe(self.on_live_event)
            event = bus.snapshot()
            if event is not None:
                self.on_live_event(event)

    def _shutdown(self):
        bus = Registry().get('live_event_bus')
        if bus is not None:
            bus.unsubscribe(self.on_live_event)
        if self._source is not None:
            self._source.stop()
            self._source = None
            self._device = None
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join(2)
        self.status.emit('')

    def _open_microphone(self):
        try:
            from PySide6 import QtMultimedia
            device = QtMultimedia.QMediaDevices.defaultAudioInput()
            if device.isNull():
                raise RuntimeError('No microphone found.')
            audio_format = QtMultimedia.QAudioFormat()
            audio_format.setSampleRate(16000)
            audio_format.setChannelCount(1)
            audio_format.setSampleFormat(QtMultimedia.QAudioFormat.SampleFormat.Int16)
            self._source = QtMultimedia.QAudioSource(device, audio_format, self)
            self._device = self._source.start()
            self._device.readyRead.connect(self._read_microphone)
        except Exception as error:
            log.exception('Could not open the microphone')
            self.error.emit(str(error))
            self.set_mode('off')

    def _read_microphone(self):
        data = bytes(self._device.readAll())
        if data:
            self.feed_audio(data)

    def feed_audio(self, data: bytes):
        """Hand a chunk of 16 kHz mono 16-bit audio to the recognizer (the microphone calls this)."""
        self.level.emit(audio_level(data))
        try:
            self._queue.put_nowait(data)
        except queue.Full:  # the recognizer is behind: drop audio rather than grow without limit
            pass

    # --- the live song -------------------------------------------------------------------------------------------
    def on_live_event(self, event):
        """Called by the live event bus (GUI thread)."""
        if event.kind == 'item':
            controller = Registry().get('live_controller')
            item = getattr(controller, 'service_item', None)
            slides = [slide.get('text', '') for slide in (item.display_slides if item else [])]
            with self._lock:
                self._slides = slides if event.item_type in ('song', 'custom') else []
                self._generation += 1
                self._manual_slide = event.row
        elif event.kind == 'slide':
            with self._lock:
                self._manual_slide = event.row

    def _change_slide(self, index: int):
        controller = Registry().get('live_controller')
        if controller is not None and self.mode == 'auto':
            controller.on_slide_selected_index([index])

    # --- worker thread -------------------------------------------------------------------------------------------
    @staticmethod
    def _default_engine(slides):
        model = find_model()
        if model is None:
            raise RuntimeError('The speech model is not installed.')
        return VoskEngine(model, vocabulary_for(slides))

    def _work(self):
        generation = -1
        engine = tracker = None
        while not self._stop.is_set():
            try:
                data = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            with self._lock:
                slides, current_generation, manual = list(self._slides), self._generation, self._manual_slide
                self._manual_slide = None
            if current_generation != generation:
                generation = current_generation
                engine = tracker = None
                if slides:
                    try:
                        engine = self.engine_factory(slides)
                        tracker = LyricTracker(slides, switch_at=self.switch_at)
                        self.status.emit('listening')
                    except Exception as error:
                        log.exception('Could not start the recognizer')
                        self.error.emit(str(error))
                        self.status.emit('error')
                        self._stop.wait(2)
                else:
                    self.status.emit('no-song')
            if engine is None or tracker is None:
                continue
            if manual is not None and manual != tracker.current:
                tracker.sync(manual)
            words, final = engine.accept(data)
            if not words:
                continue
            self.transcript.emit(' '.join(words))
            decision = tracker.feed(words)
            if decision.slide is not None:
                if self.mode == 'auto':
                    self.slide_requested.emit(decision.slide)
                else:
                    self.suggestion.emit(decision.slide)
