"""Where the server listens: --host / --port, else SERVER_HOST / SERVER_PORT, else 0.0.0.0:5009.

The default must stay 0.0.0.0:5009 so a deployment that sets nothing binds exactly as before;
a local run that should stay on loopback sets SERVER_HOST=127.0.0.1 in its .env.
"""

import pytest

from server import _serving_url, resolve_bind


def test_default_is_all_interfaces_on_5009():
    assert resolve_bind(None, None, env={}) == ("0.0.0.0", 5009)
    assert resolve_bind(None, None, env={"SERVER_HOST": "", "SERVER_PORT": " "}) == ("0.0.0.0", 5009)


def test_server_host_is_respected():
    assert resolve_bind(None, None, env={"SERVER_HOST": "127.0.0.1"}) == ("127.0.0.1", 5009)


def test_server_port_is_respected():
    assert resolve_bind(None, None, env={"SERVER_PORT": "5010"}) == ("0.0.0.0", 5010)


def test_cli_flags_win_over_the_environment():
    env = {"SERVER_HOST": "127.0.0.1", "SERVER_PORT": "5010"}
    assert resolve_bind("0.0.0.0", 6000, env=env) == ("0.0.0.0", 6000)
    assert resolve_bind(None, 6000, env=env) == ("127.0.0.1", 6000)


def test_invalid_port_is_rejected():
    for raw in ("abc", "0", "65536", "-1"):
        with pytest.raises(ValueError, match="SERVER_PORT"):
            resolve_bind(None, None, env={"SERVER_PORT": raw})


def test_banner_shows_the_bound_address(monkeypatch):
    monkeypatch.setenv("SERVER_HOST", "127.0.0.1")
    monkeypatch.setenv("SERVER_PORT", "5010")
    assert _serving_url() == "http://127.0.0.1:5010"
    monkeypatch.setenv("SERVER_HOST", "0.0.0.0")
    monkeypatch.setenv("SERVER_PORT", "5009")
    assert _serving_url() == "http://localhost:5009"
