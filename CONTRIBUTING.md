# Contributing to `agent-trace`

Thank you for helping improve `agent-trace`!

## Development Setup

```bash
git clone https://github.com/boumazough/agent-trace.git
cd agent-trace
uv sync
```

Run checks before opening a PR:

```bash
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest -m "not local_samples"
```

## Privacy Rule (Strict)

**Never commit real session transcripts, private code, usernames, emails, tokens, or repository names.** All fixtures under `tests/fixtures/` must be hand-written and synthetic (use fake paths like `C:\Users\demo\project`).

## Adding a New Harness Adapter

1. Create `src/agent_trace/adapters/<harness>/` with:
   - `discovery.py` returning `SessionRef` objects (metadata/stat only — never read content during discovery).
   - `parser.py` returning a normalized `agent_trace.schema.Session` with tolerant handling (unknown event types → `kind="unknown"` + `extra` preserved, bad lines → `BAD_JSON_LINE`).
2. Add synthetic fixtures under `tests/fixtures/<harness>/` and document each in `tests/fixtures/README.md`.
3. Add unit tests under `tests/test_<harness>_parser.py` and verify `ruff`, `mypy`, and `pytest` pass.

## Submitting an Anonymized Fixture

1. Hand-write a minimal (<= 40 lines) synthetic JSONL reproducing the shape or edge case (never copy raw private output).
2. Document which drift/edge case it covers in `tests/fixtures/README.md`.
3. Add a targeted test asserting expected steps, fields, and warning codes.
