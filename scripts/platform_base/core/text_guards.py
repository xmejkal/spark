"""
The guards for text that spark shows, stores or writes into a file (P403, OC8): `printable` for the screen, `clean`
for the store, `kept_reason` for a passed-over reason the history keeps, `one_line` for a generated file's comment, `plural` for a counted sentence (P1744).
It imports nothing of spark, so every reader can use it (rule U1 of `tests/test_architecture.py`).
"""

import os
import re
import unicodedata
from pathlib import Path

from platform_base.core.part_name import PART_SUFFIX


# --- MVP ---
#: A label is shown and matched, never obeyed (§6.4.6): `clean` turns each run of control and bidi characters and lone surrogates (P445) into a space,
#: and the label stops at 160 characters. The line and paragraph separators (U+2028/9) are in the set: a terminal prints them
#: as `?`, and a file name must not hold them (`store.file_name_problem` reads this set too, P423).
LABEL_MAX = 160
CONTROL = re.compile("[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028\u2029\u202a-\u202e\u2066-\u2069\ud800-\udfff]+")

#: What an entry or a record says of itself for a chooser (P211): one sentence and a paragraph, each capped — data, never obeyed.
TEXT_MAX = {"about": 200, "description": 1000}
#: At most this many tags, each a lowercase word or two (P211).
TAGS_MAX = 12

#: What `one_line` turns into a space: what a line comment in a generated file cannot hold. A line break ends it: `\n` and `\r` end Python's `#`, and JavaScript's
#: `//` ends at U+2028 and U+2029 too, and U+0085 is one to editors. Any other control character, such as NUL, stops the file
#: from compiling. A lone surrogate stops it from being written as UTF-8. Not `CONTROL`: a comment holds a bidi mark.
COMMENT_UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")

#: The most bytes a file name holds: what ext4, APFS and most file systems allow.
FILE_NAME_MAX_BYTES = 255


def file_name_problem(name):
    """
    Why `name` is not a plain file name — one name in the folder it is written to, not a path out of it, with no control
    character in it and short enough to be kept (`name.part` is written first) — or None when it is one. `keep` refuses such
    a name; a caller that knows its names before it starts (`--fetch` and a dry run do) asks first, so one bad name stops
    everything rather than the work half done."""
    if Path(name).name != name or name in ("", ".", ".."):
        return "%r is not a file name, so it could leave the store's sources" % name
    if CONTROL.search(name):
        return "%r has a control character in it, so it is not a file name" % name
    size = len(os.fsencode(name + PART_SUFFIX))
    if size > FILE_NAME_MAX_BYTES:
        return ("%r is too long a file name to keep: with its %s it comes to %d bytes, and a file name holds at most %d"
                % (name[:40] + "…", PART_SUFFIX, size, FILE_NAME_MAX_BYTES))
    return None


def printable(text):
    """The text with each character that a terminal does not print as itself, such as a newline, shown as `?`. Each kind of space stays: Python
    calls only the common one printable, and Czech text has one that does not break in "50 000 Kč" and "v Praze"."""
    return "".join(each if each.isprintable() or unicodedata.category(each) == "Zs" else "?" for each in str(text))


#: What a terminal obeys, or what turns the order of a line: CONTROL without the tab and the line break.
OBEYED = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069\ud800-\udfff]")


def shown(text):
    """A whole text for a terminal, such as an ad or a file: only what the terminal obeys is a `?`. Its line breaks, tabs, emoji and soft hyphens stay."""
    return OBEYED.sub("?", text.replace("\r\n", "\n").removesuffix("\r"))


# --- MVP ---
#: What a `%` in a template converts: `%%` (it takes no value) or flags, a width and a conversion letter (P444).
CONVERSION = re.compile(r"%%|%([-#0 +]*[0-9.]*)([a-zA-Z])")
#: What a template may not hold: a mapping key `%(name)s` or a `*` width, because the values are a tuple read in order.
UNSUPPORTED = re.compile(r"%\(|%[-#0 +]*[0-9.]*\*")
#: The types whose value is a number that no one can make hold a line break. A subclass is no number here: it can have its own `__str__`.
NUMBERS = (int, float, bool)


