"""Export the validated proxy capability seed as a versioned candidate bundle."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tomllib

from proxy_fastmcp.capabilities import DATA, CapabilityRegistry
from proxy_fastmcp.config import Config


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    dummy = Config("0.0.0.0", 8448, "/mcp", Path("/tmp/cert"), Path("/tmp/key"),
                   {"mdr": "https://mdr.example/mcp", "ecore": "https://ecore.example/mcp",
                    "plantuml": "https://plantuml.example/mcp"})
    registry = CapabilityRegistry(dummy)
    rows = [registry.records[("proxy", name)] for name in sorted(
        native for owner, native in registry.records if owner == "proxy")]
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    capability_file = output / "capabilities.json"
    capability_file.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=root))
    manifest = {"owner": "proxy", "contract_version": "2.0.0",
                "package_version": project["version"], "git_revision": revision,
                "worktree_dirty": dirty, "capability_count": len(rows),
                "capabilities_sha256": sha(capability_file),
                "schema_sha256": sha(DATA / "capability.schema.json"),
                "provider_digests": {owner: sha(DATA / owner / "release-manifest.json")
                                     for owner in ("mdr", "ecore", "plantuml")}}
    manifest_file = output / "release-manifest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (output / "SHA256SUMS").write_text(
        f"{sha(capability_file)}  capabilities.json\n{sha(manifest_file)}  release-manifest.json\n")
    print(json.dumps({"output_dir": str(output), "capabilities": len(rows),
                      "manifest_sha256": sha(manifest_file)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
