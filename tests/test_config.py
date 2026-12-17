from pathlib import Path

import pytest

from proxy_fastmcp.config import load_config


def write_config(tmp_path: Path, *, host: str = "0.0.0.0", mdr_url: str = "https://example.test:8446/mcp") -> Path:
    (tmp_path / "cert.pem").write_text("certificate")
    (tmp_path / "key.pem").write_text("key")
    path = tmp_path / "config.toml"
    path.write_text(
        f'''[server]
host = "{host}"
port = 8448
mcp_path = "/mcp"

[server.tls]
certfile = "cert.pem"
keyfile = "key.pem"

[upstreams]
mdr = "{mdr_url}"
ecore = "https://example.test:8443/mcp"
'''
    )
    return path


def test_load_config_resolves_tls_files_and_bind_address(tmp_path: Path) -> None:
    config = load_config(write_config(tmp_path))
    assert config.service_name == "proxy-fastmcp"
    assert config.startup_heartbeat_seconds == 15.0
    assert config.host == "0.0.0.0"
    assert config.port == 8448
    assert config.certfile == tmp_path / "cert.pem"
    assert config.upstreams["mdr"] == "https://example.test:8446/mcp"
    assert config.capability_namespaces == "legacy"
    assert config.capability_manifest_files == {}
    assert config.enforce_native_contracts is True


def test_capability_manifest_pin_and_dual_mode(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text() +
                    '\n[capabilities]\nnamespaces = "dual"\n'
                    '[capabilities.manifests.mdr]\nfile = "mdr/release-manifest.json"\n'
                    f'sha256 = "{"a" * 64}"\n')
    settings = load_config(path)
    assert settings.capability_namespaces == "dual"
    assert settings.capability_manifest_files["mdr"] == tmp_path / "mdr/release-manifest.json"
    assert settings.capability_manifest_digests["mdr"] == "a" * 64


@pytest.mark.parametrize("setting", ['namespaces = "future"',
                                      '[capabilities.manifests.unknown]\nfile = "x"\nsha256 = "' + 'a' * 64 + '"'])
def test_rejects_invalid_capability_config(tmp_path: Path, setting: str) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text() + '\n[capabilities]\n' + setting + '\n')
    with pytest.raises(ValueError, match="capabilities"):
        load_config(path)


def test_configured_service_name(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace("[server]\n", '[server]\nservice_name = "iso20022-proxy"\n'))
    assert load_config(path).service_name == "iso20022-proxy"


@pytest.mark.parametrize("value, expected", [("0.25", 0.25), ('"never"', None)])
def test_configured_startup_heartbeat(tmp_path: Path, value: str, expected: float | None) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace("[server]\n", f"[server]\nstartup_heartbeat_seconds = {value}\n"))
    assert load_config(path).startup_heartbeat_seconds == expected


@pytest.mark.parametrize("value", ["0", "-1", '"disabled"', "true"])
def test_rejects_invalid_startup_heartbeat(tmp_path: Path, value: str) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace("[server]\n", f"[server]\nstartup_heartbeat_seconds = {value}\n"))
    with pytest.raises(ValueError, match="server.startup_heartbeat_seconds"):
        load_config(path)


@pytest.mark.parametrize("name", ["", "bad:name", "bad\nname", "x" * 65])
def test_rejects_invalid_service_name(tmp_path: Path, name: str) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace("[server]\n", f"[server]\nservice_name = {name!r}\n"))
    with pytest.raises(ValueError, match="server.service_name"):
        load_config(path)


@pytest.mark.parametrize("url", ["http://example.test/mcp", "https://example.test/mcp?x=1", "https://user:pass@example.test/mcp"])
def test_rejects_unsafe_upstream_url(tmp_path: Path, url: str) -> None:
    with pytest.raises(ValueError, match="upstreams.mdr"):
        load_config(write_config(tmp_path, mdr_url=url))


def test_rejects_missing_tls_file(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    (tmp_path / "key.pem").unlink()
    with pytest.raises(ValueError, match="server.tls.keyfile"):
        load_config(path)


def test_rejects_invalid_bind_address(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="server.host"):
        load_config(write_config(tmp_path, host="all"))


def test_optional_plantuml_config(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text() + 'plantuml = "https://example.test:8445/mcp"\n')
    assert load_config(path).upstreams["plantuml"] == "https://example.test:8445/mcp"


@pytest.mark.parametrize("line", [
    'plantuml = ""',
    'plantuml = "http://example.test/mcp"',
    'plantuml = "https://example.test/mcp?bad=1"',
    'unknown = "https://example.test/mcp"',
])
def test_rejects_invalid_optional_upstream(tmp_path: Path, line: str) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text() + line + "\n")
    with pytest.raises(ValueError):
        load_config(path)
