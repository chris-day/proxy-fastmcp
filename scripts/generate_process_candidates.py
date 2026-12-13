"""Offline, read-only candidate export. This never writes the governed mapping registry."""

import argparse
import asyncio
import json
from pathlib import Path

from proxy_fastmcp.config import load_config
from proxy_fastmcp.federation import Federation


async def generate(federation: Federation, max_records: int,
                   checkpoint: dict | None = None) -> dict:
    if not 1 <= max_records <= 1000:
        raise ValueError("max_records must be 1..1000")
    previous = checkpoint or {"snapshot_id": None, "next_cursor": None,
                              "records": [], "audit": []}
    records = list(previous["records"])
    audit = list(previous["audit"])
    seen = {row["business_process_id"] for row in records}
    cursor = previous["next_cursor"]
    snapshot = previous["snapshot_id"]
    seen_cursors: set[str] = set()
    while len(records) < max_records and not previous.get("complete", False):
        page = await federation.call("mdr", "list_business_processes", {
            "cursor": cursor, "limit": min(200, max_records - len(records)),
            "snapshot_id": snapshot})
        if (not page.get("complete") or page.get("errors")
                or snapshot is not None and page.get("snapshot_id") != snapshot):
            raise RuntimeError("MDR process inventory changed or is incomplete")
        snapshot = page["snapshot_id"]
        for item in page["items"]:
            identifier = item["business_process_id"]
            if identifier in seen:
                raise RuntimeError("MDR process inventory repeated a persistent ID")
            seen.add(identifier)
            result = await federation.process.resolve(identifier, item["process_revision"],
                                                      max_candidates=20, include_evidence=True)
            records.append(result)
            audit.append({"business_process_id": identifier,
                          "process_revision": item["process_revision"],
                          "status": result["status"],
                          "candidate_ids": [candidate["candidate_id"] for candidate in result["candidates"]]})
        cursor = page.get("next_cursor")
        if cursor is None:
            break
        if cursor in seen_cursors:
            raise RuntimeError("MDR process inventory cursor repeated")
        seen_cursors.add(cursor)
    return {"export_version": "1.0.0", "snapshot_id": snapshot,
            "records": records, "audit": audit, "next_cursor": cursor,
            "complete": cursor is None,
            "notice": "Candidates require independent review; no mapping was approved or written"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-records", type=int, default=1000)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    previous = json.loads(args.output.read_text()) if args.resume else None
    result = asyncio.run(generate(Federation(load_config(args.config)), args.max_records, previous))
    if args.dry_run:
        print(json.dumps({"snapshot_id": result["snapshot_id"], "record_count": len(result["records"]),
                          "next_cursor": result["next_cursor"], "complete": result["complete"]}))
        return
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(args.output)
    print(f"Wrote {len(result['records'])} candidate assessments to {args.output}")


if __name__ == "__main__":
    main()
