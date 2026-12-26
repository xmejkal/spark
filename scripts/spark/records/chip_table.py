"""
Facts about each chip that a board rule reads (P809): the rows of `data/chips.json`, read here and nowhere else.

Each fact is cited to ESP-IDF v5.5.1. `adc2_used_by_wifi`: `board_rules.adc2_role_problems` reads it, and a board
whose chip shares ADC2 with Wi-Fi names the `adc2_unusable_with_wifi` role. `adc2_oneshot_supported` and `adc2_gpio`
(P813, the ESP32-C3): `board_rules.adc2_unread_gpio` reads them, and the pin assigner gives the chip's ADC2 pins no
adc. P990: `wifi`, `bluetooth_le` and `ieee802154`, the chip's radios (RADIOS), cited to its kept soc_caps.h:
`board_records.onboard_functions` offers each for a need. P1013: `wifi_band`, the band of the chip's Wi-Fi in words,
cited to its datasheet: `board_records` adds it to the chip's Wi-Fi function as `band`, which only the shown words
read. A lookup follows the reader rule in `outcomes`: a chip the table lacks or holds as null is NONE_RECORDED. It has no
row in test_outcomes' READERS, because it reads no file that may be absent: `load` reads the shipped table, a required
thing, and raises.
"""

import functools
import json
import types
from dataclasses import dataclass
from pathlib import Path

from platform_base.core import outcomes

FILE = Path(__file__).resolve().parents[3] / "data" / "chips.json"

#: The radio facts a chip may hold (P990), in the order `radios` gives them. board_rules.RADIO_FUNCTIONS gives each its words.
RADIOS = ("wifi", "bluetooth_le", "ieee802154")


@dataclass(frozen=True)
class ChipFact:
    """Value: one fact of one chip. RECORDED holds `value` (True or False); NONE_RECORDED holds no value."""

    state: str
    value: bool = None
    why = None  # the reader rule's field: a lookup in a loaded table is never NOT_CHECKED


@dataclass(frozen=True)
class ChipTable:
    """Value: the table's facts by chip, read only. Built from the file's `chips` object, or from a dict in a test."""

    chips: types.MappingProxyType

    @classmethod
    def from_dict(cls, chips):
        """The table of a `chips` object: chip -> {fact name -> {value, cites}}."""
        return cls(types.MappingProxyType(dict(chips)))

    def adc2_used_by_wifi(self, chip):
        """Whether `chip` shares ADC2 with Wi-Fi, as a ChipFact; NONE_RECORDED for a chip the table lacks or holds as
        null, and for a chip that is no string."""
        return self._flag(chip, "adc2_used_by_wifi")

    def adc2_oneshot_supported(self, chip):
        """Whether ESP-IDF reads `chip`'s ADC2 in oneshot mode, as a ChipFact; NONE_RECORDED as `adc2_used_by_wifi`."""
        return self._flag(chip, "adc2_oneshot_supported")

    def adc2_gpio(self, chip):
        """The GPIO numbers of `chip`'s ADC2, a tuple, or None when the table holds no fact: it lacks the chip or the
        fact, or holds no list of GPIO numbers. None never means "no ADC2 pin"."""
        value = self._value(chip, "adc2_gpio")
        if isinstance(value, list) and value and all(type(gpio) is int for gpio in value):
            return tuple(value)
        return None

    def radios(self, chip):
        """The names in RADIOS whose fact of `chip` is true, in RADIOS order (P990). () for a chip the table lacks, a chip
        that is no string, or a fact that is absent, null or false. () never means "no radio"."""
        return tuple(name for name in RADIOS if self._value(chip, name) is True)

    def wifi_band(self, chip):
        """The band of `chip`'s Wi-Fi in words, such as "2.4 GHz" (P1013), or None when the table holds no fact: it lacks
        the chip or the fact, or holds no words. None never means "no band"."""
        value = self._value(chip, "wifi_band")
        return value if isinstance(value, str) and value.strip() else None

    def _flag(self, chip, name):
        value = self._value(chip, name)
        return ChipFact(outcomes.RECORDED, value) if isinstance(value, bool) else ChipFact(outcomes.NONE_RECORDED)

    def _value(self, chip, name):
        """The value of fact `name` of `chip`, or None for a chip the table lacks, a chip that is no string, no fact."""
        fact = self.chips.get(chip, {}).get(name) if isinstance(chip, str) else None
        return fact.get("value") if isinstance(fact, dict) else None


@functools.lru_cache(maxsize=None)
def load(path=FILE):
    """The shipped table, read once per process: every board load asks it."""
    return ChipTable.from_dict(json.loads(Path(path).read_text())["chips"])
