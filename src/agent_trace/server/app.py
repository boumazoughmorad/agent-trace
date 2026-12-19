"""Read-only FastAPI application for local agent-trace browsing."""

from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from agent_trace import __version__
from agent_trace.adapters.antigravity import SessionRef, discover_sessions, parse_session
from agent_trace.analytics import ModelPricing, analyze_session
from agent_trace.redaction import redact_home_paths
from agent_trace.schema import Session, Step

_ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1", "[::1]", "::1"})
_PREVIEW_CHARS = 240
_MAX_LINE_COUNT_BYTES = 5 * 1024 * 1024
_MAX_BG_PARSE_BYTES = 256 * 1024
_STATIC_DIR = Path(__file__).resolve().parent.parent / "web" / "static"


def _estimate_transcript_lines(session_path: Path, size: int) -> int | None:
    """Cheaply count newline-delimited lines without parsing JSON (bounded size)."""
    if size > _MAX_LINE_COUNT_BYTES:
        return None
    if session_path.is_file():
        target = session_path
    else:
        brain_logs = session_path / ".system_generated" / "logs"
        search_dir = brain_logs if brain_logs.is_dir() else session_path
        full = search_dir / "transcript_full.jsonl"
        short = search_dir / "transcript.jsonl"
        target = full if full.is_file() else short
    if not target.is_file():
        return None
    try:
        with target.open("rb") as fh:
            return sum(1 for line in fh if line.strip())
    except OSError:
        return None


def _make_opaque_id(path: Path) -> str:
    return hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:16]


def _host_is_allowed(host_header: str) -> bool:
    if not host_header:
        return False
    value = host_header.strip().lower()
    if value.startswith("["):
        end = value.find("]")
        hostname = value[: end + 1] if end != -1 else value
    else:
        hostname = value.split(":", 1)[0]
    return hostname in _ALLOWED_HOSTS


def _redact_obj(obj: Any, *, enabled: bool) -> Any:
    if not enabled:
        return obj
    if isinstance(obj, str):
        return redact_home_paths(obj)
    if isinstance(obj, list):
        return [_redact_obj(item, enabled=True) for item in obj]
    if isinstance(obj, dict):
        return {k: _redact_obj(v, enabled=True) for k, v in obj.items()}
    return obj


def _truncate_str(value: str | None, limit: int = _PREVIEW_CHARS) -> str | None:
    if value is None or len(value) <= limit:
        return value
    return value[:limit] + "…"


class _SessionCache:
    """In-memory LRU cache keyed by (resolved_path, mtime, size)."""

    def __init__(self, max_entries: int = 16) -> None:
        self._max_entries = max_entries
        self._items: OrderedDict[tuple[str, float, int], Session] = OrderedDict()

    def get_parsed(self, ref: SessionRef) -> Session:
        key = (str(ref.path.resolve()), ref.mtime, ref.size)
        if key in self._items:
            self._items.move_to_end(key)
            return self._items[key]
        parsed = parse_session(ref.path)
        self._items[key] = parsed
        if len(self._items) > self._max_entries:
            self._items.popitem(last=False)
        return parsed

    def peek_stats(self, ref: SessionRef) -> dict[str, Any] | None:
        key = (str(ref.path.resolve()), ref.mtime, ref.size)
        parsed = self._items.get(key)
        if parsed is None:
            return None
        return {
            "total_steps": len(parsed.steps),
            "warning_count": len(parsed.warnings),
            "format_version_hint": parsed.format_version_hint,
        }


def _stat_extra_session(path: Path) -> SessionRef | None:
    if not path.exists():
        return None
    if path.is_file():
        target = path
        session_dir = path.parent
        has_full = path.name == "transcript_full.jsonl"
    else:
        brain_logs = path / ".system_generated" / "logs"
        search_dir = brain_logs if brain_logs.is_dir() else path
        full = search_dir / "transcript_full.jsonl"
        short = search_dir / "transcript.jsonl"
        if full.is_file():
            target = full
            has_full = True
        elif short.is_file():
            target = short
            has_full = False
        else:
            return None
        session_dir = path
    try:
        st = target.stat()
    except OSError:
        return None
    return SessionRef(
        id=session_dir.name,
        variant="explicit",
        path=session_dir,
        mtime=st.st_mtime,
        size=st.st_size,
        has_full_transcript=has_full,
    )


