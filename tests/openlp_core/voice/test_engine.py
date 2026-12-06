"""
Tests for the speech engine wrapper, using a fake recognizer (no Vosk or model needed).
"""
import json
import zipfile

import pytest

from openlp.core.voice.engine import VoskEngine, find_model, install_model, vocabulary_for


class FakeRecognizer:
    def __init__(self, model, rate, grammar=None):
        self.grammar = grammar
        self.calls = 0

    def AcceptWaveform(self, data):  # noqa: N802
        self.calls += 1
        return self.calls % 2 == 0

    def Result(self):  # noqa: N802
        return json.dumps({'text': 'fui ciego [unk] hoy'})

    def PartialResult(self):  # noqa: N802
        return json.dumps({'partial': 'fui ciego'})


def test_vocabulary_has_each_word_once_and_the_unknown_marker():
    assert vocabulary_for(['Señor, Señor', 'Él me halló']) == ['senor', 'el', 'me', 'hallo', '[unk]']


def test_engine_restricts_the_grammar_and_filters_unknown_words():
    engine = VoskEngine(None, ['fui', 'ciego', '[unk]'], recognizer_factory=FakeRecognizer)
    assert json.loads(engine.recognizer.grammar) == ['fui', 'ciego', '[unk]']
    assert engine.accept(b'x') == (['fui', 'ciego'], False)
    assert engine.accept(b'x') == (['fui', 'ciego', 'hoy'], True)


def test_install_model_unpacks_and_finds_it(tmp_path):
    archive = tmp_path / 'model.zip'
    with zipfile.ZipFile(str(archive), 'w') as bundle:
        bundle.writestr('vosk-model-x/am/final.mdl', 'data')
    model = install_model(archive, tmp_path / 'speech')
    assert model.name == 'vosk-model-x'
    assert find_model(tmp_path / 'speech') == model


def test_install_model_refuses_paths_that_escape(tmp_path):
    archive = tmp_path / 'bad.zip'
    with zipfile.ZipFile(str(archive), 'w') as bundle:
        bundle.writestr('../evil.txt', 'x')
    with pytest.raises(ValueError):
        install_model(archive, tmp_path / 'speech')
    assert not (tmp_path / 'evil.txt').exists()


def test_download_model_checks_the_file_and_unpacks_it(tmp_path):
    from openlp.core.voice.engine import download_model
    archive = tmp_path / 'model.zip'
    with zipfile.ZipFile(str(archive), 'w') as bundle:
        bundle.writestr('vosk-model-x/am/final.mdl', 'data')
    import hashlib
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    model = download_model(tmp_path / 'speech', url=archive.as_uri(), sha256=digest)
    assert model.name == 'vosk-model-x'
    with pytest.raises(ValueError):
        download_model(tmp_path / 'other', url=archive.as_uri(), sha256='0' * 64)
    assert find_model(tmp_path / 'other') is None
