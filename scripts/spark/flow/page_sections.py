"""
The sections of a project's page (P1128, #1659): the small Renderers that `flow_page.FlowHtmlPage` writes in order (its
`SECTIONS`, P1123), each with a `NAME`, the design-basis `KEYS` it shows and `text(page)`, and the helpers they read: a
phase's mark and status word (`shown_phase`, which holds the tick guard), whether the page sends an offer (`flow_codes.is_sendable`)
and the sendable offer the NOW box carries (`sendable_now`). Each decides nothing again: the page is given its values.
"""

import base64
import html
import xml.etree.ElementTree as ElementTree
from collections import namedtuple

from spark.breadboard import before_power, part_pictures, picture_check
from spark.breadboard.svg_diagram import PAD_MARKS
from spark.flow import flow_codes, next_words, parts_reader
from spark.flow.guide import TICK, ShownPhase, shown_phase, word_of
from spark.flow.flow_codes import picked_sentence
from spark.flow.phase_readers import MARKS
from spark.flow.pick_notes import part_words
from platform_base.core.outcomes import PROBLEMS
from platform_base.core.zone_time import day_and_time

# --- MVP ---


def _text(value):
    return html.escape(str(value))


def _makes_stale(offer):
    """The attribute a sendable offer carries for the script and an agent: the phases it can make out of date, space
    apart. Nothing for an offer the page does not send."""
    return ' data-makes-stale="%s"' % _text(" ".join(offer["makes_stale"])) if flow_codes.is_sendable(offer["key"]) else ""


def sendable_now(page):
    """The offer dict the guide's now names (`now.offer`, P1030) when it is sendable, from any phase, else None: the NOW
    box's NEXT line then carries its key, and the script puts its button there, and nowhere else (P1062). The CLI's `next`
    holds the same offer's step."""
    now = (page.guide or {}).get("now")
    offers = [offer for phase in page.phases for offer in phase["offers"] if now and offer["key"] == now.get("offer") and flow_codes.is_sendable(offer["key"])]
    return offers[0] if offers else None


def _note_line(offer):
    """A pick's notes (P1180) as one muted line whose id (`note-<key>`) the script's radio names: under the pick's row in
    the parts fold, or under NEXT when the pick is the NOW line's offer, which the fold leaves out."""
    return '<p class="muted" id="note-%s">%s</p>' % (_text(offer["key"]), _text(" ".join(offer["notes"])))


def _mark(shown):
    return '<span aria-hidden="true">%s</span>' % _text(shown.mark)


#: The state planes (P1120): the hue of the plane a status word stands on. The mark and the word stay, so the color is never
#: the only cue; the names are hues, so the style names no status code.
PLANES = {flow_codes.STALE: "amber", PROBLEMS: "red"}


def _word(status, word):
    """A status word in its `<span>`, on its plane when the status has one (`PLANES`)."""
    plane = ' class="plane-%s"' % PLANES.get(status) if status in PLANES else ""
    return "<span%s>%s</span>" % (plane, _text(word))


#: Value: one step of the wiring on a page: its number, its words, and the two holes of its jumper (None for a step with no jumper), P1267 PR 2.
#: The mask returns a step as a plain tuple, so a reader unpacks by position (`PageStep(*step)`).
PageStep = namedtuple("PageStep", "number words from_hole to_hole")


