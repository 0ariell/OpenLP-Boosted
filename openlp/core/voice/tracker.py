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
    """
    Equal, or one starts or ends with the other when long enough: recognizers cut or extend word endings, and a word
    the speech model does not know comes out as a shorter one it knows ("infeliz" is heard as "feliz").
    """
    if heard == expected:
        return True
    if min(len(heard), len(expected)) >= 4:
        longer, shorter = (heard, expected) if len(heard) >= len(expected) else (expected, heard)
        if longer.startswith(shorter) or longer.endswith(shorter):
            return True
    return False


class Transcript:
    """
    Joins the recognizer's phrases and remembers when each word was heard.

    The recognizer ends a phrase at every pause, so the current phrase alone is often only one or two words: the
    tracker needs the last several words, whatever phrase they belong to. Only recent words are given, which also
    tells singing from talking: while a song is sung most words are in its lyrics and arrive quickly, while somebody
    talks (a prayer, the sermon) the recognizer only finds a few scattered lyric words.
    """
    def __init__(self, keep: int = 16, max_age: float = 10.0):
        self.keep = keep
        self.max_age = max_age
        self.done: List[tuple] = []  # (word, time heard) of finished phrases
        self.partial: List[tuple] = []

    def update(self, words: List[str], final: bool, now: Optional[float] = None) -> List[str]:
        """Add the recognizer's latest result; returns the recent words, oldest first."""
        now = monotonic() if now is None else now
        timed = []
        for index, word in enumerate(words):
            if index < len(self.partial) and self.partial[index][0] == word:
                timed.append(self.partial[index])  # keep the time it was first heard
            else:
                timed.append((word, now))
        recent = [(word, heard) for word, heard in (self.done + timed)[-self.keep:] if now - heard <= self.max_age]
        if final:
            self.done = recent
            self.partial = []
        else:
            self.partial = timed
        return [word for word, _ in recent]

    def clear(self):
        self.done = []
        self.partial = []


# Tuned with real recognizer output (Vosk, small Spanish model) of sung and spoken Spanish, clean and with noise
GAP_COST = 0.1  # per lyric word skipped between two heard words
MAX_SKIP = 5  # lyric words the recognizer may miss in a row


def alignment_scores(heard: List[str], expected: List[str]) -> List[float]:
    """
    For every position of ``expected``: how well the heard words line up, in order, with the lyrics ending there.

    One point per heard word found, minus :data:`GAP_COST` for every lyric word skipped between two found words (at
    most :data:`MAX_SKIP` in a row): the recognizer misses a word now and then, but heard words spread all over the
    lyrics are not singing. Misheard words cost nothing. A position scores only if a heard word matches it.
    """
    columns = len(expected)
    earlier = [None] * columns  # best score of an alignment ending at each column, using the heard words so far
    for word in heard:
        current = [None] * columns
        for j in range(columns):
            if not words_match(word, expected[j]):
                continue
            score = 1.0
            for m in range(max(0, j - MAX_SKIP - 1), j):
                if earlier[m] is not None:
                    score = max(score, earlier[m] + 1.0 - GAP_COST * (j - m - 1))
            current[j] = score
        for j in range(columns):
            if current[j] is not None and (earlier[j] is None or current[j] > earlier[j]):
                earlier[j] = current[j]
    return [score or 0.0 for score in earlier]


def in_order_matches(heard: List[str], expected: List[str]) -> float:
    """The score of :func:`alignment_scores` for the lyrics ending at the last expected word."""
    return alignment_scores(heard, expected)[-1] if expected else 0.0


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
                 look_back: int = 4, evidence: int = 5):
        self.switch_at = switch_at
        self.tail = tail
        self.min_words = min_words
        self.threshold = threshold
        self.confirm = confirm
        self.min_interval = min_interval
        self.look_ahead = look_ahead
        self.look_back = look_back
        self.evidence = evidence  # a match counts fully only with this many heard words or more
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
        """
        Return (end index, score) of the best place for ``heard`` near the expected position.

        The end must be a word that matches one of the last two heard words (so it is where the singers are now), and
        the heard words must line up with the lyrics before it. The place just after the current position is the most
        likely; going back costs more than going forward.
        """
        count = len(heard)
        latest = heard[-2:]
        low = max(0, self.position - self.look_back)
        high = min(len(self.words) - 1, self.position + count + self.look_ahead)
        if high < low:
            return None, 0.0
        start = max(0, low - (MAX_SKIP + 1) * count)
        region = self.words[start:high + 1]
        # Misheard words at the start of the heard words should not hide a good match of the latest ones, so the best
        # ending part counts; a short part can never score high on its own (with evidence=5, three words are worth at
        # most 0.6, four 0.8, five or more can reach 1)
        scores = [0.0] * len(region)
        for length in range(min(self.min_words, count), count + 1):
            for index, value in enumerate(alignment_scores(heard[-length:], region)):
                scores[index] = max(scores[index], value / max(length, self.evidence))
        best = (None, 0.0)
        best_adjusted = -1.0
        for end in range(low, high + 1):
            if not any(words_match(word, self.words[end]) for word in latest):
                continue
            score = scores[end - start]
            if end < self.position:
                penalty = 0.04 * (self.position - end)
            else:
                penalty = 0.01 * max(0, end - self.position - 4)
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
        if end < self.position - 1 and score < 0.9:
            # Going back needs a clear match: a misheard common word ("yo", "mi") is no reason to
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
        needed = self.confirm + (1 if backwards else 0)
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