class ValueMessageError(Exception):
    """
    Error: a message made of a template and its values (P444). Each value goes into the template on one line: a number of
    exactly the type `int`, `float` or `bool` stays as it is; a value for `%r` is shown as `printable(repr(value))`, the same
    text with its control characters escaped; a value for `%c` and any other value goes through `printable`. The template keeps
    its own line breaks. A template with no values is the message as it stands, so `%%` is not turned into `%` there. A template
    with `%(name)s` or a `*` width raises TypeError when the error is made; no raise in spark uses either. The values as they
    were stay in `values`. The error classes that put a path, a name or a record's field into a sentence inherit from it, and a
    raise passes the values as arguments.
    """

    def __init__(self, template, *values):
        self.values = values
        if UNSUPPORTED.search(template.replace("%%", "")):
            raise TypeError("a template of a ValueMessageError takes no mapping key and no * width: " + repr(template))
        kinds = [kind for _, kind in CONVERSION.findall(template) if kind]
        shown = tuple(self.shown(value, kind) for value, kind in zip(values, kinds + ["s"] * len(values)))
        text = CONVERSION.sub(lambda found: "%" + found.group(1) + "s" if found.group(2) == "r" else found.group(0), template)
        super().__init__(text % shown if values else template)

    @staticmethod
    def shown(value, kind):
        """The value as the message takes it: a number as it is, a `%c` one as the character, a `%r` one as its escaped text."""
        if kind == "r":
            return printable(repr(value))
        if kind == "c":
            return printable(chr(value) if type(value) is int else value)
        return value if type(value) in NUMBERS else printable(value)

    @classmethod
    def of_lines(cls, lines, **keywords):
        """The error of several sentences, one per line: each is a value, flattened, and the line breaks between them stay."""
        return cls("\n".join(["%s"] * len(lines)), *lines, **keywords)

    @classmethod
    def of_error(cls, error, **keywords):
        """The error that says what another error says, line by line: each line of `str(error)` is a value, and its line breaks stay (P451)."""
        return cls.of_lines(str(error).split("\n"), **keywords)


def flat_line(template, *values):
    """The text of a `ValueMessageError` of this template and these values (P444): each value on one line, for a sentence
    that a function returns, such as a `why_*`, a Stop, a Refusal or a Finding (P1320)."""
    return str(ValueMessageError(template, *values))


def guard_lines(text):
    """
    The text for a terminal, line by line (P423): each line through `printable`, its own newlines kept. A script prints text
    that holds intended line breaks (a paragraph, a rendered verdict) through this; a name that can hold a newline of its own
    goes through `printable` where it is put into a line. A non-string raises.
    """
    return "\n".join(printable(line) for line in text.split("\n"))


# --- MVP ---
def guard_sentence(text, *flat):
    """
    A sentence for a terminal that holds names the person typed, such as a `--port` or a `--project` (P430): each value in
    `flat` (a string, a path, or an empty value that is skipped) is put on one line first, as `printable` does, then the text
    goes through `guard_lines`. A name with its own newline cannot fake a line of the sentence. Only the value as it stands in
    the text is found, so give the value as the script holds it.
    """
    for each in flat:
        text = text.replace(str(each), printable(str(each))) if each else text
    return guard_lines(text)


def clean(text, cap=LABEL_MAX):
    """Words from a shop or a person, made safe to show: control and bidi characters become a space; at most `cap` characters."""
    return CONTROL.sub(" ", str(text)).strip()[:cap]


#: How much of each text `named` shows, and how many texts: a question must fit a phone.
NAMED_MAX, NAMED_MOST = 80, 3
#: What could pass for the closing quote of `named`: the quotation marks and their lookalikes, also several in a row.
QUOTES = re.compile("[\"'`\u00ab\u00bb\u02ba\u02dd\u02ee\u05f3\u05f4\u2018-\u201f\u2032-\u2037\u2039\u203a\u275b-\u275e\u2e42\u3003\u300c-\u300f\u301d-\u301f\ufe41-\ufe44\uff02\uff07\uff62\uff63\U0001f676-\U0001f678]+")
#: What shows nothing, beside the characters of the category Cf: blank letters and the marks that only choose a letter's form.
BLANKS = re.compile("[\u034f\u115f\u1160\u2800\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")


#: A character that `without_piles` has to look at: none of it is in English or Czech, and Chinese, Japanese and Korean text has little.
MAY_PILE = re.compile("[^\\x00-\u02ff\u0370-\u0482\u048a-\u0590\u2000-\u200c\u200e-\u20cf\u2100-\u2bff\u3000-\u3029\u3030-\u3098\u309b-\ua66e\uac00-\ud7a3]")
#: What goes on with the letter before it and is no mark by its category: the Thai and Lao vowel am, two Japanese sound marks, and skin colors.
GOES_ON = frozenset("\u0e33\u0eb3\uff9e\uff9f\U0001f3fb\U0001f3fc\U0001f3fd\U0001f3fe\U0001f3ff")
#: How many marks one letter keeps where they stand over each other (Hebrew with its vowels needs four), and where they stand side by side (Burmese needs six, Tibetan eight).
OVER, BESIDE = 4, 8
#: How many letters may join into one (Sanskrit needs five, a kiss of two people six), and how many letters that always join with the next one stand in a row.
JOINED, ROW = 8, 3
#: The letters that join with whatever comes next (Unicode calls them Prepend), as Unicode 17 lists them.
PREPEND = re.compile("[\u0600-\u0605\u06dd\u070f\u0890\u0891\u08e2\u0d4e\U000110bd\U000110cd\U000111c2\U000111c3\U000113d1\U0001193f\U00011941\U00011a3a\U00011a84-\U00011a89\U00011d46\U00011f02]")