class WiringHtmlSection:
    """
    Renderer: the wiring of a page (P828) as one `<section id="wiring">`: the lines before power in a list of their own, then
    the steps in `<ol id="steps">`. One at a time is the URL's fragment: the style hides every step but the target, and a
    browser without `:has()` shows them all. It decides nothing: the steps and the lines are given.
    """

    STYLE = ("#steps>li .nav,#steps>li .from-to{display:none}#steps>li:target .nav{display:block}"
             "#steps>li:target .from-to{display:grid;grid-template-columns:1fr 1fr;column-gap:10px;margin:8px 0}"
             ".from-to div{padding:8px 12px;border:1px solid var(--line);border-radius:var(--radius-frame)}"
             ".from-to dt,.from-to dd{margin:0}.from-to dt{font-size:.8em;color:var(--muted)}.from-to dd{font-weight:600}"
             "#steps:has(>li:target)>li:not(:target){display:none}"
             "@media print{#steps>li{display:list-item!important}#steps .nav{display:none!important}}")

    def __init__(self):
        self.before_power = before_power.BeforePowerHtmlList()

    def text(self, wiring, with_picture):
        """The section: the reason there is nothing to show, or the sentence, the lines and the steps. Its heading is its
        fold's (P1062)."""
        lines = ['<section id="wiring">']
        if wiring.why_missing:
            return "\n".join(lines + ["<p>%s</p>" % _text(wiring.why_missing), "</section>"])
        intro = flow_codes.WIRING_INTRO + (" " + (wiring.picture_note or flow_codes.WIRING_PICTURE_INTRO) if with_picture else "")  # P1267: a picture from the last build says so
        lines.append("<p>%s</p>" % _text(intro))
        lines += self._parts(wiring)
        lines += self._before_power(wiring) + self._steps(wiring.steps, with_picture)
        return "\n".join(lines + ["</section>"])

    @staticmethod
    def _parts(wiring):
        if not wiring.parts_lines:
            return []
        return ["<h3>%s</h3>" % _text(flow_codes.PARTS_TO_GET), "<ul>"] + ["<li>%s</li>" % _text(part) for part in wiring.parts_lines] + ["</ul>"]

    def _before_power(self, wiring):
        if not wiring.before_power:
            return []
        return ["<h3>%s</h3>" % _text(before_power.HEADING), "<ul>"] + self.before_power.items(wiring.before_power) + ["</ul>"]

    def _steps(self, steps, with_picture):
        if not steps:
            return []
        start = '<p><a href="#step-%d">%s</a></p>' % (steps[0][0], _text(flow_codes.ONE_AT_A_TIME % steps[0][0]))
        return [start, '<ol id="steps">'] + [self._step(each, steps, with_picture) for each in steps] + ["</ol>"]

    def _step(self, step, steps, with_picture):
        number, words, from_hole, to_hole = PageStep(*step)
        return '<li id="step-%d" value="%d" tabindex="-1">%s%s%s</li>' % (
            number, number, _text(words), self._from_to(from_hole, to_hole), self._nav(step, steps, with_picture))

    @staticmethod
    def _from_to(from_hole, to_hole):
        """The two holes of a step's jumper (P1267 PR 2), shown in the one-at-a-time view only; "" for a step with no jumper."""
        if from_hole is None or to_hole is None:
            return ""
        return '<dl class="from-to"><div><dt>%s</dt><dd>%s</dd></div><div><dt>%s</dt><dd>%s</dd></div></dl>' % (
            _text(flow_codes.FROM), _text(from_hole), _text(flow_codes.TO), _text(to_hole))

    @staticmethod
    def _nav(step, steps, with_picture):
        """The nav line of one step: where it stands, Back and Next (not on the first and the last), the list and the pictures."""
        numbers = [each[0] for each in steps]
        at = numbers.index(step[0])
        links = []
        if at > 0:
            links.append('<a href="#step-%d" aria-label="%s">%s</a>' % (numbers[at - 1], flow_codes.BACK_LABEL % numbers[at - 1], flow_codes.BACK))
        if at < len(numbers) - 1:
            links.append('<a href="#step-%d" aria-label="%s">%s</a>' % (numbers[at + 1], flow_codes.NEXT_LABEL % numbers[at + 1], flow_codes.NEXT))
        links.append('<a href="#wiring">%s</a>' % _text(flow_codes.ALL_STEPS))
        links += ['<a href="#pictures">%s</a>' % _text(flow_codes.PICTURE)] if with_picture else []
        return '<div class="nav">%s %s</div>' % (_text(flow_codes.STEP_OF % (at + 1, len(numbers))), " ".join(links))


#: Value: a picture made fit to stand in the page: its markup, and the pad states its dots draw, in PAD_MARKS's order.
InlineSvg = namedtuple("InlineSvg", "markup pads")


