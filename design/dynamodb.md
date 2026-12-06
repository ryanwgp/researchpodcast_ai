# DynamoDB design

**Status:** 0.2, 2026-12-06, MVP scope per D32 (reviewed with Ryan). Decision record: DECISIONS.md D21.

**MVP trim (D32):** the paper pool lives in `pool.sqlite` in S3, so the Paper, Alias and Consideration items and access patterns P1 to P4 are not in this table. They are kept below, struck through, as the layout to use if the pool ever moves here. Everything that more than one process writes stays here. Builds on D10 (S3 notes, DynamoDB index), D11 (requests, candidates, watched topics), D15 (ratings), D16 (digest, nothing long-form in DynamoDB), D18 (quarantine), D19 (selection history).

## How DynamoDB design differs from what you know

In a relational staging design you model the data first (entities, normal forms, mapping tables) and write whatever queries you need later; the database works out how to answer them. DynamoDB reverses that. It can only answer two kinds of question efficiently:

- **GetItem**: fetch one item by its full key.
- **Query**: fetch the items that share one partition key, optionally narrowed by a range on the sort key (`begins_with`, `between`, `>`), in sort-key order.

Anything else is a **Scan** (read the whole table), which is slow and costly at scale. There are no joins. So the design starts from the **access patterns**, the exact questions the pipeline and app will ask, and then chooses keys so that each question is one GetItem or one Query. Related items are stored together under the same partition key (an "item collection") so that one Query returns what a relational join would have assembled.

**Single-table design** puts every entity in one table, with generic key names (`PK`, `SK`) and prefixed values (`PAPER#...`, `EPISODE#...`). A **global secondary index (GSI)** is a second copy of selected items keyed differently, which gives a second way in. One "overloaded" GSI, with generic keys `GSI1PK` and `GSI1SK`, serves several access patterns because different entities put different things in it. Items that leave the GSI keys empty are not copied into it ("sparse index"), which is how "open quarantine items only" works below.

Single-table design is a recommendation, not the only reasonable choice. Five small tables would also work at this scale and would be easier to browse in the console. The case for one table here: episode and request screens each load in one Query, the pattern is what you will meet in client AWS environments, and it is the main DynamoDB skill worth learning.

## Table settings

| Setting | Value | Why |
|---|---|---|
| Table | `research-podcast` (one table) | Single-table design |
| Keys | `PK` (string), `SK` (string) | Generic, overloaded |
| GSI | `GSI1` on `GSI1PK`, `GSI1SK`, projection ALL | Time-ordered lists and the weekly candidate pool |
| Billing | On-demand | Spiky weekly load, near-zero idle cost |
| TTL attribute | `expires_at` (epoch seconds) | Rejected candidates, deep-dive candidate sets |
| Point-in-time recovery | On | Cheap at this size; the table holds ratings and history that cannot be rebuilt from S3 |
| Deletion protection | On | Terraform or a console slip cannot drop it |
| Encryption | AWS owned key (default) | No KMS cost; nothing here needs a customer key |

**Cost:** with the pool in SQLite, a few hundred writes and reads a week, well under 10 MB stored: cents a month. The SQLite pool file in S3 has versioning on, for the same reason as point-in-time recovery here.

## Access patterns

Pipeline (weekly run and deep dives):

