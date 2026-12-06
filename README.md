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
| `profiles.py`, `schemas.py` | Load tranche profiles; validate documents against `/schemas` |
