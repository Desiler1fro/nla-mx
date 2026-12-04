"""/health reports the reconstructor's model and mse_scale (null when it did not load), the torch
version and the reconstruction batch size."""

from types import SimpleNamespace

import torch

import server

VERBALIZER = SimpleNamespace(
    cfg=SimpleNamespace(d_model=1536),
    quantization=None,
    kv_cache_dtype=None,
    cuda_graph_max_bs=None,
    enable_torch_compile=False,
    device="cpu",
)
RECONSTRUCTOR = SimpleNamespace(fp8=False, int4=False, device="cpu", mse_scale=1.0)
SOURCE = SimpleNamespace(layer_index=18, truncated=True, fp8=False, device="cpu")
RECONSTRUCTOR_MODEL = "andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-ar"


def test_loaded_reconstructor_reports_model_and_mse_scale(monkeypatch):
    monkeypatch.setattr(server, "nla_client", VERBALIZER)
    monkeypatch.setattr(server, "nla_reconstructor", RECONSTRUCTOR)
    monkeypatch.setattr(server, "source_model", SOURCE)
    monkeypatch.setattr(server, "RECONSTRUCTOR_MODEL", RECONSTRUCTOR_MODEL)
    body = server._health_body()
    assert (body.reconstructor_model, body.mse_scale) == (RECONSTRUCTOR_MODEL, 1.0)


def test_mse_scale_is_the_reconstructor_value(monkeypatch):
    monkeypatch.setattr(server, "nla_client", VERBALIZER)
    reconstructor_7b = SimpleNamespace(**{**vars(RECONSTRUCTOR), "mse_scale": 59.86651818838306})
    monkeypatch.setattr(server, "nla_reconstructor", reconstructor_7b)
    monkeypatch.setattr(server, "source_model", SOURCE)
    assert server._health_body().mse_scale == 59.86651818838306


def test_reconstructor_not_loaded_reports_null(monkeypatch):
    monkeypatch.setattr(server, "nla_client", VERBALIZER)
    monkeypatch.setattr(server, "nla_reconstructor", None)
    monkeypatch.setattr(server, "source_model", SOURCE)
    monkeypatch.setattr(server, "RECONSTRUCTOR_MODEL", RECONSTRUCTOR_MODEL)
    body = server._health_body()
    assert (body.reconstructor_model, body.mse_scale) == (None, None)


def test_torch_version_and_batch_size_are_always_reported(monkeypatch):
    monkeypatch.setattr(server, "nla_client", None)
    monkeypatch.setattr(server, "nla_reconstructor", None)
    monkeypatch.setattr(server, "source_model", None)
    monkeypatch.setattr(server, "RECONSTRUCTION_BATCH_SIZE", 4)
    body = server._health_body()
    assert (body.torch_version, body.reconstruction_batch_size) == (torch.__version__, 4)