class SvgInliner:
    """
    Renderer: an SVG as markup that stands in the page (P949), or None. Inline, an SVG runs its scripts and its handlers,
    and an <img> does not, so it inlines only an SVG that parses and holds no DOCTYPE, whose elements are all
    `part_pictures.PLAIN_SHAPES` and whose attributes are all `PLAIN_ATTRIBUTES` (its name lowercased, as HTML reads
    it, with no namespace), and no value of which, read after the parse and lowercased, holds an `UNPLAIN_VALUES` word.
    Gradients stand too (P1450 L2): `defs`, `linearGradient`, `radialGradient` and `stop`, with `part_pictures.GRADIENT_ELEMENTS`'s
    attributes. An `id` stands on a gradient only, and only as a drawn id (`part_pictures.DRAWN_ID`, written by the
    renderer), so no picture takes an id of the page's own or a name its script reads. A `fill` or `stroke` stands with a
    `url(` only when it is exactly `url(#id)` of a gradient of the same SVG. One more element stands (P946): an `image` of `IMAGE_ATTRIBUTES` whose href is a JPEG embedded as base64, by
    `picture_check.is_embedded_jpeg`, the rule a kept picture passed. No element may stand inside a `title`. It works on its own parse: every tag loses its namespace, so the root has no xmlns and the file keeps its own, the
    comments are gone and every text stays escaped. The same SVG gives the same bytes.
    """

    def inline(self, svg):
        if "<!doctype" in svg.lower():
            return None
        try:
            root = ElementTree.fromstring(svg)
            ids = part_pictures.gradient_ids(root)
            if not all(self._plain(element, ids) for element in root.iter()) or any(
                    len(element) for element in root.iter() if element.tag == "title"):
                return None
            markup = ElementTree.tostring(root, encoding="unicode")
        except Exception:  # noqa: BLE001  a hand-edited file can hold anything: whatever it raises, the page shows an <img>
            return None
        drawn = {element.get(part_pictures.DATA_PAD) for element in root.iter()}
        return InlineSvg(markup, [state for state in PAD_MARKS if state in drawn])

    @staticmethod
    def _plain(element, ids):
        """True when `element` is a plain shape whose every attribute is allowed and holds no unplain word, or a gradient
        (`_definition`); `ids` are the SVG's gradients, which a `fill` or `stroke` may name. It drops the tag's namespace
        on the way."""
        element.tag = part_pictures.local_name(element.tag)
        if picture_check.repeated_names(element.attrib):  # HTML keeps the first of two names that are one lowercased
            return False
        if element.tag in part_pictures.GRADIENT_ELEMENTS:  # after the duplicate-name check: a repeated id is refused first
            return SvgInliner._definition(element)
        if element.tag == "image":  # P946: a kept photo, whose one href is a JPEG embedded as base64
            others = {name: value for name, value in element.attrib.items() if not picture_check.is_href(name)}
            names = all(name.lower() in part_pictures.IMAGE_ATTRIBUTES for name in others)
            return picture_check.is_embedded_jpeg(element.get("href")) and names and _plain_values(others)
        names = all(name.lower() in part_pictures.PLAIN_ATTRIBUTES for name in element.attrib)
        return element.tag in part_pictures.PLAIN_SHAPES and names and _plain_values(element.attrib, ids)

    @staticmethod
    def _definition(element):
        """True when a gradient element holds only the attributes of `GRADIENT_ELEMENTS` and the plain ones, with an `id`
        only as a drawn id, and no unplain word."""
        allowed = part_pictures.PLAIN_ATTRIBUTES + tuple(part_pictures.GRADIENT_ELEMENTS[element.tag])
        others = {name: value for name, value in element.attrib.items()
                  if not part_pictures.is_gradient_id(element.tag, name, value, part_pictures.DRAWN_ID)}
        return all(name.lower() in allowed for name in others) and _plain_values(others)


def _plain_values(attributes, ids=frozenset()):
    """True when no value, lowercased, holds an `UNPLAIN_VALUES` word, but for a `fill` or `stroke` that is exactly the
    `url(#id)` of a gradient in `ids`."""
    attributes = {name: value for name, value in attributes.items() if not part_pictures.is_gradient_paint(name, value, ids)}
    return not any(word in value.lower() for value in attributes.values() for word in part_pictures.UNPLAIN_VALUES)


def _data(phase):
    return 'data-phase="%s" data-status="%s"' % (_text(phase["phase"]), _text("none" if phase["status"] is None else phase["status"]))


def _muted_line(label, items):
    """One muted line: its label in `<strong>` and its items, comma apart, or nothing with none. The guide's SET ASIDE and
    the developer fold's DONE and LATER use it."""
    return '<p class="muted"><strong>%s</strong> %s</p>' % (_text(label), _text(", ".join(items))) if items else ""


def _fold(name, summary, body, is_open):
    """One fold (P1062): a `<details>` whose one-line summary holds the heading `summary` (markup), open when `is_open`."""
    return "\n".join(['<details class="fold" data-fold="%s"%s><summary><h2>%s</h2></summary>' % (
        name, " open" if is_open else "", summary)] + body + ["</details>"])