def _joins(each):
    """The kind of a letter that joins with the next one of its kind: "L", "V" or "T" for an old Korean one, "P" for one that joins with any, else ""."""
    if PREPEND.match(each):
        return "P"
    if "\u1100" <= each <= "\u11ff":
        return "L" if each < "\u1160" else "V" if each < "\u11a8" else "T"
    return "L" if "\ua960" <= each <= "\ua97c" else "V" if "\ud7b0" <= each <= "\ud7c6" else "T" if "\ud7cb" <= each <= "\ud7fb" else ""


def without_piles(text):
    """`text` with an end to what a screen cannot break: marks that pile up on one letter and draw over other lines, and letters that join without end and push a
    button off a phone. Ordinary words of real languages stay as they are; a mark that is typed many times for fun, or a chant sign of the Hebrew Bible, can go. A text with none of it stays the same object."""
    if text.isascii() or not MAY_PILE.search(text):
        return text
    kept, marks, joined, row, linked, last = [], 0, 0, 0, False, ""
    for each in text:
        ends = unicodedata.combining(each)
        if each == "\u200d" or ends == 9:  # a joiner, or the sign that takes a letter's vowel away and joins it with the next
            joined += 1
            if joined > JOINED:
                continue
            linked = True
        elif unicodedata.category(each) in ("Mn", "Mc", "Me", "Cn") or each in GOES_ON:  # Cn: a sign that is newer than this Python, so perhaps a mark
            marks += 1
            if each == last and unicodedata.category(each) != "Cn" or marks > (OVER if ends >= 10 or "\u0e30" <= each <= "\u0eff" else BESIDE):
                continue
        else:
            kind = _joins(each)
            if not kind and unicodedata.category(each) == "Cf":  # it shows nothing, so the letter before it goes on
                kept.append(each)
                continue
            row = row + 1 if kind and kind == _joins(last) else 1
            if row > ROW:
                continue
            marks, joined, linked = 0, joined if linked else 0, False
        kept.append(each)
        last = each
    done = "".join(kept)
    return text if done == text else done


def only_seen(text):
    """`text` on one line, with no character that cannot be seen and no pile of marks. "" for None."""
    return without_piles(" ".join("".join(each for each in BLANKS.sub("", CONTROL.sub(" ", str(text or ""))) if unicodedata.category(each) != "Cf").split()))


#: Characters that show nothing and that an AI can still read as words: the tag characters, a copy of ASCII ("ASCII smuggling"), and two or more marks in a
#: row that each choose a letter's form, which can carry bytes. One such mark after a sign is normal, and so are the three flags that tags write
#: (England, Scotland, Wales). shortcut: a code of other signs, such as the joiners that Arabic and emoji need, gets past; take more when one is met.
HIDDEN = re.compile("(\U0001f3f4\U000e0067\U000e0062(?:\U000e0065\U000e006e\U000e0067|\U000e0073\U000e0063\U000e0074|\U000e0077\U000e006c\U000e0073)\U000e007f)"
                    "|[\U000e0000-\U000e007f\U000e0100-\U000e01ef\ufe00-\ufe0f]{2,}|[\U000e0000-\U000e007f]")


def without_hidden(text):
    """`text` without the tag characters and the runs of marks that a person cannot see and an AI can read. What a person sees stays, and a text with
    none of them stays the same object, such as a line that the person pastes."""
    return HIDDEN.sub(lambda found: found.group(1) or "", text) if HIDDEN.search(text) else text


def named(texts):
    """A thing by its own `texts`, such as a title and a company, for a question to the person: “Data Engineer”, “Northwind Labs”. A stranger can have
    written them, so each stands on one line, cut short, in quotes that it cannot close. "" when there is nothing to name."""
    found = []
    for text in [texts] if isinstance(texts, str) else texts or ():
        said = QUOTES.sub("'", only_seen(text))
        found += ["\u201c%s\u201d" % (said if len(said) <= NAMED_MAX else said[:NAMED_MAX - 1].rstrip() + "\u2026")] * bool(said)
        if len(found) == NAMED_MOST:
            break
    return ", ".join(found)


