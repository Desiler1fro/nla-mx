"""After a forward pass the allocator cache goes back to the device it came from.

CUDA keeps calling torch.cuda.empty_cache() exactly as before; MPS now gets
torch.mps.empty_cache(); CPU does nothing.
"""

import torch

from nla_inference import empty_device_cache


def _record(monkeypatch, mps_available: bool) -> list[str]:
    calls: list[str] = []
    monkeypatch.setattr(torch.cuda, "empty_cache", lambda: calls.append("cuda"))
    monkeypatch.setattr(torch.mps, "empty_cache", lambda: calls.append("mps"))
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: mps_available)
    return calls


def test_cuda_devices_empty_the_cuda_cache(monkeypatch):
    calls = _record(monkeypatch, mps_available=False)
    empty_device_cache("cuda:0")
    empty_device_cache("cuda:1")
    assert calls == ["cuda", "cuda"]


def test_mps_empties_the_mps_cache_only_when_available(monkeypatch):
    calls = _record(monkeypatch, mps_available=True)
    empty_device_cache("mps")
    assert calls == ["mps"]
    calls = _record(monkeypatch, mps_available=False)
    empty_device_cache("mps")
    assert calls == []


def test_cpu_is_a_no_op(monkeypatch):
    calls = _record(monkeypatch, mps_available=True)
    empty_device_cache("cpu")
    empty_device_cache(None)
    assert calls == []
