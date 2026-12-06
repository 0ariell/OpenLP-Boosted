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
The speech recognizer wrapper (Vosk, an offline Kaldi recognizer). Vosk is an optional dependency and is imported only
when it is used. The recognizer gets a restricted vocabulary (the words of the song that is live), which makes it much
more accurate and lighter than free dictation.
"""
import json
import logging
import zipfile
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from openlp.core.common.applocation import AppLocation
from openlp.core.voice.tracker import normalize

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
MODEL_NAME = 'vosk-model-small-es-0.42'
MODEL_URL = 'https://alphacephei.com/vosk/models/{name}.zip'.format(name=MODEL_NAME)
MODEL_SHA256 = '09b239888f633ef2f0b4e09736e3d9936acfd810bc65d53fad45261762c6511f'


_MODELS = {}


def vosk_available() -> bool:
    try:
        import vosk  # noqa: F401
    except Exception:
        return False
    return True


def models_folder() -> Path:
    return AppLocation.get_section_data_path('speech')


def find_model(folder: Optional[Path] = None) -> Optional[Path]:
    """The first folder under ``folder`` that looks like a Vosk model (has an ``am`` folder), or None."""
    folder = folder or models_folder()
    if not folder.is_dir():
        return None
    for candidate in sorted(folder.iterdir()):
        if candidate.is_dir() and (candidate / 'am').is_dir():
            return candidate
    return None


def install_model(archive: Path, folder: Optional[Path] = None) -> Path:
    """Unpack a downloaded model archive, refusing paths that would escape the folder."""
    folder = (folder or models_folder())
    folder.mkdir(parents=True, exist_ok=True)
    root = folder.resolve()
    with zipfile.ZipFile(str(archive)) as bundle:
        for name in bundle.namelist():
            if not (root / name).resolve().is_relative_to(root):
                raise ValueError('Unsafe path in the model archive: {name}'.format(name=name))
        bundle.extractall(str(folder))
    model = find_model(folder)
    if model is None:
        raise ValueError('The archive does not contain a speech model.')
    return model


def download_model(folder: Optional[Path] = None, url: str = MODEL_URL, sha256: str = MODEL_SHA256) -> Path:
    """
    Download the Spanish speech model (~40 MB), check it and unpack it. Slow: call it from a worker thread.
    """
    import hashlib
    import tempfile
    import urllib.request
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / 'model.zip'
        with urllib.request.urlopen(url, timeout=30) as response, open(archive, 'wb') as output:
            digest = hashlib.sha256()
            while True:
                block = response.read(1 << 16)
                if not block:
                    break
                digest.update(block)
                output.write(block)
        if sha256 and digest.hexdigest() != sha256:
            raise ValueError('The downloaded speech model is not the expected file.')
        return install_model(archive, folder)


def vocabulary_for(slides: List[str]) -> List[str]:
    """The distinct words of the song, plus the marker Vosk uses for anything else."""
    words = []
    seen = set()
    for text in slides:
        for word in normalize(text):
            if word not in seen:
                seen.add(word)
                words.append(word)
    return words + ['[unk]']


class VoskEngine:
    """Feeds audio to Vosk and returns the words heard so far."""

    def __init__(self, model_path: Path, vocabulary: Optional[List[str]] = None, sample_rate: int = SAMPLE_RATE,
                 recognizer_factory: Optional[Callable] = None):
        if recognizer_factory is None:
            import vosk
            vosk.SetLogLevel(-1)
            if str(model_path) not in _MODELS:  # loading a model takes seconds: do it once
                _MODELS[str(model_path)] = vosk.Model(str(model_path))
            model = _MODELS[str(model_path)]
            recognizer_factory = vosk.KaldiRecognizer
        else:
            model = None
        if vocabulary:
            self.recognizer = recognizer_factory(model, sample_rate, json.dumps(vocabulary))
        else:
            self.recognizer = recognizer_factory(model, sample_rate)

    def accept(self, data: bytes) -> Tuple[List[str], bool]:
        """
        Give the engine a chunk of 16-bit mono audio. Returns (words heard in the current phrase, phrase finished).
        """
        if self.recognizer.AcceptWaveform(data):
            text = json.loads(self.recognizer.Result()).get('text', '')
            final = True
        else:
            text = json.loads(self.recognizer.PartialResult()).get('partial', '')
            final = False
        return [word for word in text.split() if word != '[unk]'], final
