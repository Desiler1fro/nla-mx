"""/health reports the effective compute dtype of each loaded model, and null for one not loaded."""

from types import SimpleNamespace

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
DTYPES = {"verbalizer": "bfloat16", "reconstructor": "bfloat16", "source": "float32"}


def test_loaded_models_report_their_dtype(monkeypatch):
    monkeypatch.setattr(server, "nla_client", VERBALIZER)
    monkeypatch.setattr(server, "nla_reconstructor", RECONSTRUCTOR)
    monkeypatch.setattr(server, "source_model", SOURCE)
    monkeypatch.setattr(server, "_model_dtypes", dict(DTYPES))
    body = server._health_body()
    assert (body.verbalizer_dtype, body.reconstructor_dtype, body.source_dtype) == (
        "bfloat16",
        "bfloat16",
        "float32",
    )


def test_models_not_loaded_report_null(monkeypatch):
    monkeypatch.setattr(server, "nla_client", None)
    monkeypatch.setattr(server, "nla_reconstructor", None)
    monkeypatch.setattr(server, "source_model", None)
    monkeypatch.setattr(server, "_model_dtypes", dict(DTYPES))
    body = server._health_body()
    assert (body.verbalizer_dtype, body.reconstructor_dtype, body.source_dtype) == (None, None, None)