| # | Question | Operation |
|---|---|---|
| P1 | (moved to SQLite) Have I already fetched this paper? | GetItem `PAPER#{id}` / `META` |
| P2 | (moved to SQLite) Resolve a DOI or source ID to a paper | GetItem `ALIAS#{alias}` / `ALIAS` |
| P3 | (moved to SQLite) This week's candidate pool for a tranche, strongest first | Query GSI1 `POOL#{episode}#{tranche}`, `begins_with(GSI1SK, "strong#")`, then `"possible#"` |
| P4 | (moved to SQLite) Full selection history of a paper | Query `PAPER#{id}`, `begins_with(SK, "CONS#")` |
| P5 | Latest valid note for a paper | Query `PAPER#{id}`, `begins_with(SK, "NOTE#")`, newest first, filter `status = valid` |
| P6 | Active watched topics to merge into profiles | Query `WATCH` |
| P7 | Resume a failed run: which stages are done? | Query `EPISODE#{id}`, `begins_with(SK, "RUN#")` |
| P8 | Open quarantine items | Query GSI1 `QUARANTINE#open` |
| P9 | Ratings since the last profile proposal | Query GSI1 `RATINGS`, `GSI1SK > {last_run}` |
| P10 | Notes in a tranche over a period ("what have I heard about X") | Query GSI1 `NOTES#{tranche}`, `between` dates; keyword filter in code; one Claude call over the S3 notes (D10) |

App and API:

| # | Question | Operation |
|---|---|---|
| A1 | Episode list, newest first (also builds the RSS feed) | Query GSI1 `EPISODES`, descending |
| A2 | One episode's digest screen: episode, segments, my ratings | Query `EPISODE#{id}` (one call returns META, SEG#, RATING#) |
| A3 | Rate a segment | PutItem `EPISODE#{id}` / `RATING#{seg}` (overwrite = change of mind) |
| A4 | Submit a deep-dive request | PutItem `REQUEST#{id}` / `META`, condition `attribute_not_exists(PK)` |
| A5 | My requests, newest first, with status | Query GSI1 `REQUESTS`, descending |
| A6 | Candidates for a topic request | Query `REQUEST#{id}`, `begins_with(SK, "CAND#")` |
| A7 | Pick candidates | UpdateItem request META: set `selected`, status `awaiting_selection` to `running` (conditional) |
| A8 | Watch, re-weight or stop watching a topic | Put or Update `WATCH` / `TOPIC#{slug}` |
| A9 | Paper detail (metadata, which episodes, notes) | Metadata from `pool.sqlite`; notes: Query `PAPER#{id}`, `NOTE#` prefix |
| A10 | Notification inbox, newest first (D24) | Query `INBOX`, descending |
| A11 | Register or refresh the phone's push token | PutItem `DEVICE` / `TOKEN#{hash}` |
| P11 | Unfinished runs at a retry pass or the cut-off (D23) | Query GSI1 `RUNS#unfinished` |

The app never talks to DynamoDB directly. It calls the API (Lambda), which runs these operations. That keeps credentials off the phone and lets the API enforce the status rules.

## Entities and keys

| Entity | PK | SK | GSI1PK | GSI1SK | TTL |
|---|---|---|---|---|---|
| ~~Paper~~ (SQLite) | `PAPER#{paper_id}` | `META` | | | 180 days unless shortlisted |
| ~~Alias~~ (SQLite) | `ALIAS#{doi or source_id}` | `ALIAS` | | | follows paper |
| ~~Consideration~~ (SQLite) | `PAPER#{paper_id}` | `CONS#{episode_id}#{tranche}` | `POOL#{episode_id}#{tranche}` | `{coarse_label}#{rank:03}#{paper_id}` | 90 days if `no` |
| Note index | `PAPER#{paper_id}` | `NOTE#{version}#{created_at}` | `NOTES#{tranche}` | `{created_at}#{paper_id}` | |
| Episode | `EPISODE#{episode_id}` | `META` | `RUNS#unfinished` while running, `EPISODES` once published | `{created_at}`, then `{published_at}` | |
| Segment | `EPISODE#{episode_id}` | `SEG#{nn}` | | | |
| Stage run | `EPISODE#{episode_id}` | `RUN#{stage}#{item}` | | | |
| Quarantine | `EPISODE#{episode_id}` | `QUAR#{stage}#{created_at}` | `QUARANTINE#open` (removed when resolved) | `{created_at}` | |
| Rating | `EPISODE#{episode_id}` | `RATING#{seg}` | `RATINGS` | `{rated_at}` | |
| Request | `REQUEST#{request_id}` | `META` | `REQUESTS` | `{created_at}` | |
| Candidate | `REQUEST#{request_id}` | `CAND#{nn}` | | | 7 days |
| Watched topic | `WATCH` | `TOPIC#{slug}` | | | |
| Job marker | `JOB#{job_name}` | `LAST` | | | |
| Notification | `INBOX` | `{created_at}#{event}` | | | 180 days |
| Device | `DEVICE` | `TOKEN#{token_hash}` | | | |

