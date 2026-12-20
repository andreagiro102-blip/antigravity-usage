"""Incremental scanner for local Google Antigravity transcripts and metadata."""

from __future__ import annotations

import json
import os
import sqlite3
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .pricing import normalize_model


def default_antigravity_dir() -> Path:
    env = os.environ.get("ANTIGRAVITY_DIR") or os.environ.get("ANTIGRAVITY_DATA_DIR")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".gemini" / "antigravity"


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts or not isinstance(ts, str):
        return None
    try:
        s = ts.strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _workspace_from_uris(raw: str | None) -> str:
    if not raw:
        return "No workspace"
    try:
        uris = json.loads(raw)
        if isinstance(uris, list) and uris:
            first = str(uris[0])
            parsed = urllib.parse.urlparse(first)
            path_str = urllib.parse.unquote(parsed.path or first)
            path_str = path_str.rstrip("/\\")
            if path_str:
                name = path_str.replace("\\", "/").split("/")[-1]
                if name:
                    return name
    except Exception:
        pass
    return "No workspace"


@dataclass(slots=True)
class TokenStep:
    conversation_id: str
    step_index: int
    timestamp: datetime
    step_type: str
    raw_model: str
    model: str
    input_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    output_tokens: int
    context_tokens: int
    is_checkpoint: bool


@dataclass
class ConversationRecord:
    conversation_id: str
    title: str = ""
    workspace: str = "No workspace"
    is_subagent: bool = False
    agent_name: str = ""
    not_fully_idle: bool = False
    started_at: datetime | None = None
    last_activity: datetime | None = None
    prompt_count: int = 0
    prompt_timestamps: list[datetime] = field(default_factory=list)
    compaction_count: int = 0
    last_model: str = "unknown"
    last_raw_model: str = ""
    steps: list[TokenStep] = field(default_factory=list)


@dataclass
class ScanResult:
    antigravity_dir: Path
    scanned_at: datetime
    conversations: dict[str, ConversationRecord]
    transcript_count: int
    step_count: int
    parse_errors: int


