"""
voice_commands.py

Spoken commands for dictation, in the manner of desktop dictation software:
punctuation ("period", "comma", "question mark"), layout ("new line",
"new paragraph", "new sentence", "bullet point", "next number"), capitals
("cap", "all caps on"), symbols ("open paren", "hyphen") and corrections
("scratch that", "delete last word", "stop dictation").

:class:`Composer` keeps the text of one dictation. Each thing heard is added
with :meth:`Composer.add`, which returns what has to change in the box it is
typed into: the characters to take back from the end, and the text to type.

Speech recognition puts its own punctuation in. A spoken mark replaces it.
With ``spoken_only`` it is removed altogether, so only what is said is typed.

This software is released under the AGPL-3.0 license.
"""

from __future__ import annotations

import re
from typing import List, NamedTuple


class Edit(NamedTuple):
    erase: str      # to take back from the end of what has been typed
    insert: str     # to type after that


# phrase -> (kind, value)
_COMMANDS = {
    "period": ("mark", "."), "full stop": ("mark", "."), "comma": ("mark", ","),
    "question mark": ("mark", "?"), "exclamation mark": ("mark", "!"), "exclamation point": ("mark", "!"),
    "colon": ("mark", ":"), "semicolon": ("mark", ";"), "semi colon": ("mark", ";"),
    "ellipsis": ("mark", "..."), "dot dot dot": ("mark", "..."),
    "percent sign": ("mark", "%"), "degree sign": ("mark", "°"),
    "close paren": ("mark", ")"), "close parenthesis": ("mark", ")"), "close parentheses": ("mark", ")"),
    "close bracket": ("mark", "]"), "close quote": ("mark", '"'), "end quote": ("mark", '"'),
    "open paren": ("open", "("), "open parenthesis": ("open", "("), "open parentheses": ("open", "("),
    "open bracket": ("open", "["), "open quote": ("open", '"'), "dollar sign": ("open", "$"),
    "number sign": ("open", "#"),
    "hyphen": ("join", "-"), "slash": ("join", "/"), "forward slash": ("join", "/"),
    "dash": ("word", "-"), "ampersand": ("word", "&"), "plus sign": ("word", "+"), "equals sign": ("word", "="),
    "at sign": ("join", "@"),
    "new line": ("break", "\n"), "newline": ("break", "\n"), "next line": ("break", "\n"),
    "new paragraph": ("break", "\n\n"), "next paragraph": ("break", "\n\n"),
    "tab key": ("tab", "\t"),
    "new sentence": ("sentence", ""), "next sentence": ("sentence", ""),
    "bullet point": ("bullet", ""), "new bullet": ("bullet", ""), "next bullet": ("bullet", ""),
    "numbered list": ("number", "start"), "next number": ("number", ""), "end list": ("endlist", ""),
    "cap": ("next_case", "title"), "all caps": ("next_case", "upper"), "no caps": ("next_case", "lower"),
    "caps on": ("mode", "title"), "caps off": ("mode", ""),
    "all caps on": ("mode", "upper"), "all caps off": ("mode", ""),
    "cap that": ("recase", "title"), "all caps that": ("recase", "upper"), "no caps that": ("recase", "lower"),
    "no space": ("nospace", ""),
    # Corrections and control: only when said on their own (a pause, or punctuation, around them)
    "scratch that": ("scratch", ""), "delete that": ("scratch", ""),
    "delete last word": ("delete_word", ""), "delete last sentence": ("delete_sentence", ""),
    "stop dictation": ("stop", ""), "stop dictating": ("stop", ""), "stop listening": ("stop", ""),
}
_ALONE = {"scratch", "delete_word", "delete_sentence", "stop", "recase"}
_LONGEST = max(len(p.split()) for p in _COMMANDS)

# Words that are also ordinary words in a clinical note. They are typed as words after these...
_ARTICLES = {"a", "an", "the", "this", "that", "his", "her", "their", "my", "your", "its", "each", "every",
             "any", "no", "one", "same", "of"}
_NOT_AFTER = {
    "period": _ARTICLES | {"menstrual", "last", "first", "next", "grace", "trial", "washout", "waiting",
                           "observation", "recovery", "postpartum", "incubation", "latent", "refractory", "time",
                           "window", "short", "long", "brief", "extended", "prolonged", "missed", "late",
                           "heavy", "irregular", "regular", "painful"},
    "colon": _ARTICLES | {"sigmoid", "ascending", "descending", "transverse", "entire", "distal", "proximal",
                          "left", "right"},
    "comma": _ARTICLES, "dash": _ARTICLES, "slash": _ARTICLES, "hyphen": _ARTICLES, "full stop": _ARTICLES,
    "ellipsis": _ARTICLES, "new line": {"a", "the", "of"}, "next line": {"the", "of"},
    "bullet point": _ARTICLES, "cap": _ARTICLES, "newline": set(),
}
# ... or before these
_NOT_BEFORE = {
    "period": {"of"},
    "colon": {"cancer", "polyp", "polyps", "screening", "resection", "mass", "wall"},
    "dash": {"diet"},
    "cap": {"refill", "on"},
}
_TIME_UNITS = {"minute", "hour", "day", "week", "month", "year"}