IDs: `paper_id` and `episode_id` follow `schemas/common.schema.json`. `request_id` is `rq-` plus a sortable time-based ID. Timestamps are ISO 8601 UTC strings, which sort correctly as text.

### Attributes (beyond the keys)

Only small, queryable fields live here. Anything long is an S3 key (D16).

- **Paper:** `source`, `version`, `title`, `primary_category`, `categories`, `published`, `intake` (weekly_fetch, deep_dive_specific, deep_dive_topic_search), `shortlisted` (bool), `metadata_s3_key` (set once shortlisted; full `paper_metadata` JSON lives in S3). Raw fetch results for the week land in S3 as one JSONL file per source and run (the "landing" layer), so nothing is lost even for papers never shortlisted.
- **Consideration** (this is the selection history, D19): `tranche`, `keyword_guard_passed`, `coarse_label`, `coarse_reason`, `rerank_rank`, `selected`, `role` (paper_role enum), `rerank_rationale`. One item per paper per episode per tranche, so a quant-ph paper weighed by both physics and brain has two items, and `selected` is true on at most one (D20).
- **Note index:** `note_s3_key`, `status` (valid, quarantined, superseded), `reader_prompt_version`, `module`, `model`, `rating_counts` (e.g. `{"supported": 2, "overclaimed": 1}`), `key_terms`, `intake`, `episode_ids`.
- **Episode:** `kind` (weekly, deepdive, rerun), `status` (see below), `missing_segments`, `cutoff_at`, `s3_prefix`, `audio_s3_key`, `duration_s`, `feed_guid`, `rating_token_hash` (D15 rating links; only the hash is stored), `selection_modes`, `cost_usd`, `request_id` for deep dives.
- **Segment:** `tranche`, `paper_ids`, `selection_mode`, `critic_verdict`, `critic_loops`, `digest_s3_key`, `script_s3_key`.
- **Stage run:** `status` (running, done, failed, quarantined), `attempts`, `started_at`, `finished_at`, `output_s3_key`, `input_tokens`, `output_tokens`, `cost_usd`, `prompt_version`.
- **Quarantine:** `stage`, `rules_failed` (e.g. V1, V11), `attempt`, `record_s3_key` (the `quarantine_record` JSON), `resolved_at`.
- **Rating:** `thumb` (up, down), `interest_tags`, `trust_tags` (kept apart, D15), `more_like_this` (bool), `paper_ids`, `rated_at`, `via` (app, show_notes_link).
- **Request:** `intent` (specific_study, topic_deep_dive, watch_topic), `input`, `focus_question`, `status`, `selected` (paper IDs), `episode_id`, `error`, `updated_at`.
- **Candidate:** `paper_id`, `title`, `published`, `snippet`, `stance` (similar_approach, different_approach, appears_to_disagree; D11 asks that dissenting papers are offered), `expires_at`.
- **Watched topic:** `phrase`, `weight` (high, medium, low, matching profile keyword levels), `tranches`, `active`, `added_at`, `source` (app, more_like_this, request).
- **Job marker:** `last_run_at`, `cursor` (e.g. last rating timestamp consumed by the monthly profile proposal).
- **Notification:** `event` (episode_published, no_episode, candidates_ready, deep_dive_ready, deep_dive_failed), `title`, `body`, `episode_id` or `request_id`, `pushed_at`, `read_at`.
- **Device:** `expo_push_token` (stored encrypted at rest like everything else; the SK holds only its hash), `platform`, `registered_at`, `last_seen_at`. Tokens Apple reports as invalid are deleted.

