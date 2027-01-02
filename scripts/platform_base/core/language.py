"""The words of an app in the person's language. The code says each text in English and asks for its translation, as gettext does:

    t("Take it back")                                         # a text
    t("Go on with %s") % title                                # values go in after the translation, so they are never translated
    tn(n, "%d new ad", "%d new ads") % n                      # one of the language's own plural forms (CLDR: Czech has one, few and other)
    STATES = {"sent": later("Sent")} ... t(STATES[state])     # a text of a module is translated when it is shown, not when it is imported
    MOVED = recorded("moved %d") ... retold(step["name"])     # a text that is kept with its values stays English in the store

A language is one file, `<code>.json` in a folder of `add_words`: {the English text: its translation, or {plural category: translation}}. The key "" holds
what the language says of itself: {"name", "flag"}. A text that a file lacks stays English, and `platform_base.language.problems` finds it.
`screens/src/language.ts` reads the same files for the cards. Stdlib only."""
import contextlib
import contextvars
import json
import os
import re
from pathlib import Path

#: The language that the code is written in.
ENGLISH = "en"
#: Shows each text that asks for its translation in ⟦ ⟧, so what stands without them was forgotten (pseudolocalization; the code is that of Android and of Chrome).
PSEUDO = "en-XA"
#: The language for an app whose person picked none.
VARIABLE = "PLATFORM_LANGUAGE"
#: The plural category of a whole number, for each language that has a file (CLDR). A new language brings its rule.
PLURALS = {ENGLISH: lambda n: "one" if n == 1 else "other", "cs": lambda n: "one" if n == 1 else "few" if 2 <= n <= 4 else "other"}
OWN_WORDS = Path(__file__).with_name("words")
#: The keys of a part of a saved screen that hold words for the person, and those that hold what a press sends: `screens/src/screen_view.ts` has the same.
WORDED, SENT = ("text", "title", "label", "says", "unit", "empty", "words", "subject"), ("action", "open")
_NOW = contextvars.ContextVar("language", default=ENGLISH)
VALUE = re.compile(r"%[sd]")
_RECORDED, _WORDS, _OFFERED = {}, {}, {ENGLISH: {"name": "English", "flag": "🇬🇧"}}


def _read(folder):
    return {file.stem: json.loads(file.read_text(encoding="utf-8")) for file in sorted(Path(folder).glob("*.json"))}


def add_words(folder):
    """Take the languages of the app from `folder`. The app offers these and English. Its own translation of a text wins over the platform's."""
    for code, words in _read(folder).items():
        _OFFERED[code] = words[""]
        _WORDS.setdefault(code, dict(_read(OWN_WORDS).get(code, {}))).update(words)


def offered():
    """{code: {"name", "flag"}} of the languages of this app, English first."""
    return dict(_OFFERED)


def wanted(header):
    """The first language of an `Accept-Language` header that the app speaks, or None."""
    return next((code for code in (each.partition(";")[0].partition("-")[0].strip().lower() for each in header.split(",")) if code in _OFFERED), None)


def language():
    """The code of the language of this run."""
    return _NOW.get()


def set_language(code):
    """Speak `code` from here to the end of this run. An unknown one is English."""
    _NOW.set(code if code in _OFFERED or code == PSEUDO else ENGLISH)


@contextlib.contextmanager
def speaking(code):
    """Speak `code` inside the block; None is the machine's own choice (VARIABLE), or English."""
    token = _NOW.set(ENGLISH)
    try:
        set_language(code or os.environ.get(VARIABLE, ENGLISH))
        yield
    finally:
        _NOW.reset(token)


def kept_language(catalogue):
    """What the person of the app with these Operations picked (`platform_base.language`), or None."""
    keeper = next((cls for cls in catalogue.values() if hasattr(cls, "kept_language")), None)
    return keeper and keeper.kept_language()


def later(english):
    """Mark a text that is translated where it is shown, by `t`. It stays as it is."""
    return english


def _of(english):
    return "⟦%s⟧" % english if _NOW.get() == PSEUDO else _WORDS.get(_NOW.get(), {}).get(english)


def t(english):
    """`english` in the language of this run."""
    return _of(english) or english


def recorded(english):
    """Mark a text that is kept with its values in it, such as the name of a step in a history: `recorded("moved %d") % n`. It is kept in English, and
    `retold` says it in the language of who reads it. Call it in the body of a module, so that a later start knows the text too."""
    _RECORDED[english] = re.compile(VALUE.sub("(.*)", re.escape(english).replace(r"\ ", " ")))
    return english


def retold(said):
    """A kept text in the language of this run, line by line: a text of `recorded` or `later` is translated, also as a value of another one. The rest stays."""
    if language() == ENGLISH or not said:
        return said
    if "\n" in said:
        return "\n".join(map(retold, said.split("\n")))
    if _of(said):
        return _of(said) if isinstance(_of(said), str) else said
    english, match = next(((one, match) for one, pattern in _RECORDED.items() if (match := pattern.fullmatch(said))), (None, None))
    return said if match is None else VALUE.sub("%s", t(english)) % tuple(map(retold, match.groups()))


def tn(n, one, many):
    """The form for `n` things: `one` or `many` in English, and in another language one of its own forms. The file has them under `many`."""
    forms, english = _of(many), one if n == 1 else many
    return forms.get(PLURALS.get(_NOW.get(), PLURALS[ENGLISH])(n)) or forms["other"] if isinstance(forms, dict) else "⟦%s⟧" % english if forms else english


def worded(said, translate=t):
    """`said`, a part of a screen or a value in it, with the file's own words in the person's language. What the answer holds, and what a press sends, stays."""
    if isinstance(said, dict):
        return {key: translate(one) if key in WORDED and isinstance(one, str) and one else [translate(each) if isinstance(each, str) else each for each in one] if key == "steps" and isinstance(one, list) else
                one if key in SENT else worded(one, translate) for key, one in said.items()}
    return [worded(one, translate) for one in said] if isinstance(said, list) else said
