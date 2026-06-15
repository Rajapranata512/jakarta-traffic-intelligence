from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from utils.live_history import (
    default_live_history_db,
    load_live_history_summary,
    load_recent_live_snapshots,
)


DEFAULT_TASK_NAME = "JakartaTrafficLiveSnapshotCollection"
DEFAULT_LOG_NAME = "live_snapshot_collection.log"


def _serialize_datetime(value: object) -> str | None:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return None
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")


def _tail_lines(path: str | Path, limit: int = 12) -> list[str]:
    log_path = Path(path)
    if not log_path.exists():
        return []
    lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    if limit <= 0:
        return lines
    return lines[-limit:]


def _powershell_json(command: str) -> dict[str, Any]:
    powershell = (
        Path(os.environ.get("SystemRoot", r"C:\Windows"))
        / "System32"
        / "WindowsPowerShell"
        / "v1.0"
        / "powershell.exe"
    )
    if not powershell.exists():
        return {"available": False, "error": f"PowerShell tidak ditemukan di {powershell}"}

    try:
        result = subprocess.run(
            [str(powershell), "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except Exception as exc:
        return {"available": False, "error": f"Gagal memanggil PowerShell: {exc}"}

    stdout = (result.stdout or "").strip()
    stderr = (result.stderr or "").strip()
    if result.returncode != 0:
        return {
            "available": False,
            "error": stderr or stdout or f"PowerShell exit code {result.returncode}",
        }
    if not stdout:
        return {"available": False, "error": "PowerShell tidak mengembalikan payload monitor."}

    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return {"available": False, "error": f"Payload monitor PowerShell tidak valid: {exc}", "raw": stdout}

    if isinstance(payload, dict):
        payload.setdefault("available", True)
        return payload

    return {"available": False, "error": "Payload monitor PowerShell harus berbentuk object JSON."}


def get_scheduled_task_monitor(task_name: str = DEFAULT_TASK_NAME) -> dict[str, Any]:
    escaped_task_name = task_name.replace("'", "''")
    command = f"""
$ErrorActionPreference = "Stop"
$task = Get-ScheduledTask -TaskName '{escaped_task_name}' -ErrorAction SilentlyContinue
if ($null -eq $task) {{
  [pscustomobject]@{{
    available = $true
    exists = $false
    task_name = '{escaped_task_name}'
    state = $null
    last_run_time = $null
    next_run_time = $null
    last_task_result = $null
    repetition_interval = $null
    start_boundary = $null
    execute = $null
    arguments = $null
    error = $null
  }} | ConvertTo-Json -Compress -Depth 5
  exit 0
}}
$info = Get-ScheduledTaskInfo -TaskName '{escaped_task_name}' -ErrorAction SilentlyContinue
$trigger = $null
if ($task.Triggers -and $task.Triggers.Count -gt 0) {{
  $trigger = $task.Triggers[0]
}}
$action = $null
if ($task.Actions -and $task.Actions.Count -gt 0) {{
  $action = $task.Actions[0]
}}
[pscustomobject]@{{
  available = $true
  exists = $true
  task_name = $task.TaskName
  state = [string]$task.State
  last_run_time = if ($info) {{ $info.LastRunTime }} else {{ $null }}
  next_run_time = if ($info) {{ $info.NextRunTime }} else {{ $null }}
  last_task_result = if ($info) {{ [int]$info.LastTaskResult }} else {{ $null }}
  repetition_interval = if ($trigger -and $trigger.Repetition) {{ [string]$trigger.Repetition.Interval }} else {{ $null }}
  start_boundary = if ($trigger) {{ $trigger.StartBoundary }} else {{ $null }}
  execute = if ($action) {{ $action.Execute }} else {{ $null }}
  arguments = if ($action) {{ $action.Arguments }} else {{ $null }}
  error = $null
}} | ConvertTo-Json -Compress -Depth 5
"""
    payload = _powershell_json(command)
    payload["task_name"] = str(payload.get("task_name") or task_name)
    payload["exists"] = bool(payload.get("exists"))
    payload["state"] = payload.get("state")
    payload["last_run_time"] = _serialize_datetime(payload.get("last_run_time"))
    payload["next_run_time"] = _serialize_datetime(payload.get("next_run_time"))
    payload["start_boundary"] = _serialize_datetime(payload.get("start_boundary"))
    if payload.get("last_task_result") is not None:
        try:
            payload["last_task_result"] = int(payload["last_task_result"])
        except (TypeError, ValueError):
            payload["last_task_result"] = None
    return payload


def build_live_scheduler_monitor(
    db_path: str | Path,
    provider: str | None = None,
    hours: int = 24,
    recent_limit: int = 8,
    log_path: str | Path | None = None,
    tail_lines: int = 12,
    task_name: str = DEFAULT_TASK_NAME,
) -> dict[str, Any]:
    resolved_log_path = Path(log_path) if log_path else Path(db_path).resolve().parent.parent / "logs" / DEFAULT_LOG_NAME
    history_summary = load_live_history_summary(db_path, provider=provider, hours=hours)
    recent = load_recent_live_snapshots(db_path, provider=provider, limit=recent_limit)
    if not recent.empty and "fetched_at" in recent.columns:
        recent["fetched_at"] = recent["fetched_at"].map(_serialize_datetime)

    return {
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "task": get_scheduled_task_monitor(task_name=task_name),
        "history_summary": history_summary,
        "recent_snapshots": recent.where(pd.notna(recent), None).to_dict(orient="records"),
        "log_path": str(resolved_log_path),
        "log_tail": _tail_lines(resolved_log_path, limit=tail_lines),
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lihat status scheduler koleksi live snapshot beserta log dan histori terbarunya.")
    parser.add_argument("--db-path", default="")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--provider", default="ALL")
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--recent-limit", type=int, default=8)
    parser.add_argument("--tail-lines", type=int, default=12)
    parser.add_argument("--log-path", default="")
    parser.add_argument("--task-name", default=DEFAULT_TASK_NAME)
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    provider = None if str(args.provider).upper() in {"", "ALL", "AUTO"} else str(args.provider).upper()
    db_path = args.db_path or default_live_history_db(args.data_dir)
    payload = build_live_scheduler_monitor(
        db_path=db_path,
        provider=provider,
        hours=int(args.hours),
        recent_limit=int(args.recent_limit),
        log_path=args.log_path or None,
        tail_lines=int(args.tail_lines),
        task_name=args.task_name,
    )
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