def _step_matches_query(step: Step, query_lower: str) -> bool:
    if query_lower in step.raw_type.lower():
        return True
    if step.text and query_lower in step.text.lower():
        return True
    if step.thinking and query_lower in step.thinking.text.lower():
        return True
    for call in step.tool_calls:
        if query_lower in call.name.lower():
            return True
        if query_lower in json.dumps(call.args, default=str).lower():
            return True
    return step.tool_result is not None and query_lower in step.tool_result.output.lower()


def _step_is_error(step: Step) -> bool:
    if step.kind == "error" or step.status == "failed":
        return True
    return step.tool_result is not None and step.tool_result.exit_code not in (None, 0)


def _warnings_by_code(session: Session) -> dict[str, int]:
    counts: dict[str, int] = {}
    for w in session.warnings:
        counts[w.code] = counts.get(w.code, 0) + 1
    return dict(sorted(counts.items()))


def _serialize_step_preview(
    step: Step,
    *,
    delta_seconds: int | None,
    warn_count: int,
    redact: bool,
) -> dict[str, Any]:
    tool_names = [c.name for c in step.tool_calls]
    raw_preview = {
        "seq": step.seq,
        "segment": step.segment,
        "kind": step.kind,
        "source": step.source,
        "status": step.status,
        "raw_type": step.raw_type,
        "created_at": step.created_at,
        "delta_seconds": delta_seconds,
        "model": step.model,
        "tool_names": tool_names,
        "is_error": _step_is_error(step),
        "truncated_fields": step.truncated_fields,
        "warning_count": warn_count,
        "preview": True,
        "text": _truncate_str(step.text),
        "thinking_preview": _truncate_str(step.thinking.text) if step.thinking else None,
        "result_preview": (
            _truncate_str(step.tool_result.output) if step.tool_result is not None else None
        ),
        "exit_code": step.tool_result.exit_code if step.tool_result is not None else None,
    }
    res: dict[str, Any] = _redact_obj(raw_preview, enabled=redact)
    return res


