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
    assert config.host == "0.0.0.0"
    assert config.port == 8448
    assert config.certfile == tmp_path / "cert.pem"
    assert config.upstreams["mdr"] == "https://example.test:8446/mcp"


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