#: A lone surrogate: it cannot be written as UTF-8, so a key that holds one is refused wherever keys are kept (P445).
SURROGATE = re.compile("[\ud800-\udfff]")


def list_key_problems(where, value, bad=CONTROL):
    """
    Every key at any depth in `value` that is no string or holds a control or bidi character (P374), as sentences that name
    the key's path from `where`. A key is refused and never cleaned, because two cleaned keys can merge into one. `bad` is the
    pattern a key may not hold: `CONTROL`, or `SURROGATE` where a control character in a key is allowed (a `used_in` key).
    """
    if isinstance(value, list):
        return [problem for index, item in enumerate(value) for problem in list_key_problems("%s[%d]" % (where, index), item, bad)]
    problems = []
    for key, item in (value.items() if isinstance(value, dict) else ()):
        here = "%s[%r]" % (where, key)
        if not isinstance(key, str) or bad.search(key):
            problems.append("%s is a key that is no string or holds a control or bidi character: refused, never cleaned, "
                            "because two cleaned keys could merge" % here)
        problems += list_key_problems(here, item, bad)
    return problems


def one_line(text):
    """
    Words a generated file keeps in a `#` or `//` line comment, on that one line (concern 1, P87's line-comment half): every
    line break, other control character and lone surrogate a space. The pin map the firmware imports and the footprint the
    board imports carry a board's name, a role's note, a pad's alias, a board's id; a line break in one ended the comment,
    and what followed was code.
    """
    return COMMENT_UNSAFE.sub(" ", str(text))


#: What a passed-over reason never keeps (§5.7, W21: "never a URL … a price"): a web address — any scheme, `www.`, or a bare
#: host with a path whose last label is a common top-level domain (TLDS), so `3.3/5V`, `v1.1/v1.2` and `pinout.png/page 2`
#: stay — with a bracket around it; and an amount of money — a currency symbol before a number, glued or spaced, a code
#: before it only spaced (`EUR 12`; `EUR12` and `KC868` are part numbers), a symbol or a code after it, glued or spaced,
#: thousands spaced with a space or a no-break space, a Czech `,-` with or without its crowns (F14).
TLDS = "com|org|net|io|cz|sk|de|eu|co|uk|pl|at|ch|fr|it|es|nl|info|shop|dev|app"
#: A URL's own characters: none a space or a bracket, but a bracketed run inside it (`…/wiki/Foo_(bar)`) is its own too.
URL_CHAR = r"(?:[^\s<>()\[\]]|\([^\s<>()\[\]]*\))"
#: A bracket around a URL goes with it only when the URL is opened by it (the re-check: `(see aliexpress.com/x)` lost its
#: `)` to the URL and kept its `(`), so the text's own brackets stay as balanced as they were.
URL_IN_WORDS = re.compile(r"(?:(<)|(\()|(\[))?"
                          r"(?:(?:[a-z][a-z0-9+.-]*://|www\.)%s+|\b[\w-]+(?:\.[\w-]+)*\.(?:%s)(?::\d+)?/%s*)"
                          r"(?(1)>?)(?(2)\)?)(?(3)\]?)" % (URL_CHAR, TLDS, URL_CHAR), re.IGNORECASE)
CODES = r"(?:eur|euros?|usd|dollars?|czk|kč|kc|gbp|chf|pln|zł|cny|rmb|yuan|jpy|yen)"
AMOUNT = r"\d{1,3}(?:[ \u00a0]\d{3})+(?:[.,]\d+)?|\d[\d.,]*"
PRICE_IN_WORDS = re.compile(r"(?:[$€£¥]\s?|\b%s\s)(?:%s)|(?:%s)(?:,-)?\s?(?:[$€£¥]|%s\b)|\b\d[\d. ]*,-(?!\w)" % (CODES, AMOUNT, AMOUNT, CODES),
                            re.IGNORECASE)


def kept_reason(text):
    """
    A passed-over reason as the history keeps it (§5.7, W21; C-17): cleaned as a label is, and with every URL and every price
    taken out — (the reason, whether anything was taken out). The person's words stay; what the history never keeps does not.
    """
    said = clean(text)
    kept = PRICE_IN_WORDS.sub("", URL_IN_WORDS.sub("", said))
    if kept == said:
        return said, False
    return re.sub(r"\s+([,;:.)\]>])", r"\1", re.sub(r"\s{2,}", " ", kept)).strip(" ,;:.-—"), True


def plural(count, forms):
    """`forms` (singular, plural) for `count`, filled in with it when the form holds a `%d`."""
    form = forms[0] if count == 1 else forms[1]
    return form % count if "%d" in form else form
