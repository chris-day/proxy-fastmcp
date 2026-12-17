"""Validated TOML configuration for the HTTPS proxy."""

from dataclasses import dataclass
from ipaddress import ip_address
import math
from pathlib import Path
import re
import tomllib
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    mcp_path: str
    certfile: Path
    keyfile: Path
    upstreams: dict[str, str]
    mapping_registry_file: Path | None = None
    ecore_resource_map_file: Path | None = None
    service_name: str = "proxy-fastmcp"
    startup_heartbeat_seconds: float | None = 15.0
    capability_manifest_files: dict[str, Path] | None = None
    capability_manifest_digests: dict[str, str] | None = None
    capability_namespaces: str = "legacy"
    enforce_native_contracts: bool = False


def _table(parent: dict, key: str) -> dict:
    value = parent.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"{key} must be a TOML table")
    return value


def _tls_file(value: object, name: str, base: Path) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"server.tls.{name} must be a file path")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base / path
    path = path.resolve()
    if not path.is_file():
        raise ValueError(f"server.tls.{name} is not a file: {path}")
    try:
        with path.open("rb"):
            pass
    except OSError as exc:
        raise ValueError(f"server.tls.{name} is not readable: {path}") from exc
    return path


def _upstream_url(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"upstreams.{name} must be an HTTPS URL")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"upstreams.{name} has an invalid URL") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.path.startswith("/")
        or parsed.path == "/"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise ValueError(f"upstreams.{name} must be a plain HTTPS MCP URL")
    return value


def load_config(path: str | Path) -> Config:
    """Load and validate a proxy configuration file."""
    source = Path(path).expanduser().resolve()
    with source.open("rb") as file:
        data = tomllib.load(file)
    server = _table(data, "server")
    tls = _table(server, "tls")
    upstreams = _table(data, "upstreams")
    federation = data.get("federation", {})
    if not isinstance(federation, dict):
        raise ValueError("federation must be a TOML table")
    capabilities = data.get("capabilities", {})
    if not isinstance(capabilities, dict):
        raise ValueError("capabilities must be a TOML table")
    namespace_mode = capabilities.get("namespaces", "legacy")
    if namespace_mode not in ("legacy", "dual"):
        raise ValueError('capabilities.namespaces must be "legacy" or "dual"')
    manifests = capabilities.get("manifests", {})
    if not isinstance(manifests, dict) or set(manifests) - {"mdr", "ecore", "plantuml"}:
        raise ValueError("capabilities.manifests has an unknown provider")
    manifest_files: dict[str, Path] = {}
    manifest_digests: dict[str, str] = {}
    for name, entry in manifests.items():
        if not isinstance(entry, dict) or set(entry) != {"file", "sha256"}:
            raise ValueError(f"capabilities.manifests.{name} needs file and sha256")
        file, digest = entry["file"], entry["sha256"]
        if not isinstance(file, str) or not file.strip() or not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError(f"capabilities.manifests.{name} is invalid")
        candidate = Path(file).expanduser()
        if not candidate.is_absolute():
            candidate = source.parent / candidate
        manifest_files[name] = candidate.resolve()
        manifest_digests[name] = digest

    def optional_file(key: str) -> Path | None:
        value = federation.get(key)
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"federation.{key} must be a file path")
        candidate = Path(value).expanduser()
        if not candidate.is_absolute():
            candidate = source.parent / candidate
        candidate = candidate.resolve()
        if not candidate.is_file():
            raise ValueError(f"federation.{key} is not a file: {candidate}")
        return candidate

    host = server.get("host")
    if not isinstance(host, str):
        raise ValueError("server.host must be an IP address")
    try:
        ip_address(host)
    except ValueError as exc:
        raise ValueError("server.host must be an IP address") from exc

    port = server.get("port")
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("server.port must be an integer from 1 to 65535")

    mcp_path = server.get("mcp_path")
    if (
        not isinstance(mcp_path, str)
        or not mcp_path.startswith("/")
        or mcp_path == "/"
        or mcp_path.endswith("/")
        or "?" in mcp_path
        or "#" in mcp_path
    ):
        raise ValueError("server.mcp_path must be an absolute path without trailing /")

    service_name = server.get("service_name", "proxy-fastmcp")
    if not isinstance(service_name, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", service_name) is None:
        raise ValueError("server.service_name must be 1..64 letters, digits, dots, underscores, or hyphens")

    heartbeat = server.get("startup_heartbeat_seconds", 15.0)
    if heartbeat == "never":
        heartbeat = None
    elif (isinstance(heartbeat, bool) or not isinstance(heartbeat, (int, float))
          or not math.isfinite(heartbeat) or heartbeat <= 0):
        raise ValueError('server.startup_heartbeat_seconds must be a positive number or "never"')

    if not {"mdr", "ecore"} <= set(upstreams) or set(upstreams) - {"mdr", "ecore", "plantuml"}:
        raise ValueError("upstreams must contain mdr and ecore, plus optional plantuml")
    urls = {name: _upstream_url(value, name) for name, value in upstreams.items()}
    return Config(
        host=host,
        port=port,
        mcp_path=mcp_path,
        certfile=_tls_file(tls.get("certfile"), "certfile", source.parent),
        keyfile=_tls_file(tls.get("keyfile"), "keyfile", source.parent),
        upstreams=urls,
        mapping_registry_file=optional_file("mapping_registry_file"),
        ecore_resource_map_file=optional_file("ecore_resource_map_file"),
        service_name=service_name,
        startup_heartbeat_seconds=heartbeat,
        capability_manifest_files=manifest_files,
        capability_manifest_digests=manifest_digests,
        capability_namespaces=namespace_mode,
        enforce_native_contracts=True,
    )
