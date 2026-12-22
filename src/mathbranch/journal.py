"""Append-only hash chain plus a manifest for all public run artifacts."""
import hashlib
import json
from pathlib import Path


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def append(directory, record):
    path = Path(directory) / "journal.jsonl"
    previous = read(directory)
    record = {"id": len(previous) + 1, "previous": previous[-1]["hash"] if previous else "0" * 64, **record}
    record["hash"] = digest(record)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()
    return record


def read(directory):
    path = Path(directory) / "journal.jsonl"
    if not path.exists():
        return []
    records, previous = [], "0" * 64
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        unhashed = {k: v for k, v in row.items() if k != "hash"}
        if row["id"] != len(records) + 1 or row["previous"] != previous or digest(unhashed) != row["hash"]:
            raise ValueError("journal integrity check failed")
        records.append(row)
        previous = row["hash"]
    return records


def seal(directory):
    root = Path(directory)
    hashes = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(root.rglob("*")) if p.is_file() and p.name != "manifest.json"}
    (root / "manifest.json").write_text(json.dumps({"algorithm": "sha256", "files": hashes}, indent=2), encoding="utf-8")


def verify_files(directory):
    root = Path(directory)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    actual_paths = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and p.name != "manifest.json"}
    if actual_paths != set(manifest["files"]):
        raise ValueError("run file set changed")
    for name, expected in manifest["files"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"artifact integrity failure: {name}")
    return len(manifest["files"])