def _wiring_open(page):
    """True when the guide's now holds the wiring (`now.with_wiring`, `guide.with_wiring`): the page reads the fact."""
    return bool((((page.guide or {}).get("now")) or {}).get("with_wiring"))


#: The one wiring Renderer: the page's style, the wiring fold and the developer fold's records line use it.
WIRING = WiringHtmlSection()
#: The design-basis keys of the offers the page sends from a button (`flow_codes.SENDABLE`), and of the chat offers, whose
#: tell the NOW box shows under ASK_CLAUDE (P1122).
SENDABLE_KEYS = tuple("offer:" + kind for kind in flow_codes.SENDABLE)
CHAT_KEYS = tuple("offer:" + kind for kind, row in flow_codes.OFFER_KINDS.items() if row.tell)


class TitleHtmlHeading:
    """Renderer: the page's title as its one `<h1>`."""

    NAME = "title"
    KEYS = ()

    def text(self, page):
        return "<h1>%s</h1>" % _text(page.title)


class FreshHtmlLine:
    """Renderer: the freshness line (P1062) as one `<p>`."""

    NAME = "fresh"
    KEYS = ()

    def text(self, page):
        """The freshness line (P1062): the newest change of the project's files, read in the machine's zone, or the line of
        a page that knows no time. `data-written` keeps the stored time with its zone."""
        said = flow_codes.FRESH_LINE % day_and_time(page.written) if page.written else flow_codes.FRESH_NONE
        return '<p class="fresh">%s</p>' % _text(said)


class IntroHtmlLine:
    """Renderer: what the page is and how to act on it, as one `<p>`."""

    NAME = "intro"
    KEYS = ()

    def text(self, page):
        """What the page is and how to act on it (P828 step 2). The script puts the owner's sentence in its place."""
        return '<p class="intro">%s</p>' % _text(flow_codes.PAGE_INTRO)


class StationsHtmlLine:
    """
    Renderer: the station line (P1119) as one `<ol class="stations">` above the guide: one `<li>` per station the guide
    gives (`guide.stations`), in its order, with its mark (`shown_phase`, so the tick guard holds) and its plain name
    (`name`), with its note's words under it (`note_says`, the PO's "Visible
    note" of 2026-11-25; none for a note left out of every list), then spark's unbuilt steps (`guide.unbuilt`) greyed, with no
    status mark. The Perfboard station (`guide.perfboard`, P1770) comes between, dashed and with its note. Each now station is `aria-current`, which the style rings. Under the line, a caption names the now
    stations for a phone, where the names are clipped. It draws the places as given and decides nothing. No line with no
    guide, or a guide with no stations (an older page value).
    """

    NAME = "stations"
    KEYS = ("phase:*", "status:*", "unbuilt:*")

    def text(self, page):
        stations = (page.guide or {}).get("stations")
        if not stations:
            return ""
        items = [self._station(station) for station in stations] + self._perfboard(page.guide.get("perfboard"))
        items += ['<li class="unbuilt" data-unbuilt="%s"><span class="mark"></span><span class="name">%s</span>'
                  '<span class="clip"> %s</span></li>' % (_text(built["key"]), _text(built["name"]), _text(built["said"]))
                  for built in page.guide.get("unbuilt", [])]
        now = [station["name"] for station in stations if station["place"] == flow_codes.NOW_PLACE]
        caption = ['<p class="stations-now" aria-hidden="true">%s</p>' % _text(", ".join(now))] if now else []
        return "\n".join(['<ol class="stations" aria-label="%s">' % _text(flow_codes.STATIONS_LABEL)] + items + ["</ol>"] + caption)

    @staticmethod
    def _perfboard(station):
        """The Perfboard station's `<li>` (P1770), dashed by its place and with no link: this page runs no show-layout. It follows the nine and is no
        greyed step, so it has no `unbuilt` class. Nothing for a guide without it (an older page value)."""
        if not isinstance(station, dict):
            return []
        held_note = '<span class="note">%s</span>' % _text(station["note_says"]) if station.get("note_says") else ""
        return ['<li data-board="%s" data-place="%s"><span class="mark"></span><span class="name">%s</span><span class="clip">%s</span>%s</li>'
                % (_text(station["key"]), _text(station["place"]), _text(station["name"]), _text(station["said"]), held_note)]

    @staticmethod
    def _station(station):
        """One station's `<li>`: its phase and place for the style and an agent, `aria-current` when it is now, its mark, its
        name, its words for a screen reader and its note's words, if any. Every word is the guide's own (`guide.with_words`), the
        one computation that the web page reads too (P1732)."""
        current = ' aria-current="step"' if station["place"] == flow_codes.NOW_PLACE else ""
        mark = '<span class="mark" aria-hidden="true">%s</span>' % _text(station["shown_mark"]) if station["shown_mark"] else '<span class="mark"></span>'
        note = '<span class="note">%s</span>' % _text(station["note_says"]) if station["note_says"] else ""
        return '<li data-phase="%s" data-place="%s"%s>%s<span class="name">%s</span><span class="clip">%s</span>%s</li>' % (
            _text(station["phase"]), _text(station["place"]), current, mark, _text(station["name"]), _text(station["said"]), note)


