"""
Tests for the voice-following lyric tracker, with noisy simulated transcripts.
"""
from openlp.core.voice.tracker import LyricTracker, normalize

SONG = [
    'Sublime gracia del Señor\nque a un infeliz salvó',
    'Fui ciego mas hoy veo yo\nperdido y Él me halló',
    'Mi corazón alabará\na mi Señor Jesús',
    'Sublime gracia del Señor\nque a un infeliz salvó',
]


def feed_all(tracker, transcripts, step=2.0):
    changes = []
    for number, transcript in enumerate(transcripts):
        decision = tracker.feed(normalize(transcript), now=number * step)
        if decision.slide is not None:
            changes.append(decision.slide)
    return changes


def test_normalize_strips_accents_markup_and_punctuation():
    assert normalize('<b>Señor,</b> {st}Él me halló!') == ['senor', 'el', 'me', 'hallo']
    assert normalize('Salmo 3') == ['salmo', 'tres']


def test_follows_the_song_forward():
    tracker = LyricTracker(SONG)
    changes = feed_all(tracker, ['sublime gracia del senor que a un', 'sublime gracia del senor que a un infeliz salvo',
                                 'infeliz salvo fui ciego mas hoy', 'fui ciego mas hoy veo yo perdido',
                                 'veo yo perdido y el me hallo', 'mi corazon alabara a mi',
                                 'corazon alabara a mi senor jesus'])
    assert changes == [1, 2]


def test_tolerates_missing_and_wrong_words():
    tracker = LyricTracker(SONG)
    changes = feed_all(tracker, ['sublime gracia senor que un infeliz salvo', 'fui ciego hoy beo yo perdido',
                                 'ciego mas hoy veo yo perdido el me', 'mi corazon alabara mi senor',
                                 'corazon alabara a senor jesus'])
    assert changes == [1, 2]


def test_a_repeated_chorus_goes_forward_not_back():
    tracker = LyricTracker(SONG)
    tracker.sync(2)
    changes = feed_all(tracker, ['mi corazon alabara a mi senor', 'a mi senor jesus sublime gracia del',
                                 'sublime gracia del senor que a un infeliz',
                                 'gracia del senor que a un infeliz salvo'])
    assert changes == [3]


def test_noise_does_not_move_anything():
    tracker = LyricTracker(SONG)
    assert feed_all(tracker, ['hola buenas tardes a todos', 'vamos a orar un momento', 'la pizza esta lista']) == []
    assert tracker.current == 0


def test_does_not_change_faster_than_the_minimum_interval():
    tracker = LyricTracker(SONG, min_interval=10)
    changes = feed_all(tracker, ['fui ciego mas hoy veo yo', 'fui ciego mas hoy veo yo perdido',
                                 'mi corazon alabara a mi senor', 'corazon alabara a mi senor jesus'], step=1.0)
    assert changes == [1]


def test_end_mode_changes_when_the_last_word_is_heard():
    tracker = LyricTracker(SONG, switch_at='end')
    assert feed_all(tracker, ['sublime gracia del senor que a un', 'senor que a un infeliz salvo',
                              'del senor que a un infeliz salvo']) == [1]


def test_resync_after_a_manual_change():
    tracker = LyricTracker(SONG)
    tracker.sync(2)
    assert tracker.current == 2
    assert feed_all(tracker, ['mi corazon alabara a mi senor']) == []
    assert tracker.position >= 8


def test_empty_song_never_decides():
    tracker = LyricTracker(['', ''])
    assert not tracker.has_words
    assert tracker.feed(['hola', 'a', 'todos']).slide is None


def replay_real_recognizer_output(name):
    import json
    from openlp.core.voice.tracker import Transcript
    from tests.utils.constants import RESOURCE_PATH
    data = json.loads((RESOURCE_PATH / 'voice' / name).read_text(encoding='utf-8'))
    tracker = LyricTracker(data['song'])
    transcript = Transcript()
    changes = []
    last = None
    for now, phrase, final in data['events']:
        words = transcript.update(phrase.split(), final, now)
        if not phrase or words == last:
            continue
        last = words
        decision = tracker.feed(words, now=now)
        if decision.slide is not None:
            changes.append((now, decision.slide))
    return data['starts'], changes


def test_real_recognizer_output_of_songs_is_followed():
    for name in ('song1_140_003.json', 'song2_110_003.json'):
        starts, changes = replay_real_recognizer_output(name)
        assert [slide for _, slide in changes] == [1, 2, 3], name
        for (moment, slide) in changes:
            assert starts[slide] - 1 <= moment <= starts[slide] + 4, (name, moment, slide)


def test_real_recognizer_output_of_talking_moves_nothing():
    for name in ('talk_140_0.json', 'talk_110_003.json'):
        assert replay_real_recognizer_output(name)[1] == [], name


def test_transcript_joins_phrases_and_forgets_old_words():
    from openlp.core.voice.tracker import Transcript
    transcript = Transcript(max_age=10)
    assert transcript.update(['sublime', 'gracia'], False, now=0) == ['sublime', 'gracia']
    assert transcript.update(['sublime', 'gracia', 'del'], True, now=1) == ['sublime', 'gracia', 'del']
    assert transcript.update(['senor'], False, now=2) == ['sublime', 'gracia', 'del', 'senor']
    # 'sublime' and 'gracia' were first heard at 0 s, 'del' at 1 s: gone after 10 s
    assert transcript.update(['senor', 'que'], True, now=11.5) == ['senor', 'que']
    assert transcript.update([], False, now=30) == []
