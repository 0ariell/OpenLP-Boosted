"""
Tests for the voice follower with a fake recognizer (no microphone, Vosk or model).
"""
from types import SimpleNamespace
from unittest.mock import MagicMock

import time

from PySide6 import QtCore

from openlp.core.common.registry import Registry
from openlp.core.live_events import LiveEvent
from openlp.core.voice.follower import VoiceFollower, audio_level


def wait_until(condition, timeout=3):
    end = time.monotonic() + timeout
    while not condition() and time.monotonic() < end:
        QtCore.QCoreApplication.processEvents()
        time.sleep(0.01)
    assert condition()


SLIDES = ['Sublime gracia del Señor\nque a un infeliz salvó', 'Fui ciego mas hoy veo yo\nperdido y Él me halló']


class ScriptedEngine:
    """Says the next scripted phrase for every chunk of audio."""
    def __init__(self, phrases):
        self.phrases = list(phrases)

    def accept(self, data):
        return (self.phrases.pop(0).split() if self.phrases else []), False


def make_follower(registry, phrases, mode):
    controller = MagicMock()
    controller.service_item = SimpleNamespace(display_slides=[{'text': text} for text in SLIDES])
    Registry().register('live_controller', controller)
    follower = VoiceFollower(engine_factory=lambda slides: ScriptedEngine(phrases))
    follower._open_microphone = lambda: None
    follower.set_mode(mode)
    follower.on_live_event(LiveEvent(kind='item', item_type='song', row=0, count=2))
    return follower, controller


def test_audio_level_is_the_peak():
    assert audio_level(b'\x00\x00\x00\x40') == 0.5
    assert audio_level(b'') == 0


def test_auto_mode_changes_the_slide(qapp, registry):
    follower, controller = make_follower(registry, ['fui ciego mas hoy', 'fui ciego mas hoy veo yo'], 'auto')
    try:
        for _ in range(2):
            follower.feed_audio(b'\x01\x00' * 100)
        wait_until(lambda: controller.on_slide_selected_index.called)
        controller.on_slide_selected_index.assert_called_with([1])
    finally:
        follower.set_mode('off')


def test_assisted_mode_only_suggests(qapp, registry):
    follower, controller = make_follower(registry, ['fui ciego mas hoy', 'fui ciego mas hoy veo yo'], 'assisted')
    suggestions = []
    follower.suggestion.connect(suggestions.append)
    try:
        for _ in range(2):
            follower.feed_audio(b'\x01\x00' * 100)
        wait_until(lambda: suggestions)
        assert suggestions == [1]
        controller.on_slide_selected_index.assert_not_called()
    finally:
        follower.set_mode('off')


def test_off_mode_stops_the_thread(qapp, registry):
    follower, controller = make_follower(registry, [], 'auto')
    follower.set_mode('off')
    assert follower._thread is None
    assert follower.mode == 'off'


def test_a_song_already_live_is_picked_up_when_switching_on(qapp, registry):
    controller = MagicMock()
    controller.service_item = SimpleNamespace(display_slides=[{'text': text} for text in SLIDES])
    Registry().register('live_controller', controller)
    bus = MagicMock()
    bus.snapshot.return_value = LiveEvent(kind='slide', item_type='song', row=0, count=2)
    Registry().register('live_event_bus', bus)
    follower = VoiceFollower(engine_factory=lambda slides: ScriptedEngine(['fui ciego mas hoy veo',
                                                                           'fui ciego mas hoy veo yo']))
    follower._open_microphone = lambda: None
    follower.set_mode('auto')
    try:
        assert follower._slides == SLIDES
        follower.feed_audio(b'\x01\x00' * 100)
        follower.feed_audio(b'\x01\x00' * 100)
        wait_until(lambda: controller.on_slide_selected_index.called)
    finally:
        follower.set_mode('off')


def test_a_failing_microphone_leaves_the_mode_off(qapp, registry):
    modes = []
    follower = VoiceFollower(engine_factory=lambda slides: ScriptedEngine([]))
    follower.mode_changed.connect(modes.append)
    follower._open_microphone = lambda: follower.set_mode('off')
    follower.set_mode('auto')
    assert follower.mode == 'off'
    assert modes == ['off']


def test_repeated_partial_results_are_not_counted_twice(qapp, registry):
    phrases = ['fui ciego mas hoy veo yo'] * 5
    follower, controller = make_follower(registry, phrases, 'auto')
    follower.switch_at = 'start'
    try:
        follower.feed_audio(b'\x01\x00' * 100)
        follower.feed_audio(b'\x01\x00' * 100)
        wait_until(lambda: follower._queue.empty())
        QtCore.QCoreApplication.processEvents()
        time.sleep(0.2)
        QtCore.QCoreApplication.processEvents()
        # a strong match (score >= 0.9) needs one vote, so this still moves once, and only once
        assert controller.on_slide_selected_index.call_count <= 1
    finally:
        follower.set_mode('off')