class GuideHtmlSection:
    """Renderer: the guide (P977, P1062) as one `<section id="guide">`: the NOW box and the muted lines under it."""

    NAME = "guide"
    KEYS = ("phase:*", "by:*") + SENDABLE_KEYS + CHAT_KEYS

    def text(self, page):
        """The guide (P977 PR 2, P1062) in `<section id="guide">`, under the station line: the NOW box, then the simulation line
        (P1209: the free checks' state and why there is no simulation, muted only when the reading says `grey`, read with
        `guide.get`) and, muted, SET ASIDE. The station line says what is done and later (P1119), so the page draws no
        DONE or LATER line; `flow.py show` keeps them. A list with no item draws no line. Nothing with no guide, or a guide
        with no line. The script puts its panel last in it."""
        guide = page.guide
        if guide is None:
            return ""
        lines = [self._now(page),
                 self._simulation(guide.get("simulation") or {}),
                 _muted_line(flow_codes.GUIDE_SET_ASIDE, guide["set_aside"])]
        lines = [line for line in lines if line]
        return "\n".join(['<section id="guide">'] + lines + ["</section>"]) if lines else ""

    @staticmethod
    def _simulation(simulation):
        """The simulation line (P1209), grey (`muted`) where the reading says nothing more runs, else its own class."""
        if not simulation.get("line"):
            return ""
        return '<p class="%s">%s</p>' % ("muted" if simulation.get("grey") else "simulation", _text(simulation["line"]))

    def _now(self, page):
        """The NOW box (P1062): its phase and who acts, ON THE BOARD (`page.deployed`, only after a deploy), NEXT, the guide's
        sentence (over a tell, `next_words`' words, P1290), with the step link and the hooks of the sendable offer the now names
        (`sendable_now`), that offer's notes (P1180, `_note_line`), the deploy's line to type (`_run`, P1286), the chat offer's block (`_ask`)
        the design checks text and last the open questions' (`_now_line`, P1341, P1118). Gate A's row
        stands after ON THE BOARD (`_tested`, P1220). With no now, the line that says nothing is open (P1043, read with
        `.get`) and the row, or nothing."""
        now = page.guide["now"]
        if not now:
            said = page.guide.get("no_open_phase")
            lines = (['<p>%s</p>' % _text(said)] if said else []) + self._tested(page)
            return "\n".join(['<div class="now">'] + lines + ["</div>"]) if lines else ""
        lines = ["<p><strong>%s</strong></p>" % _text(now["heading"])]
        if page.deployed:
            lines.append('<p class="board"><strong>%s</strong> %s</p>' % (_text(flow_codes.ON_BOARD_LABEL), _text(page.deployed)))
        lines += self._tested(page)
        offer = sendable_now(page)
        hooks = ' data-key="%s"%s' % (_text(offer["key"]), _makes_stale(offer)) if offer else ""
        hooks += ' data-button-says="%s"' % _text(now["button_says"]) if now.get("button_says") else ""  # the sentence the owner's script puts in place of this one (P1732)
        lines.append('<p class="next"%s><strong>%s</strong> %s%s</p>' % (
            hooks, _text(flow_codes.NEXT_ACT_LABEL), _text(next_words.next_words(now)), self._step_link(page)))
        lines += [_note_line(offer)] if offer and offer.get("notes") else []
        return "\n".join(['<div class="now">'] + lines + self._run(now) + self._ask(now) + self._now_line(now, "design_checks", "design-checks") + self._now_line(now, "open_questions_on_page", "open-questions") + ["</div>"])

    @staticmethod
    def _tested(page):
        """Gate A's row (P1220), under ON THE BOARD, or under the line that says nothing is open: its label in bold and the
        guide's `gate_a.says`, as `flow.py show` prints it. [] when the guide holds no `gate_a` or holds null: it decides nothing."""
        gate_a = page.guide.get("gate_a")
        return ['<p class="tested"><strong>%s</strong> %s</p>' % (_text(flow_codes.TESTED_LABEL), _text(gate_a["says"]))] if gate_a else []

    @staticmethod
    def _run(now):
        """The deploy's line to type (P1286, `now.command`, read with `.get`), under NEXT and before the chat offer's block:
        LINE_TO_TYPE_LABEL in bold and the line in a code box, where the owner's script puts Copy; or, with no line, the
        sentence `now.no_command`, muted. Nothing on every other now."""
        if now.get("command"):
            return ['<div class="run"><strong>%s</strong> <code>%s</code></div>' % (_text(flow_codes.LINE_TO_TYPE_LABEL), _text(now["command"]))]
        return ['<p class="muted">%s</p>' % _text(now["no_command"])] if now.get("no_command") else []

    @staticmethod
    def _ask(now):
        """The block of the chat offer the guide's now names (P1122, `now.chat_offer`, read with `.get`), under NEXT: the head
        ASK_CLAUDE in bold, never a button, and the offer's tell in a code box, which a person selects from disk. `data-key`
        is the hook where the owner's script puts Copy; no `data-makes-stale`, so nothing on it sends. Nothing with no chat
        offer, or a key with no tell."""
        tell = next_words.tell_of(now)
        if not tell:
            return []
        return ['<div class="ask" data-key="%s"><strong>%s</strong> <code>%s</code></div>' % (
            _text(now["chat_offer"]), _text(flow_codes.ASK_CLAUDE), _text(tell))]

    @staticmethod
    def _now_line(now, key, cls):
        """NOW's plain last line of the box, `now[key]` read with `.get`: the design checks text (P1341, `design_checks`, the chat's words) and the open questions'
        (P1118, `open_questions_on_page`, the core's page words), as drawn: the page writes no sentence. Nothing while the guide holds none."""
        return ['<p class="%s">%s</p>' % (cls, _text(now[key]))] if now.get(key) else []

    @staticmethod
    def _step_link(page):
        """The link to the first wiring step, when the guide's now holds the wiring and the page holds steps."""
        now, wiring = page.guide["now"], page.wiring
        if now.get("steps") and wiring and not wiring.why_missing and wiring.steps:
            first = wiring.steps[0][0]
            return ' <a href="#step-%d">%s</a>' % (first, _text(flow_codes.ONE_AT_A_TIME % first))
        return ""



