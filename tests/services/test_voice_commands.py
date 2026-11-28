"""Spoken commands in dictation: punctuation, layout, capitals, corrections.

This software is released under the AGPL-3.0 license.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src", "FreeScribe.client"))

from services.voice_commands import Composer  # noqa: E402


def say(*heard, **kw):
    """The text after hearing each utterance; also checks the edits add up to it."""
    composer, typed = Composer(**kw), ""
    for utterance in heard:
        edit = composer.add(utterance)
        assert typed.endswith(edit.erase)
        typed = typed[:len(typed) - len(edit.erase)] + edit.insert
    assert typed == composer.text
    return typed


@pytest.mark.parametrize("heard,expected", [
    ("The patient is well period", "The patient is well."),
    ("The patient is well, period.", "The patient is well."),
    ("The patient is well. Period.", "The patient is well."),
    ("Cough comma fever comma and chills period", "Cough, fever, and chills."),
    ("Any pain question mark", "Any pain?"),
    ("Plan colon rest period", "Plan: rest."),
    ("Rest period Fluids period", "Rest. Fluids."),
    ("Cough, new line, fever.", "Cough\nFever."),
    ("He is well. New paragraph. plan colon rest", "He is well.\n\nPlan: rest"),
    ("seen today new sentence she is better", "seen today. She is better"),
    ("follow hyphen up in two weeks", "follow-up in two weeks"),
    ("pain open paren left side close paren today", "pain (left side) today"),
    ("diagnosis is cap type two diabetes", "diagnosis is Type two diabetes"),
    ("history of all caps copd period", "history of COPD."),
    ("plan numbered list rest next number fluids", "plan\n1. Rest\n2. Fluids"),
    ("bullet point rest bullet point fluids", "- Rest\n- Fluids"),
    ("type the literal period here", "type the period here"),
])
def test_commands(heard, expected):
    assert say(heard) == expected


@pytest.mark.parametrize("heard", [
    "Her last period was in May.",
    "She missed her period",
    "Seen over a six week period",
    "after a period of rest",
    "mass in the sigmoid colon",
    "due for colon cancer screening",
    "cap refill under two seconds",
    "she started the DASH diet",
    "try not to scratch that rash",
    "he should stop listening to loud music",
])
def test_ordinary_words_are_left_alone(heard):
    assert say(heard) == heard


def test_a_mark_said_after_a_pause_replaces_the_automatic_one():
    assert say("He has a cough.", "comma", "Fever and chills.") == "He has a cough, fever and chills."
    assert say("Is it worse.", "Question mark.") == "Is it worse?"


def test_scratch_that_goes_back_one_utterance_at_a_time():
    assert say("One two.", "Three four.", "Scratch that.") == "One two."
    assert say("One two.", "Three four.", "Scratch that.", "scratch that") == ""
    assert say("Start 5 mg.", "No wait.", "scratch that", "scratch that", "Start 10 mg.") == "Start 10 mg."


def test_delete_last_word_and_sentence():
    assert say("take it daily", "delete last word") == "take it"
    assert say("He is well. She has a cough.", "delete last sentence") == "He is well."


def test_cap_that_and_caps_mode():
    assert say("see", "doctor smith", "cap that") == "see Doctor Smith"
    assert say("caps on", "family history", "caps off", "is clear") == "Family History is clear"


def test_stop_dictation():
    composer = Composer()
    composer.add("That is all.")
    composer.add("Stop dictation.")
    assert composer.stop_requested and composer.text == "That is all."


def test_only_the_punctuation_that_is_said():
    assert say("The patient has pain.", "In the left knee, since Monday.", "period",
               spoken_only=True) == "The patient has pain in the left knee since Monday."
    assert say("take 2.5 mg p.r.n. period", spoken_only=True) == "take 2.5 mg p.r.n."
