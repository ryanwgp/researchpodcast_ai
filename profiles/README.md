# Interest profiles

One YAML file per tranche. The relevance filter reads these each run and merges them with Ryan's watched topics from DynamoDB (DECISIONS D11, intent 3). Format and selection logic: DECISIONS D14.

**Status: drafts 0.2.** Revised 2026-12-06 from Ryan's marks on 33 example papers (D27). Ryan edits the descriptions and keywords. Nothing here is calibrated yet.

## Fields

| Field | Purpose |
|---|---|
| `tranche`, `rank`, `slots` | Identity, priority and slots per weekly episode (handover section 4) |
| `sources` | Where candidates come from. Code uses these to fetch; the LLM never sees them as instructions |
| `description` | What Ryan cares about, in his own words. The most important field for the filter |
| `keywords` | Concepts with weights: `high`, `medium`, `low`. Labels, not numbers (handover: categories, not scores) |
| `negative_signals` | Things that make a paper less wanted, even if on-topic |
| `examples.wanted` / `examples.not_wanted` | Real papers with a one-line reason, marked by Ryan on **topic only** (D26). Anchors taste better than descriptions. **Must come from Ryan.** Never invent IDs. An entry with `verified: false` has not had its title checked yet; code must confirm it before use |
| `significance_bar` | Topical significance a paper must show to take a slot (was `quality_bar`, D26). A slow week leaves the slot empty rather than filling it. Quality is not judged here: the reader's field checklist does that |
| `selection` | Tranche-specific selection rules (ML uses mode C from D14) |

## Rules

- Keep descriptions in plain language. They go into the filter prompt as-is.
- Changes go through git so they are reviewable and reversible. The feedback loop (open question 9) will propose edits here; it does not change files silently.
- Example papers must be real and checked. A wrong example teaches the filter the wrong taste.
