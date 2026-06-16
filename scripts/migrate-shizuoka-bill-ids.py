#!/usr/bin/env python3
"""shizuoka-bill-* を shizuoka-{session-slug}-bill-* 形式へ移行する。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BILLS_DIR = ROOT / "data" / "bills"
SESSION_SLUG = "r8-feb-2026"
OLD_PREFIX = "shizuoka-bill-"
NEW_PREFIX = f"shizuoka-{SESSION_SLUG}-bill-"


def migrate() -> None:
    migrated = 0
    for path in sorted(BILLS_DIR.glob(f"{OLD_PREFIX}*.json")):
        old_id = path.stem
        suffix = old_id.removeprefix(OLD_PREFIX)
        new_id = f"{NEW_PREFIX}{suffix}"

        data = json.loads(path.read_text(encoding="utf-8"))
        if data["id"] != old_id:
            raise ValueError(f"{path.name}: id mismatch ({data['id']})")

        data["id"] = new_id
        for content in data.get("bill_contents", []):
            level = content.get("difficulty_level", "")
            content["id"] = f"{new_id}-content-{level}"
            content["bill_id"] = new_id
        for stance in data.get("faction_stances", []):
            faction_id = stance.get("faction_id", "")
            stance["id"] = f"{new_id}-stance-{faction_id}"
            stance["bill_id"] = new_id

        new_path = BILLS_DIR / f"{new_id}.json"
        if new_path.exists() and new_path != path:
            raise ValueError(f"target already exists: {new_path.name}")

        new_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        if new_path != path:
            path.unlink()
        migrated += 1
        print(f"{old_id} -> {new_id}")

    print(f"migrated {migrated} bills")


if __name__ == "__main__":
    migrate()