## State machines

Status changes are conditional writes: the update only succeeds if the item is currently in the expected state (`ConditionExpression: #status = :expected`). A second Lambda invocation, a retry, or a double tap in the app cannot move a request backwards or start it twice. This is the DynamoDB equivalent of a status check in a staging-table load.

Request: `submitted` → `searching` (topic only) → `awaiting_selection` (topic only) → `running` → `done` | `failed`. Specific-study requests skip straight from `submitted` to `running`. Watch-topic requests write a `TOPIC#` item and go straight to `done`.

Episode: `planned` → `selecting` → `reading` → `synthesizing` → `critiquing` → `scripting` → `rendering` → `published` | `notice_only` | `failed`. Single-paper deep dives skip `synthesizing`. A published episode with missing segments lists them in `missing_segments` (D23). `notice_only` means no content passed and a short notice item went to the feed instead (D24). While unfinished, the episode's `GSI1PK` is `RUNS#unfinished`, so retry passes and the Monday cut-off find it with one Query (P11); publishing moves it to `EPISODES`.

## Write order and consistency

- S3 first, then DynamoDB (D10). If the index write fails, the S3 object is an orphan that a rebuild job can index; the reverse (index pointing at nothing) never happens.
- The paper `META` put uses `attribute_not_exists(PK)` so concurrent fetchers cannot double-insert. A new arXiv version updates `version` and adds a new `NOTE#` only if the paper is re-read.
- Selecting a paper (rerank) sets `selected` on the consideration item and removes the paper's TTL in one `TransactWriteItems` call, so a selected paper can never expire.
- Rebuild: every long-form object in S3 carries the IDs needed to recreate its index item. Ratings, requests and watched topics exist only in DynamoDB, which is why point-in-time recovery is on.

## Example: one episode's item collection

```
PK                          SK                          key attributes
EPISODE#weekly-2026-12-06   META                        status=published, audio_s3_key=..., GSI1PK=EPISODES
EPISODE#weekly-2026-12-06   QUAR#reader#2026-12-06T...  rules_failed=[V1], GSI1PK=QUARANTINE#open
EPISODE#weekly-2026-12-06   RATING#01                   thumb=up, interest_tags=[great_pick]
EPISODE#weekly-2026-12-06   RATING#03                   thumb=down, trust_tags=[felt_overhyped]
EPISODE#weekly-2026-12-06   RUN#reader#arxiv:2512.0123  status=done, cost_usd=0.21
EPISODE#weekly-2026-12-06   SEG#01                      tranche=ml, paper_ids=[...], critic_verdict=approve
EPISODE#weekly-2026-12-06   SEG#02                      tranche=physics
EPISODE#weekly-2026-12-06   SEG#03                      tranche=brain
```

The app's digest screen (A2) is one Query on this partition. The `RUN#` and `QUAR#` items come back too; the API drops them, or uses `begins_with` ranges to skip them.

## Deliberately not here

- Profiles: YAML in the repo (D14), changed by pull request only (D15).
- Notes, digests, scripts, transcripts, audio, raw fetches: S3.
- Embeddings: deferred (D10). If added, S3 Vectors, keyed by `paper_id` so this table stays the index.
- Multi-user partitioning: single listener. If the app ever gained users, `PK` values would gain a `USER#` prefix; that is a migration, not a redesign.

## Open for later

- API authentication for the app (Cognito versus a signed token per device). Decide with the app's first release.
- Whether `GSI1` constant partitions (`EPISODES`, `RATINGS`, `REQUESTS`) need sharding: not at one listener's volume (DynamoDB handles about 1,000 writes a second per partition), noted because it would matter at scale.
