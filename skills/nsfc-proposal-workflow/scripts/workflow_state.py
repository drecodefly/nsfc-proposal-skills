"""Save and inspect a selectable, repeatable NSFC workflow state.

Examples:
  python workflow_state.py init --state work/state.json --year 2027 --project-type 面上项目 --topic 研究主题 --stages diagnosis plan polish
  python workflow_state.py select --state work/state.json --stages policy diagnosis
  python workflow_state.py record --state work/state.json --stage policy --status completed --artifact policy.md
  python workflow_state.py show --state work/state.json
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


STAGES = ("policy", "literature", "plan", "innovation", "diagnosis", "polish")
DEPENDENTS = {
    "policy": ("literature", "plan", "innovation", "diagnosis", "polish"),
    "literature": ("plan", "innovation", "diagnosis", "polish"),
    "plan": ("innovation", "diagnosis", "polish"),
    "innovation": ("diagnosis", "polish"),
    "diagnosis": ("polish",),
    "polish": (),
}


def selected_stages(values: list[str] | tuple[str, ...]) -> list[str]:
    stages = list(values)
    if not stages or len(stages) != len(set(stages)) or any(stage not in STAGES for stage in stages):
        raise ValueError("Select one or more distinct stage names")
    return stages


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def file_info(raw: str) -> dict[str, str]:
    path = Path(raw).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Artifact is not a file: {path}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"path": str(path), "sha256": digest}


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(content)
    os.replace(temp, path)


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("schema") != 1 or not isinstance(data.get("stages"), dict):
        raise ValueError("Unsupported workflow state schema")
    return data


def parse_inputs(values: list[str]) -> dict[str, dict[str, str]]:
    result = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"Expected --input name=path, got: {value}")
        name, raw = value.split("=", 1)
        if not name.strip():
            raise ValueError("Input name must not be blank")
        result[name.strip()] = file_info(raw)
    return result


def run(args: argparse.Namespace) -> dict:
    path = args.state.expanduser().resolve()
    if args.command == "init":
        if path.exists():
            raise ValueError(f"State already exists; use show or record: {path}")
        data = {"schema": 1, "project": {"year": args.year, "type": args.project_type,
                "topic": args.topic, "simulation": args.simulation}, "created_at": stamp(),
                "updated_at": stamp(), "selected_stages": selected_stages(args.stages),
                "stages": {}, "history": []}
        save(path, data)
        return data
    data = load(path)
    if args.command == "select":
        data["selected_stages"] = selected_stages(args.stages)
        data["updated_at"] = stamp()
        data["history"].append({"event": "select", "stages": data["selected_stages"], "recorded_at": stamp()})
        save(path, data)
        return {"selected_stages": data["selected_stages"], "state": str(path)}
    if args.command == "record":
        active = data.get("selected_stages", list(STAGES))
        if args.stage not in active:
            raise ValueError(f"Stage {args.stage} is not selected; use select --stages first")
        artifact = file_info(args.artifact) if args.artifact else None
        if args.status == "completed" and artifact is None:
            raise ValueError("A completed stage requires --artifact")
        previous = data["stages"].get(args.stage, {})
        if args.status != "completed" and artifact is None and previous.get("artifact"):
            artifact = previous["artifact"]
        previous_sha = (previous.get("artifact") or {}).get("sha256")
        current_sha = (artifact or {}).get("sha256")
        changed = args.status == "completed" and current_sha != previous_sha
        revision = previous.get("revision", 0) + (1 if changed else 0)
        if args.no_invalidate and args.affects:
            raise ValueError("Use --affects or --no-invalidate, not both")
        if args.no_invalidate and not args.notes:
            raise ValueError("--no-invalidate requires --notes explaining the impact check")
        affected = [] if args.no_invalidate else (
            list(args.affects) if args.affects is not None else list(DEPENDENTS[args.stage]))
        if args.stage in affected:
            raise ValueError("A stage cannot invalidate itself")
        record = {"stage": args.stage, "status": args.status, "recorded_at": stamp(),
                  "artifact": artifact, "inputs": parse_inputs(args.input),
                  "unresolved": sorted(set(args.unresolved)), "notes": args.notes or "",
                  "revision": revision, "affected_stages": affected if changed else []}
        data["stages"][args.stage] = record
        data["history"].append(record)
        if changed:
            for later in affected:
                if later in data["stages"] and data["stages"][later]["status"] == "completed":
                    data["stages"][later]["status"] = "stale"
                    data["stages"][later]["stale_reason"] = f"{args.stage} artifact changed"
        data["updated_at"] = stamp()
        save(path, data)
        return record
    if args.command == "show":
        active = data.get("selected_stages", list(STAGES))
        summary = []
        for stage in STAGES:
            record = data["stages"].get(stage, {})
            artifact = record.get("artifact") or {}
            file_status = "none"
            if artifact:
                candidate = Path(artifact["path"])
                file_status = "missing" if not candidate.is_file() else (
                    "same" if hashlib.sha256(candidate.read_bytes()).hexdigest() == artifact["sha256"] else "changed")
            input_status = {}
            for name, source in record.get("inputs", {}).items():
                candidate = Path(source["path"])
                input_status[name] = "missing" if not candidate.is_file() else (
                    "same" if hashlib.sha256(candidate.read_bytes()).hexdigest() == source["sha256"] else "changed")
            summary.append({"stage": stage, "status": record.get("status", "pending"),
                            "selected": stage in active, "revision": record.get("revision", 0),
                            "artifact_status": file_status,
                            "input_status": input_status,
                            "unresolved": record.get("unresolved", [])})
        by_stage = {row["stage"]: row for row in summary}
        next_stage = next((stage for stage in active if by_stage[stage]["status"] != "completed" or
                           by_stage[stage]["artifact_status"] in ("missing", "changed") or
                           any(value != "same" for value in by_stage[stage]["input_status"].values())), None)
        valid = [data["stages"][stage] for stage in active if by_stage[stage]["status"] == "completed"
                 and by_stage[stage]["artifact_status"] == "same"
                 and all(value == "same" for value in by_stage[stage]["input_status"].values())]
        unresolved = max(valid, key=lambda row: row["recorded_at"])["unresolved"] if valid else []
        workflow_complete = next_stage is None
        return {"project": data["project"], "selected_stages": active, "stages": summary,
                "next_stage": next_stage,
                "unresolved": unresolved, "workflow_complete": workflow_complete,
                "note": "workflow_complete only covers selected stages; it does not mean the proposal can be submitted",
                "state": str(path)}
    raise ValueError("Unknown command")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--state", type=Path, required=True)
    init.add_argument("--year", type=int, required=True)
    init.add_argument("--project-type", required=True)
    init.add_argument("--topic", required=True)
    init.add_argument("--simulation", action="store_true")
    init.add_argument("--stages", nargs="+", choices=STAGES, default=list(STAGES))
    select = sub.add_parser("select")
    select.add_argument("--state", type=Path, required=True)
    select.add_argument("--stages", nargs="+", choices=STAGES, required=True)
    record = sub.add_parser("record")
    record.add_argument("--state", type=Path, required=True)
    record.add_argument("--stage", choices=STAGES, required=True)
    record.add_argument("--status", choices=("in_progress", "completed", "blocked"), required=True)
    record.add_argument("--artifact")
    record.add_argument("--input", action="append", default=[])
    record.add_argument("--unresolved", action="append", default=[])
    record.add_argument("--notes")
    record.add_argument("--affects", action="append", choices=STAGES,
                        help="Override the default dependent stages to recheck; repeat for each affected stage")
    record.add_argument("--no-invalidate", action="store_true",
                        help="Keep downstream stages after reviewing impact; requires --notes")
    show = sub.add_parser("show")
    show.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args), ensure_ascii=False, indent=2))
        return 0
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        print(f"State error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
