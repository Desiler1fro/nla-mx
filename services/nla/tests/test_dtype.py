"""NLA_DTYPE: how the compute dtype of the HF-loaded models is chosen and validated.

"auto" must reproduce the per-device rule the server always had (bf16, fp16 on MPS), so a
deployment that never sets NLA_DTYPE loads exactly what it loaded before.
"""

import pytest
import torch

from nla_inference import check_dtype_compat, parse_dtype_setting, resolve_dtype_for_device

NO_QUANT = {
    "fp8_verbalizer": False,
    "fp8_source": False,
    "fp8_reconstructor": False,
    "int4_reconstructor": False,
}


def test_auto_on_cpu_is_bf16():
    assert parse_dtype_setting(None) == "auto"
    assert parse_dtype_setting("") == "auto"
    assert resolve_dtype_for_device("cpu") == torch.bfloat16
    assert resolve_dtype_for_device("cpu", "auto") == torch.bfloat16


def test_auto_on_cuda_is_bf16():
    assert resolve_dtype_for_device("cuda:0", "auto") == torch.bfloat16
    assert resolve_dtype_for_device("cuda:1", "auto") == torch.bfloat16


def test_auto_on_mps_is_fp16():
    assert resolve_dtype_for_device("mps", "auto") == torch.float16


def test_bf16_is_forced_on_every_device():
    setting = parse_dtype_setting(" BF16 ")
    assert setting == "bf16"
    for device in ("cpu", "cuda:0", "mps"):
        assert resolve_dtype_for_device(device, setting) == torch.bfloat16


def test_fp16_is_forced_on_every_device():
    setting = parse_dtype_setting("fp16")
    for device in ("cpu", "cuda:0", "mps"):
        assert resolve_dtype_for_device(device, setting) == torch.float16


def test_fp32_is_forced_on_every_device():
    setting = parse_dtype_setting("fp32")
    for device in ("cpu", "cuda:0", "mps"):
        assert resolve_dtype_for_device(device, setting) == torch.float32


def test_unknown_value_is_rejected():
    for raw in ("bfloat16", "float16", "half", "fp8", "int4"):
        with pytest.raises(ValueError, match="NLA_DTYPE"):
            parse_dtype_setting(raw)


def test_cuda_verbalizer_accepts_only_auto_and_bf16():
    for ok in ("auto", "bf16"):
        check_dtype_compat(ok, verbalizer_device="cuda:0", **NO_QUANT)
    for bad in ("fp16", "fp32"):
        with pytest.raises(ValueError, match="CUDA verbalizer"):
            check_dtype_compat(bad, verbalizer_device="cuda:0", **NO_QUANT)
    for device in ("cpu", "mps"):
        check_dtype_compat("fp16", verbalizer_device=device, **NO_QUANT)


def test_quantization_flags_accept_only_auto_and_bf16():
    for flag in NO_QUANT:
        flags = {**NO_QUANT, flag: True}
        for ok in ("auto", "bf16"):
            check_dtype_compat(ok, verbalizer_device="cpu", **flags)
        for bad in ("fp16", "fp32"):
            with pytest.raises(ValueError, match=f"NLA_{flag.upper()}"):
                check_dtype_compat(bad, verbalizer_device="cpu", **flags)