_TRAIL = ".,;:!?…"
_END = ".?!"
_ABBREVIATIONS = {"dr.", "mr.", "mrs.", "ms.", "st.", "vs.", "etc.", "approx.", "no."}


class _Token(NamedTuple):
    word: str       # without speech recognition's punctuation
    trail: str      # the punctuation it had after it


def _tokens(heard: str) -> List[_Token]:
    heard = re.sub(r"\b(new|next|full|semi)-(line|paragraph|stop|colon|sentence)\b", r"\1 \2", heard, flags=re.I)
    result = []
    for raw in heard.split():
        word = raw.rstrip(_TRAIL)
        trail = raw[len(word):]
        # "p.r.n." and "Dr." keep their dots
        if trail.startswith(".") and ("." in word or (word + ".").lower() in _ABBREVIATIONS):
            word, trail = word + ".", trail[1:]
        result.append(_Token(word, trail))
    return result


def _key(word: str) -> str:
    return word.lower().strip("\"'()[]")


def _command_at(tokens: List[_Token], i: int):
    """``(phrase, length)`` of the command starting at token ``i``, or None."""
    for length in range(min(_LONGEST, len(tokens) - i), 0, -1):
        part = tokens[i:i + length]
        if any(t.trail for t in part[:-1]):
            continue
        phrase = " ".join(_key(t.word) for t in part)
        if phrase not in _COMMANDS:
            continue
        kind = _COMMANDS[phrase][0]
        before = tokens[i - 1] if i else None
        after = tokens[i + length] if i + length < len(tokens) else None
        if kind in _ALONE:
            if (before is None or before.trail) and (after is None or part[-1].trail):
                return phrase, length
            continue
        if kind == "next_case" and after is None:
            continue
        # Said on its own: always the command
        if before is None and after is None:
            return phrase, length
        if before is not None and not before.trail:
            word = _key(before.word)
            if word in _NOT_AFTER.get(phrase, ()):
                continue
            if phrase == "period" and word.split("-")[-1] in _TIME_UNITS and \
                    any(_key(t.word) in ("a", "an", "the") for t in tokens[max(0, i - 4):i - 1]):
                continue       # "over a six week period"
        if after is not None and not part[-1].trail and _key(after.word) in _NOT_BEFORE.get(phrase, ()):
            continue
        return phrase, length
    return None


def _recase(word: str, case: str) -> str:
    if case == "upper":
        return word.upper()
    if case == "lower":
        return word.lower()
    if case == "title":
        return word[:1].upper() + word[1:]
    return word


def _sentence_case_off(word: str) -> str:
    """A capital that only marked the start of a sentence is taken off ("The" -> "the", not "I" or "BP")."""
    if re.match(r"[A-Z][a-z']*$", word) and not re.match(r"I(?:'|$)", word):
        return word[0].lower() + word[1:]
    return word