class AntigravityScanner:
    """Caches parsed transcripts by (mtime_ns, size) for fast live polling."""

    def __init__(self, antigravity_dir: Path | None = None) -> None:
        self.antigravity_dir = (antigravity_dir or default_antigravity_dir()).expanduser()
        self._file_cache: dict[Path, tuple[int, int, ConversationRecord, int]] = {}

    def _read_summaries_db(self) -> dict[str, dict]:
        db_path = self.antigravity_dir / "conversation_summaries.db"
        if not db_path.exists():
            return {}
        meta: dict[str, dict] = {}
        con = None
        try:
            db_uri = db_path.resolve().as_uri() + "?mode=ro"
            con = sqlite3.connect(db_uri, uri=True, timeout=2.0)
            cur = con.cursor()
            rows = cur.execute(
                """
                SELECT conversation_id, title, workspace_uris, parent_conversation_id,
                       nesting_depth, agent_name, not_fully_idle
                FROM conversation_summaries
                """
            ).fetchall()
            for cid, title, uris, parent_id, depth, agent_name, active in rows:
                meta[str(cid)] = {
                    "title": (title or "").strip(),
                    "workspace": _workspace_from_uris(uris),
                    "is_subagent": bool(parent_id) or (int(depth or 0) > 0),
                    "agent_name": (agent_name or "").strip(),
                    "not_fully_idle": bool(active),
                }
        except Exception:
            return {}
        finally:
            if con is not None:
                try:
                    con.close()
                except Exception:
                    pass
        return meta

    def _parse_transcript(self, conv_id: str, path: Path) -> tuple[ConversationRecord, int]:
        rec = ConversationRecord(conversation_id=conv_id)
        seen_steps: set[int] = set()
        errors = 0
        last_model = "unknown"
        last_raw_model = ""

        try:
            with path.open("r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        errors += 1
                        continue
                    if not isinstance(obj, dict):
                        continue

                    step_idx = obj.get("step_index")
                    if isinstance(step_idx, int):
                        if step_idx in seen_steps:
                            continue
                        seen_steps.add(step_idx)
                    else:
                        step_idx = len(seen_steps)

                    ts = _parse_iso(obj.get("created_at"))
                    if ts is not None:
                        if rec.started_at is None or ts < rec.started_at:
                            rec.started_at = ts
                        if rec.last_activity is None or ts > rec.last_activity:
                            rec.last_activity = ts

                    step_type = str(obj.get("type") or "")
                    source = str(obj.get("source") or "")

                    if step_type == "USER_INPUT" and source == "USER_EXPLICIT":
                        rec.prompt_count += 1
                        if ts is not None:
                            rec.prompt_timestamps.append(ts)

                    raw_model = obj.get("model")
                    if isinstance(raw_model, str) and raw_model.strip():
                        last_raw_model = raw_model.strip()
                        last_model = normalize_model(last_raw_model)

                    is_checkpoint = step_type == "CHECKPOINT"
                    if is_checkpoint:
                        rec.compaction_count += 1

                    inp = obj.get("input_tokens")
                    cache = obj.get("cache_read_tokens")
                    cache_write = obj.get("cache_write_tokens")
                    if cache_write is None:
                        cache_write = obj.get("cache_creation_input_tokens")
                    out = obj.get("output_tokens")

                    if (
                        (inp is not None or cache is not None or cache_write is not None or out is not None)
                        and ts is not None
                    ):
                        inp_i = max(0, int(inp or 0))
                        cache_i = max(0, int(cache or 0))
                        cw_i = max(0, int(cache_write or 0))
                        out_i = max(0, int(out or 0))
                        if inp_i == 0 and cache_i == 0 and cw_i == 0 and out_i == 0:
                            continue
                        eff_raw = raw_model.strip() if isinstance(raw_model, str) and raw_model.strip() else last_raw_model
                        eff_model = normalize_model(eff_raw) if eff_raw else last_model
                        ctx_tokens = inp_i + cache_i + cw_i
                        rec.steps.append(
                            TokenStep(
                                conversation_id=conv_id,
                                step_index=step_idx,
                                timestamp=ts,
                                step_type=step_type,
                                raw_model=eff_raw or eff_model,
                                model=eff_model,
                                input_tokens=inp_i,
                                cache_read_tokens=cache_i,
                                cache_write_tokens=cw_i,
                                output_tokens=out_i,
                                context_tokens=ctx_tokens,
                                is_checkpoint=is_checkpoint,
                            )
                        )
        except OSError:
            errors += 1

        rec.steps.sort(key=lambda s: (s.timestamp, s.step_index))
        rec.last_model = last_model
        rec.last_raw_model = last_raw_model
        return rec, errors

    def scan(self) -> ScanResult:
        brain_dir = self.antigravity_dir / "brain"
        meta_by_id = self._read_summaries_db()
        conversations: dict[str, ConversationRecord] = {}
        transcript_count = 0
        total_steps = 0
        total_errors = 0

        if brain_dir.exists() and brain_dir.is_dir():
            active_paths: set[Path] = set()
            for conv_dir in brain_dir.iterdir():
                if not conv_dir.is_dir():
                    continue
                logs_dir = conv_dir / ".system_generated" / "logs"
                t_path = logs_dir / "transcript.jsonl"
                if not t_path.exists():
                    t_path = logs_dir / "transcript_full.jsonl"
                    if not t_path.exists():
                        continue
                active_paths.add(t_path)
                transcript_count += 1
                conv_id = conv_dir.name

                try:
                    st = t_path.stat()
                    sig = (st.st_mtime_ns, st.st_size)
                except OSError:
                    continue

                cached = self._file_cache.get(t_path)
                if cached is not None and cached[0] == sig[0] and cached[1] == sig[1]:
                    base_rec, errs = cached[2], cached[3]
                else:
                    base_rec, errs = self._parse_transcript(conv_id, t_path)
                    self._file_cache[t_path] = (sig[0], sig[1], base_rec, errs)

                total_errors += errs
                total_steps += len(base_rec.steps)

                # Attach live metadata from SQLite without mutating cached step list
                meta = meta_by_id.get(conv_id, {})
                rec = ConversationRecord(
                    conversation_id=base_rec.conversation_id,
                    title=meta.get("title") or f"Session {conv_id[:8]}",
                    workspace=meta.get("workspace") or "No workspace",
                    is_subagent=bool(meta.get("is_subagent", False)),
                    agent_name=meta.get("agent_name") or "",
                    not_fully_idle=bool(meta.get("not_fully_idle", False)),
                    started_at=base_rec.started_at,
                    last_activity=base_rec.last_activity,
                    prompt_count=base_rec.prompt_count,
                    prompt_timestamps=base_rec.prompt_timestamps,
                    compaction_count=base_rec.compaction_count,
                    last_model=base_rec.last_model,
                    last_raw_model=base_rec.last_raw_model,
                    steps=base_rec.steps,
                )
                conversations[conv_id] = rec

            # Evict deleted files from cache
            stale = [p for p in self._file_cache if p not in active_paths]
            for p in stale:
                self._file_cache.pop(p, None)

        return ScanResult(
            antigravity_dir=self.antigravity_dir,
            scanned_at=datetime.now(timezone.utc),
            conversations=conversations,
            transcript_count=transcript_count,
            step_count=total_steps,
            parse_errors=total_errors,
        )