class StandsAtHtmlLine:
    """Renderer: where the project stands, as one `<p>`, for a page with no guide."""

    NAME = "stands-at"
    KEYS = ("phase:*",)

    def text(self, page):
        if page.guide is not None:  # the guide says where the project stands (P977)
            return ""
        return "<p>%s</p>" % _text(flow_codes.STANDS_AT_LINE % page.stands_at if page.stands_at else flow_codes.NOTHING_OPEN_LINE)


class PartsHtmlFold:
    """Renderer: the parts fold (P1062) as one `<details>`: the parts phase's lines and a row per sendable offer."""

    NAME = "parts"
    KEYS = ("phase:parts", "status:*") + SENDABLE_KEYS

    def text(self, page):
        """The parts fold (P1062): the parts phase's says in order (P1044's wired line first), one row per need of the
        phase's `needs` in their order (`_need`, P1135), its picks in the reading's order (`pick_need`), its `data-need` the
        script's (P1067), then the other sendable offers, the parts list and the build. Each offer is a hooked row, but the
        one on the NOW line. Open while the parts are NOW. Nothing with no parts phase and no row."""
        phase = next((each for each in page.phases if each["phase"] == flow_codes.PARTS), None)
        on_now = (sendable_now(page) or {}).get("key")
        by_need = {}
        for offer in (offer for each in page.phases for offer in each["offers"] if flow_codes.is_sendable(offer["key"]) and offer["key"] != on_now):
            by_need.setdefault(parts_reader.pick_need(offer["key"]), []).append(offer)
        if phase is None and not by_need:
            return ""
        rows = [self._need(need, by_need.get(need["need"], [])) for need in (phase or {}).get("needs") or []]
        rows = [row for row in rows if row] + [self._hooked(offer) for offer in by_need.get(None, [])]
        said = list(dict.fromkeys(phase["says"])) if phase else []  # a line the phase says for every need stands once
        body = ["<p>%s</p>" % _text(line) for line in said] + (["<ul>%s</ul>" % "\n".join(rows)] if rows else [])
        summary = _text(flow_codes.PARTS_HEADING)
        if phase:
            shown = shown_phase(phase)
            summary = "%s %s %s" % (_mark(shown), summary, _word(phase["status"], shown.word))
        return _fold("parts", summary, body, ((page.guide or {}).get("now") or {}).get("phase") == flow_codes.PARTS)

    def _need(self, need, offers):
        """A need's row (P1067, P1135): its name, the line of its picks with the tick (`picked-<need>`, which the script's
        radiogroup points at), its pick offers' rows, then its own lines, muted. Nothing for a need with none of them."""
        name = _text(need["need"])
        picked = ('<p class="picked" id="picked-%s"><span aria-hidden="true">%s</span> %s</p>' % (
            name, _text(TICK), _text(picked_sentence(need["picked"]))) if need["picked"] else "")
        picks = "<ul>%s</ul>" % "".join(self._hooked(offer) for offer in offers) if offers else ""
        said = "".join('<p class="muted">%s</p>' % _text(line) for line in need["says"])
        if not (picked or picks or said):
            return ""
        return '<li class="need" data-need="%s"><strong>%s</strong>%s%s%s</li>' % (name, name, picked, picks, said)

    @staticmethod
    def _hooked(offer):
        """A sendable offer's row: its key and `data-makes-stale` for the script, then its label alone (P1135): its effect
        stands in its Send box and in the developer fold. A pick's row says its part, with a board's own part (`part_words`,
        P1136), and what you have of it, then its notes (P1180), muted, in one line whose id (`note-<key>`) the script's
        radio names."""
        if parts_reader.pick_need(offer["key"]) is None:
            return '<li data-key="%s"%s>%s</li>' % (_text(offer["key"]), _makes_stale(offer), _text(offer["label"]))
        line = _note_line(offer) if offer["notes"] else ""
        return '<li data-key="%s"%s>%s%s</li>' % (_text(offer["key"]), _makes_stale(offer), _text(flow_codes.PICK_ROW % (part_words(offer["part"], offer.get("own_part")), offer["have"])), line)


