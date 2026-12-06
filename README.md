# researchpodcast_ai
## Running the tests in a container

The same image will later run the pipeline on Fargate (DECISIONS P1, D7). Requires Docker with BuildKit (Docker 23+).

```sh
docker build -t researchpodcast:dev .
docker run --rm researchpodcast:dev            # runs pytest

docker compose run --rm test                   # mounts the working tree: edits are picked up without a rebuild
docker compose run --rm test pytest -k critic  # run a subset
```

Dependencies are managed with `uv` and pinned in `uv.lock`. After changing `pyproject.toml`, run `uv lock` and rebuild.

Without Docker: `uv run --group dev pytest` (code lives in `src/researchpodcast/`, found via `pythonpath` in `pyproject.toml`).

## Pipeline code

| Module | Stage |
|---|---|
| `sources/arxiv.py` | [1] Fetch: new arXiv papers for a tranche, mapped to `paper_metadata` |
| `selection/keyword_guard.py` | Keyword guard in front of the coarse filter (D17, D20, D27) |
| `selection/coarse.py` | [2a] Coarse filter (Haiku): alignment band 0-4 per paper, V13 fallback, shortlist |
| `selection/scoring.py`, `config/selection.yaml` | Shortlist ranking: alignment x linear recency weight (D31) |
| `selection/pool.py` | Candidate pool for backlog and weekly papers, with the D31 lifecycle (in memory now; DynamoDB later) |
| `backfill.py` | One-off backlog harvest: fetch 91 days in chunks, guard, score alignment, add to the pool (D31) |
| `selection/rerank.py` | [2b] Rerank and slot selection (Sonnet), exploration weeks |
| `selection/pipeline.py` | One tranche end to end: guard, coarse, shortlist, rerank, selection recorded on each paper |
| `stages/structured.py` | Shared model-call loop: parse, schema, rules, retry with errors, quarantine (D18) |
| `validation/rules.py` | Named rules (V8, V13, V14 so far) |
| `models.py`, `config/models.yaml` | Model per stage and prices (D8), cost tracking against the run ceiling (D30) |
| `profiles.py`, `schemas.py` | Load tranche profiles; validate documents against `/schemas` |

Model calls go through a small `ModelClient` interface. Tests use a scripted fake (and a fake SDK object for `anthropic_client.py`), so they make no network calls and cost nothing. `anthropic_client.AnthropicClient` is the real client: Messages API for single calls, Message Batches (half price) for the coarse pass's first attempts, prompt caching on the system prompt, effort per stage from `config/models.yaml`. It reads `ANTHROPIC_API_KEY` from the environment.