class Composer:
    """The text of one dictation, built from what is heard."""

    def __init__(self, spoken_only: bool = False):
        self.spoken_only = spoken_only
        self.text = ""
        self.stop_requested = False
        self._mode = ""             # "title" or "upper" while "caps on" / "all caps on"
        self._next_case = ""
        self._glue = False          # the next word goes straight after, without a space
        self._capital = False       # the next word starts a sentence
        self._number = 0
        self._spoken_end = False    # the text ends with a mark that was said
        self._history = []          # state before each utterance, for "scratch that"

    def add(self, heard: str) -> Edit:
        before = self.text
        snapshot = self._state()
        scratched = False
        tokens = _tokens(heard or "")
        i = 0
        first_word = True           # of this utterance
        auto_end = False            # speech recognition ended a sentence just before this word
        while i < len(tokens):
            found = _command_at(tokens, i)
            if tokens[i].word.lower() == "literal" and not tokens[i].trail and _command_at(tokens, i + 1):
                _, length = _command_at(tokens, i + 1)
                for token in tokens[i + 1:i + 1 + length]:
                    self._word(token.word, token.trail, first_word, auto_end)
                    first_word = False
                auto_end = False
                i += 1 + length
                continue
            if found is None:
                token = tokens[i]
                if token.word:
                    self._word(token.word, token.trail, first_word, auto_end)
                    first_word = False
                elif not self.spoken_only:      # speech recognition wrote the mark itself
                    self._mark(token.trail)
                else:
                    self._mark(token.trail[:1])
                auto_end = bool(token.word) and token.trail[-1:] in _END and token.trail != ""
                i += 1
                continue
            phrase, length = found
            kind, value = _COMMANDS[phrase]
            trail = tokens[i + length - 1].trail
            i += length
            auto_end = False
            first_word = False
            if kind == "scratch":
                if self._history:
                    self._restore(self._history.pop())
                    scratched = True
                    snapshot = self._state()
                else:
                    self._restore(snapshot)     # takes back what was just said
            elif kind == "delete_word":
                self.text = re.sub(r"[ \t\n]*(?:[^\s]+)[ \t\n]*$", "", self.text)
                self._spoken_end = False
            elif kind == "delete_sentence":
                self.text = re.sub(r"(?:(?<=[.?!\n])|^)[^.?!\n]*[.?!\n]*[ \t\n]*$", "", self.text).rstrip(" ")
                self._spoken_end = False
            elif kind == "stop":
                self.stop_requested = True
            elif kind == "recase":
                start = len(snapshot[0])
                if not self.text[start:].strip() and self._history:
                    start = len(self._history[-1][0])
                tail = self.text[start:]
                tail = re.sub(r"[^\s]+", lambda m: _recase(m.group(0), value), tail)
                self.text = self.text[:start] + tail
            elif kind == "mark":
                self._mark(value)
            elif kind == "open":
                self._append(value)
                self._glue = True
            elif kind == "join":
                self._trim_auto()
                self.text += value
                self._glue = True
            elif kind == "word":
                self._trim_auto()
                self._append(value)
            elif kind == "nospace":
                self._glue = True
            elif kind in ("break", "tab"):
                self._break(value, capital=kind == "break")
            elif kind == "sentence":
                if self.text and not self.text.endswith(("\n", *_END)):
                    self.text = self.text.rstrip(",;: ") + "."
                self._spoken_end = True
                self._capital = True
            elif kind == "bullet":
                self._list_item("- ")
            elif kind == "number":
                self._number = 1 if value == "start" or not self._number else self._number + 1
                self._list_item(f"{self._number}. ")
            elif kind == "endlist":
                self._number = 0
                self._break("\n", capital=True)
            elif kind == "next_case":
                self._next_case = value
            elif kind == "mode":
                self._mode = value
            del trail                           # punctuation heard after a command is not typed
        if self.text != before and not scratched:
            self._history.append(snapshot)
            del self._history[:-50]
        same = 0
        while same < min(len(before), len(self.text)) and before[same] == self.text[same]:
            same += 1
        return Edit(before[same:], self.text[same:])

    # ------------------------------------------------------------ internals
    def _state(self):
        return self.text, self._number, self._glue, self._capital, self._spoken_end

    def _restore(self, state):
        self.text, self._number, self._glue, self._capital, self._spoken_end = state

    def _trim_auto(self):
        """Takes off punctuation speech recognition put where something else was said."""
        if not self._spoken_end:
            self.text = self.text.rstrip(_TRAIL)

    def _mark(self, mark: str):
        if not mark:
            return
        if mark[0] in _TRAIL:
            self.text = self.text.rstrip(" ")
            # The mark that was said replaces the one speech recognition put there
            if not self._spoken_end:
                self.text = self.text.rstrip(_TRAIL)
        self.text += mark
        self._spoken_end = True
        self._glue = False
        self._capital = mark[-1] in _END

    def _break(self, value: str, capital: bool):
        if not self._spoken_end:
            self.text = self.text.rstrip(",; ")
        self.text = self.text.rstrip(" ") + value
        self._spoken_end = True
        self._glue = True
        self._capital = capital

    def _list_item(self, marker: str):
        if self.text:
            self._break("" if self.text.endswith("\n") else "\n", capital=True)
        self.text += marker
        self._glue = True
        self._capital = True
        self._spoken_end = True

    def _append(self, piece: str):
        if self.text and not self._glue and not self.text.endswith((" ", "\n", "\t")):
            self.text += " "
        self.text += piece
        self._glue = False
        self._spoken_end = False

    def _word(self, word: str, trail: str, first: bool, auto_end: bool):
        if self.spoken_only:
            trail = ""
        ended = self.text.rstrip('")]').endswith(tuple(_END))
        if self._capital:
            word = _recase(word, "title")
        elif self.text and not ended:
            # Speech recognition began a sentence here that was not one
            if first or auto_end or (self._spoken_end and not self.text.endswith("\n")):
                word = _sentence_case_off(word)
        word = _recase(word, self._next_case or self._mode)
        self._next_case = ""
        self._capital = False
        self._append(word + trail)