class WiringHtmlFold:
    """Renderer: the wiring fold as one `<details>` that holds the wiring's `<section>` (`WiringHtmlSection`)."""

    NAME = "wiring"
    KEYS = ("phase:breadboard",)

    def text(self, page):
        """The wiring fold: its summary counts the steps, and it holds the wiring section."""
        if not page.wiring:
            return ""
        drawn = any(each.title == flow_codes.BREADBOARD_TITLE and each.svg for each in page.pictures)
        steps = [] if page.wiring.why_missing else page.wiring.steps
        summary = flow_codes.WIRING_STEPS[len(steps) != 1] % len(steps) if steps else flow_codes.WIRING_HEADING
        return _fold("wiring", _text(summary), [WIRING.text(page.wiring, drawn)], _wiring_open(page))


class PicturesHtmlFold:
    """Renderer: the pictures fold as one `<details>`: every picture of the page, in the order it was given them."""

    NAME = "pictures"
    KEYS = ()
    INLINER = SvgInliner()

    def text(self, page):
        """All the pictures in one fold, in the order the page was given them, or nothing when there are none."""
        if not page.pictures:
            return ""
        body = ['<section id="pictures">\n%s\n</section>' % "\n".join(self._picture(each) for each in page.pictures)]
        return _fold("pictures", _text(flow_codes.PICTURES_HEADING), body, _wiring_open(page))

    def _picture(self, picture):
        """The breadboard stands in the page when the inliner takes it, so a player finds its keys. Any other picture, and
        a breadboard it refuses, is an <img>: one SVG's <style> cannot reach another, and no script in it runs."""
        title = _text(picture.title)
        if picture.svg is None:
            return '<div class="picture"><h3>%s</h3><p>%s</p></div>' % (title, _text(picture.why_missing))
        inline = self.INLINER.inline(picture.svg) if picture.title == flow_codes.BREADBOARD_TITLE else None
        if inline:
            return '<div class="picture"><h3>%s</h3><figure class="fig" aria-label="%s">%s</figure>%s</div>' % (
                title, title, inline.markup, self._pads(inline.pads))
        data = base64.b64encode(picture.svg.encode("utf-8")).decode("ascii")
        return '<div class="picture"><h3>%s</h3><img src="data:image/svg+xml;base64,%s" alt="%s"></div>' % (title, data, title)

    @staticmethod
    def _pads(pads):
        """The legend under an inline breadboard: one line per pad state its dots draw, after the figure, so its words
        stand on the page's own ground in both themes. Nothing when it draws none."""
        if not pads:
            return ""
        return '<ul class="pads">%s</ul>' % "".join('<li><span class="sw" style="background:%s"></span>%s</li>' % (
            PAD_MARKS[state].fill, _text(PAD_MARKS[state].words)) for state in pads)