def create_app(
    *,
    roots: Sequence[Path] | None = None,
    extra_session_paths: Sequence[Path] | None = None,
    allow_unredacted: bool = False,
    unsafe_host: bool = False,
    pricing: dict[str, ModelPricing] | None = None,
    idle_threshold_seconds: int = 300,
) -> FastAPI:
    """Create the read-only local FastAPI application."""
    app = FastAPI(title="agent-trace", docs_url=None, redoc_url=None, openapi_url=None)
    cache = _SessionCache()
    extras = tuple(extra_session_paths or ())

    def _collect_registry() -> dict[str, SessionRef]:
        registry: dict[str, SessionRef] = {}
        for ref in discover_sessions(roots=roots):
            registry[_make_opaque_id(ref.path)] = ref
        for extra in extras:
            ref_opt = _stat_extra_session(extra)
            if ref_opt is not None:
                registry[_make_opaque_id(ref_opt.path)] = ref_opt
        return registry

    def _resolve_redact(redact: bool) -> bool:
        if not redact and not allow_unredacted:
            raise HTTPException(
                status_code=403,
                detail="Unredacted responses require starting server with --allow-unredacted.",
            )
        return redact

    def _get_ref_or_404(session_id: str) -> SessionRef:
        ref = _collect_registry().get(session_id)
        if ref is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return ref

    @app.middleware("http")
    async def host_check_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if not unsafe_host and not _host_is_allowed(request.headers.get("host", "")):
            return JSONResponse(status_code=403, content={"detail": "Disallowed Host header"})
        return await call_next(request)

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/v1/sessions")
    def list_sessions() -> dict[str, Any]:
        registry = _collect_registry()
        items: list[dict[str, Any]] = []
        to_warm: list[SessionRef] = []
        for opaque_id, ref in sorted(
            registry.items(),
            key=lambda kv: kv[1].mtime,
            reverse=True,
        ):
            cached = cache.peek_stats(ref)
            est_steps: int | None = None
            if cached is None:
                est_steps = _estimate_transcript_lines(ref.path, ref.size)
                if ref.size <= _MAX_BG_PARSE_BYTES:
                    to_warm.append(ref)
            items.append(
                {
                    "id": opaque_id,
                    "label": ref.id,
                    "variant": ref.variant,
                    "mtime": ref.mtime,
                    "size": ref.size,
                    "has_full_transcript": ref.has_full_transcript,
                    "estimated_steps": est_steps,
                    "stats": cached,
                }
            )
        if to_warm:

            def _warm_cache(refs: list[SessionRef]) -> None:
                for r in refs[:12]:
                    try:
                        cache.get_parsed(r)
                    except OSError:
                        continue

            threading.Thread(target=_warm_cache, args=(to_warm,), daemon=True).start()
        return {"sessions": items}

    @app.get("/api/v1/sessions/{session_id}")
    def get_session(
        session_id: str,
        redact: bool = Query(default=True),
    ) -> dict[str, Any]:
        use_redact = _resolve_redact(redact)
        ref = _get_ref_or_404(session_id)
        parsed = cache.get_parsed(ref)
        payload = {
            "id": session_id,
            "label": ref.id,
            "variant": ref.variant,
            "harness": parsed.harness,
            "format_version_hint": parsed.format_version_hint,
            "started_at": parsed.started_at,
            "ended_at": parsed.ended_at,
            "total_steps": len(parsed.steps),
            "warnings_by_code": _warnings_by_code(parsed),
            "warnings": [w.model_dump() for w in parsed.warnings],
            "artifacts": [a.model_dump() for a in parsed.artifacts],
            "background_tasks": [t.model_dump() for t in parsed.background_tasks],
        }
        res: dict[str, Any] = _redact_obj(payload, enabled=use_redact)
        return res

    @app.get("/api/v1/sessions/{session_id}/steps")
    def list_steps(
        session_id: str,
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=500),
        kind: str | None = Query(default=None),
        tool: str | None = Query(default=None),
        q: str | None = Query(default=None),
        errors_only: bool = Query(default=False),
        redact: bool = Query(default=True),
    ) -> dict[str, Any]:
        use_redact = _resolve_redact(redact)
        ref = _get_ref_or_404(session_id)
        parsed = cache.get_parsed(ref)
        report = analyze_session(parsed, idle_threshold_seconds=idle_threshold_seconds)
        deltas = {e.seq: e.delta_seconds for e in report.timeline.entries}
        warn_counts: dict[int, int] = {}
        for w in parsed.warnings:
            if w.step_seq is not None:
                warn_counts[w.step_seq] = warn_counts.get(w.step_seq, 0) + 1

        q_lower = q.strip().lower() if q else ""
        filtered: list[Step] = []
        for step in parsed.steps:
            if kind and step.kind != kind:
                continue
            if tool and not any(c.name == tool for c in step.tool_calls):
                continue
            if errors_only and not _step_is_error(step):
                continue
            if q_lower and not _step_matches_query(step, q_lower):
                continue
            filtered.append(step)

        page = filtered[offset : offset + limit]
        return {
            "total": len(filtered),
            "offset": offset,
            "limit": limit,
            "steps": [
                _serialize_step_preview(
                    s,
                    delta_seconds=deltas.get(s.seq),
                    warn_count=warn_counts.get(s.seq, 0),
                    redact=use_redact,
                )
                for s in page
            ],
        }

    @app.get("/api/v1/sessions/{session_id}/steps/{seq}")
    def get_step_detail(
        session_id: str,
        seq: int,
        redact: bool = Query(default=True),
    ) -> dict[str, Any]:
        use_redact = _resolve_redact(redact)
        ref = _get_ref_or_404(session_id)
        parsed = cache.get_parsed(ref)
        target_step = next((s for s in parsed.steps if s.seq == seq), None)
        if target_step is None:
            raise HTTPException(status_code=404, detail="Step not found")

        paired_results: list[dict[str, Any]] = []
        by_seq = {s.seq: s for s in parsed.steps}
        for call in target_step.tool_calls:
            if call.paired_step_seq is not None and call.paired_step_seq in by_seq:
                rs = by_seq[call.paired_step_seq]
                paired_results.append(
                    {
                        "seq": rs.seq,
                        "name": call.name,
                        "tool_result": rs.tool_result.model_dump() if rs.tool_result else None,
                    }
                )

        step_warnings = [w.model_dump() for w in parsed.warnings if w.step_seq == seq]
        payload = target_step.model_dump()
        payload["preview"] = False
        payload["paired_results"] = paired_results
        payload["warnings"] = step_warnings
        res: dict[str, Any] = _redact_obj(payload, enabled=use_redact)
        return res

    @app.get("/api/v1/sessions/{session_id}/analysis")
    def get_analysis(
        session_id: str,
        redact: bool = Query(default=True),
    ) -> dict[str, Any]:
        use_redact = _resolve_redact(redact)
        ref = _get_ref_or_404(session_id)
        parsed = cache.get_parsed(ref)
        report = analyze_session(
            parsed,
            idle_threshold_seconds=idle_threshold_seconds,
            pricing=pricing,
            redact_home=use_redact,
        )
        return report.model_dump()

    if _STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(str(_STATIC_DIR / "index.html"))

    return app
