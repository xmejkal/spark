# Drawer

Step 1 of 8 in [the journey](../journey.md). Next: [Idea](idea.md).

**Partly.** [`/spark:drawer`](../../../commands/drawer.md) keeps what you own in your own store, never in a repository.

You say what you own in plain words. Claude writes the entries to a file and shows what would change:

```json
[
  {"label": "FireBeetle 2 ESP32-S3", "count": 1, "is": {"board": "firebeetle2-esp32s3"}},
  {"label": "red LEDs, pack of 10", "count": 10, "function": [{"does": "indicate", "what": "light"}]}
]
```

The conversation ran in walk 4, 2026-11-01, not for this page. Its entries are by hand, and the commands below ran.

```sh
python3 "$CLAUDE_PLUGIN_ROOT/scripts/parts.py" --drawer-set ../drawer.json --dry-run
```

<!-- output: run 2026-10-08, spark 0.7.0 -->
```text
  would add firebeetle-2-esp32-s3: FireBeetle 2 ESP32-S3 × 1 — is board firebeetle2-esp32s3
  would add red-leds-pack-of-10: red LEDs, pack of 10 × 10
```

Without `--dry-run` it writes them. Then the drawer lists them:

```sh
python3 "$CLAUDE_PLUGIN_ROOT/scripts/parts.py" --drawer
```

<!-- output: run 2026-11-13, spark 0.9.0 -->
```text
  firebeetle-2-esp32-s3        FireBeetle 2 ESP32-S3                             1  board firebeetle2-esp32s3
  red-leds-pack-of-10          red LEDs, pack of 10                             10  —
  2 entries
```

Your DFRobot order history can also come in from your logged-in browser, through Claude in Chrome:

- Claude drives your Chrome on dfrobot.com/account/order.
- spark's extractor reads each order page there and hands back only each line's SKU, name and count: no page text,
  address or price.
- Two things are rules Claude follows from the drawer's page, not something code enforces: it reads the order pages no
  other way (no page text, no accessibility tree, no screenshot), and it never types credentials or solves a challenge.
- The same page also lets Claude adapt the extractor when DFRobot changes its pages.

This path was not run here.

## The drawer on the web page

`python -m spark_mcp --web` serves a store screen, "Your drawer", which the home's button of the same name opens
([P1769](https://github.com/xmejkal/spark/issues/2511)). It shows spark's sentence over the drawer, a search box, the
filters All, Held, Spark knows it and Maybe owned with spark's counts, and one row per entry: its picture when spark
draws the part, its label with the entry key under it, the count, the record spark knows it as, and the projects that
hold it with what they leave free. Change sets a count; spark previews it, says what the holds leave, and writes it
only on Keep. When an entry is maybe owned, the screen asks about it once: Yes, I own it clears "maybe owned" the same
way.