class NotesHtmlSection:
    """Renderer: the page's fixed notes, the bench note among them, as one `<section class="notes">`."""

    NAME = "notes"
    KEYS = ()

    def text(self, page):
        return '<section class="notes"><h2>Notes</h2>%s</section>' % "".join("<p>%s</p>" % _text(note) for note in page.notes)


class DeveloperHtmlFold:
    """Renderer: the developer fold (P1062) as one `<details>`, always closed and last: each phase, the marks and the records."""

    NAME = "developer"
    KEYS = ("phase:*", "status:*", "by:*", "offer:*")

    def text(self, page):
        """The developer fold (P1062), always closed and last: the guide's DONE and LATER lines (P1119, D22: every label
        `flow.py show` answers stands in the page's text), each phase, closed, with its offers' keys and effects and no hook,
        the marks, and the line that names each record whole."""
        body = ['<section id="developer">'] + [self._phase(phase) for phase in page.phases] + [self._legend()]
        body[1:1] = self._guide_lines(page.guide)  # before the phases
        if page.wiring and page.wiring.before_power:
            body.append(WIRING.before_power.records_line(page.wiring.records))
        return _fold("developer", _text(flow_codes.DEVELOPER_HEADING), body + ["</section>"], False)

    @staticmethod
    def _guide_lines(guide):
        """DONE and LATER, muted, each with its items comma apart (`_muted_line`); nothing for an empty list, or with no
        guide."""
        if guide is None:
            return []
        lines = [_muted_line(flow_codes.GUIDE_DONE, guide["done"]),
                 _muted_line(flow_codes.GUIDE_LATER, guide["later"])]
        return [line for line in lines if line]

    def _phase(self, phase):
        """A phase's section in the developer fold: its heading in a `<summary>`, its text in a `<div>`, always closed. An offer
        shows its key in `<code>`, its label, what you have of a pick's part (P1135) and its effect, then a pick's notes
        (P1180), with no hook: the page's buttons stand on NOW and in the folds."""
        shown = shown_phase(phase)
        lines = ['<section class="phase" %s>' % _data(phase),
                 "<details><summary><h2>%s %s %s</h2></summary>" % (_mark(shown), _text(phase["phase"]), _word(phase["status"], shown.word)),
                 '<div id="phase-%s">' % _text(phase["phase"]), "<p>Done by: %s</p>" % _text(phase["by"])]
        lines += ["<p>%s</p>" % _text(said) for said in phase["says"]]
        offers = ["<li><code>%s</code> %s%s: %s</li>" % (_text(offer["key"]), _text(offer["label"]), self._have(offer),
                                                      _text(" ".join([offer["effect"]] + list(offer.get("notes") or ()))))
                  for offer in phase["offers"]]
        return "\n".join(lines + (["<ul>%s</ul>" % "".join(offers)] if offers else []) + ["</div>", "</details>", "</section>"])

    @staticmethod
    def _have(offer):
        """What you have of a pick's part, after its label in the developer fold (P1135, D22: a pick on NOW keeps it on the
        page), or nothing for an offer that is no pick."""
        return " (%s)" % _text(offer["have"]) if offer.get("have") else ""

    @staticmethod
    def _legend():
        items = []
        for status, (_word, glyph) in MARKS.items():
            more = ": " + flow_codes.NOT_CHECKED_LEGEND if status is None else ""
            items.append("<li>%s %s%s</li>" % (_mark(ShownPhase(glyph, word_of(status))), _text(word_of(status)), _text(more)))
        return '<section class="legend"><h2>Marks</h2><ul>%s</ul></section>' % "".join(items)
# --- end MVP ---
