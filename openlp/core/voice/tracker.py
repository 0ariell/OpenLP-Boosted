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
The lyric tracker: given what a speech recognizer heard (noisy, with missing and wrong words), decide which slide of the
song is being sung. Pure Python, no Qt and no audio, so it can be tested thoroughly.

How it decides: the slides are flattened into one word sequence. The tracker remembers where it was in that sequence
and aligns the last few recognized words against a window around that place (mostly forward), with a word-level edit
distance. Choruses repeat, so the best match anywhere is not enough: the match closest to the expected position wins.
A change of slide has to be confirmed by consecutive results and respects a minimum time between changes.
"""
import re
import unicodedata
from dataclasses import dataclass
from time import monotonic
from typing import List, Optional

WORD_RE = re.compile(r"[^\W_]+(?:'[^\W_]+)?", re.UNICODE)
TAG_RE = re.compile(r'<[^>]*>|\{[^}]*\}')
DIGITS = {'0': 'cero', '1': 'uno', '2': 'dos', '3': 'tres', '4': 'cuatro', '5': 'cinco', '6': 'seis', '7': 'siete',
          '8': 'ocho', '9': 'nueve'}


def normalize(text: str) -> List[str]:
    """
    Lowercase, no markup, no accents, no punctuation: the words of ``text`` in a form that can be compared with the
    recognizer output. Single digits become words.
    """
    text = TAG_RE.sub(' ', text or '')
    text = unicodedata.normalize('NFKD', text.lower())
    text = ''.join(char for char in text if not unicodedata.combining(char))
    words = []
    for word in WORD_RE.findall(text):
        words.append(DIGITS.get(word, word))
    return words


def words_match(heard: str, expected: str) -> bool:
    """Equal, or one is a prefix of the other when long enough (recognizers often cut or extend word endings)."""
    if heard == expected:
        return True
    if min(len(heard), len(expected)) >= 4 and (heard.startswith(expected) or expected.startswith(heard)):
        return True
    return False


def edit_distance(heard: List[str], expected: List[str]) -> int:
    """Word-level Levenshtein distance using :func:`words_match` for equality."""
    previous = list(range(len(expected) + 1))
    for i, word in enumerate(heard, 1):
        current = [i]
        for j, other in enumerate(expected, 1):
            cost = 0 if words_match(word, other) else 1
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost))
        previous = current
    return previous[-1]


@dataclass(frozen=True)
class Decision:
    """What the tracker concluded after a recognizer result."""
    slide: Optional[int]  # the slide to show, or None when there is nothing to do
    confidence: float  # 0..1 quality of the alignment that produced the decision
    position: int  # index (in the flat word sequence) of the last word believed to be sung
    current: int  # the slide the singers are believed to be on, whether or not it changed


class LyricTracker:
    """
    Follows a song through the words that are heard.

    :param slides: the text of each slide (with or without markup).
    :param switch_at: ``'start'`` changes slide when the first words of the next one are heard; ``'end'`` changes when
        the last word of the current one is heard.
    """

    def __init__(self, slides: List[str], switch_at: str = 'start', tail: int = 8, min_words: int = 3,
                 threshold: float = 0.6, confirm: int = 2, min_interval: float = 1.5, look_ahead: int = 14,
                 look_back: int = 4):
        self.switch_at = switch_at
        self.tail = tail
        self.min_words = min_words
        self.threshold = threshold
        self.confirm = confirm
        self.min_interval = min_interval
        self.look_ahead = look_ahead
        self.look_back = look_back
        self.words: List[str] = []
        self.slide_of: List[int] = []
        self.slide_count = len(slides)
        for index, text in enumerate(slides):
            for word in normalize(text):
                self.words.append(word)
                self.slide_of.append(index)
        self.position = -1
        self.current = 0
        self._candidate = None
        self._votes = 0
        self._last_change = None

    @property
    def has_words(self) -> bool:
        return bool(self.words)

    def sync(self, slide: int):
        """The operator moved to ``slide`` by hand: continue from the start of it."""
        self.current = slide
        self.position = self._first_word_of(slide) - 1
        self._candidate = None
        self._votes = 0

    def _first_word_of(self, slide: int) -> int:
        for index, owner in enumerate(self.slide_of):
            if owner >= slide:
                return index
        return len(self.words)

    def _best_alignment(self, heard: List[str]):
        """Return (end index, score) of the best place for ``heard`` near the expected position."""
        count = len(heard)
        expected_end = self.position + count
        low = max(count - 2, self.position - self.look_back)
        high = min(len(self.words) - 1, expected_end + self.look_ahead)
        best = (None, 0.0)
        best_adjusted = -1.0
        for end in range(low, high + 1):
            score = 0.0
            for length in (count - 1, count, count + 1):
                if length < 1 or end - length + 1 < 0:
                    continue
                window = self.words[end - length + 1:end + 1]
                score = max(score, 1 - edit_distance(heard, window) / max(count, length))
            if end < self.position:
                penalty = 0.04 * (self.position - end)
            else:
                penalty = 0.015 * abs(end - expected_end)
            adjusted = score - penalty
            if adjusted > best_adjusted:
                best_adjusted = adjusted
                best = (end, score)
        return best

    def feed(self, heard_words: List[str], now: Optional[float] = None) -> Decision:
        """
        Use the latest recognized words (the end of the transcript, most recent last).
        """
        now = monotonic() if now is None else now
        heard = heard_words[-self.tail:]
        if not self.words or len(heard) < self.min_words:
            return Decision(None, 0.0, self.position, self.current)
        end, score = self._best_alignment(heard)
        if end is None or score < self.threshold:
            self._candidate = None
            self._votes = 0
            return Decision(None, score, self.position, self.current)
        self.position = end
        if self.switch_at == 'end' and end + 1 < len(self.words) and self.slide_of[end + 1] != self.slide_of[end] \
                and end >= 0:
            target = self.slide_of[end + 1]
        else:
            target = self.slide_of[end]
        if target == self.current:
            self._candidate = None
            self._votes = 0
            return Decision(None, score, end, self.current)
        backwards = target < self.current
        if backwards and score < 0.9:
            return Decision(None, score, end, self.current)
        if target == self._candidate:
            self._votes += 1
        else:
            self._candidate = target
            self._votes = 1
        needed = self.confirm + (1 if backwards else 0) - (1 if score >= 0.9 else 0)
        if self._votes < max(1, needed):
            return Decision(None, score, end, self.current)
        if self._last_change is not None and now - self._last_change < self.min_interval:
            return Decision(None, score, end, self.current)
        # Do not skip slides unless the match is very good
        if target > self.current + 1 and score < 0.85:
            target = self.current + 1
        self.current = target
        self._candidate = None
        self._votes = 0
        self._last_change = now
        return Decision(target, score, end, self.current)
