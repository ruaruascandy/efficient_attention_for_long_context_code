"""Model loading and scoring helpers for Week 5 (no top-level model loads)."""
from __future__ import annotations

from pathlib import Path

from w5_common import core

DTYPES = ("bfloat16", "float16", "float32")


def load_tokenizer(model_path: str, tokenizer_spec: str | None = None,
                   trust_remote_code: bool = False):
    """Resolve a tokenizer.

    ``tokenizer_spec == 'bundled'`` uses the Week-3 Qwen tokenizer; otherwise the
    model/tokenizer path is loaded with AutoTokenizer.  Passing the bundled
    Qwen tokenizer is the reproducible choice for Qwen-family comparisons.
    """
    if tokenizer_spec == "bundled":
        return core.load_tokenizer()
    path = model_path if tokenizer_spec in (None, "", "auto") else tokenizer_spec
    if not path:
        raise ValueError("no tokenizer path: pass --tokenizer or --model")
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(path, use_fast=True,
                                         trust_remote_code=trust_remote_code)


def load_model(model_path: str, dtype: str = "bfloat16", attn: str = "sdpa",
               adapter: str = "", device: str | None = None,
               trust_remote_code: bool = False):
    """Load a causal LM (optionally with a PEFT adapter) and return model/device/layers."""
    if not model_path or not model_path.strip():
        raise SystemExit("--model is empty; set MODEL to a local checkpoint path or HF id")
    import torch
    from transformers import AutoModelForCausalLM

    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    dtype_t = {"bfloat16": torch.bfloat16, "float16": torch.float16,
               "float32": torch.float32}[dtype]
    kwargs = {"attn_implementation": attn, "trust_remote_code": trust_remote_code}
    try:
        base = AutoModelForCausalLM.from_pretrained(model_path, dtype=dtype_t, **kwargs)
    except TypeError:
        base = AutoModelForCausalLM.from_pretrained(model_path, torch_dtype=dtype_t, **kwargs)
    base = base.to(device)
    if adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(base, adapter).to(device)
    else:
        model = base
    model.eval()
    cfg = getattr(model, "config", None)
    layers = int(getattr(cfg, "num_hidden_layers", 0) or 0)
    if not layers:
        b = model.get_base_model() if hasattr(model, "get_base_model") else model
        layers = int(getattr(getattr(b, "config", None), "num_hidden_layers", 0) or 0)
    return model, device, layers


def _base_and_parts(model):
    base = model.get_base_model() if hasattr(model, "get_base_model") else model
    transformer = getattr(base, "model", None) or getattr(base, "transformer", None)
    head = getattr(base, "lm_head", None)
    if head is None and hasattr(base, "get_output_embeddings"):
        head = base.get_output_embeddings()
    return base, transformer, head


def hidden_for(model, ids, mask_2d, device):
    """Return (hidden_states, lm_head) for a single sequence."""
    import torch

    base, transformer, head = _base_and_parts(model)
    input_ids = torch.tensor([ids], device=device) if not torch.is_tensor(ids) else ids
    kwargs = {"input_ids": input_ids, "use_cache": False}
    if mask_2d is not None:
        m = mask_2d
        if m.dim() == 2:
            m = m[None, None, :, :]
        kwargs["attention_mask"] = m
    if transformer is not None and head is not None:
        out = transformer(**kwargs)
        return out.last_hidden_state, head
    # Generic fallback for a model without the usual .model / .lm_head split.
    out = base(**kwargs, output_hidden_states=True)
    hidden = out.hidden_states[-1]
    if head is None and hasattr(base, "get_output_embeddings"):
        head = base.get_output_embeddings()
    if head is None:
        raise ValueError(f"{type(base).__name__} has no accessible output embedding/lm_head")
    return hidden, head


def digit_scores(model, ids, mask_2d, device, digit_ids) -> tuple:
    """Ten-way digit probabilities at the last position, plus margin and entropy."""
    import torch

    hidden, head = hidden_for(model, ids, mask_2d, device)
    logits = head(hidden[:, -1])[0]
    d = torch.tensor(digit_ids, device=logits.device)
    sub = logits[d].float()
    probs = torch.softmax(sub, dim=-1)
    top2 = torch.topk(probs, 2).values
    ent = float(-(probs * (probs + 1e-12).log()).sum())
    return probs.detach().cpu(), float((top2[0] - top2[1]).item()), ent


def token_nll(model, full_ids, mask_2d, ctx_len: int, target_ids, device):
    """NLL and argmax predictions for target tokens appended after ``ctx_len`` ids."""
    import torch

    if ctx_len < 1:
        raise ValueError("context has no tokens to read from")
    hidden, head = hidden_for(model, full_ids, mask_2d, device)
    start = ctx_len - 1
    end = start + len(target_ids)
    logits = head(hidden[:, start:end]).float()
    logp = torch.log_softmax(logits, dim=-1)
    targets = torch.tensor(target_ids, device=logits.device)
    nll = -logp[0].gather(1, targets[:, None]).squeeze(1)
    pred = logits.argmax(dim=-1)[0]
    return nll.detach().cpu().tolist(), pred.detach().cpu().tolist()


def greedy_tokens(model, prompt_ids, make_mask, max_new_tokens: int,
                  stop_ids, device) -> list[int]:
    """Greedy decode, rebuilding the full 4D mask at each step (no cache)."""
    import torch

    stop = {int(x) for x in stop_ids}
    generated: list[int] = []
    for _ in range(max_new_tokens):
        ids = list(prompt_ids) + generated
        mask = make_mask(len(ids))
        hidden, head = hidden_for(model, ids, mask, device)
        logits = head(hidden[:, -1])[0]
        nxt = int(logits.argmax().item())
        generated.append(nxt)
        if nxt in stop:
            break
    return generated
