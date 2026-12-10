---
base_model: Qwen/Qwen2.5-Coder-3B-Instruct
library_name: peft
pipeline_tag: text-generation
tags:
- base_model:adapter:Qwen/Qwen2.5-Coder-3B-Instruct
- lora
- transformers
---

# O2 gold-visibility LoRA adapter

LoRA adapter for the Week-4 O2 paired-counterfactual experiment. The base model
was Qwen2.5-Coder-3B-Instruct, frozen and loaded in bf16 with sdpa. The adapter
was trained under `gold_union=64` (64-token window plus every gold definition
token global) on `week4/data/paired_train`, then evaluated on `paired_test`.

## Provenance

- **Base model:** `Qwen/Qwen2.5-Coder-3B-Instruct`.
- **Base revision:** not recorded. `adapter_config.json` contains the lab path
  `/user/HS400/yc01972/models/qwen25coder3b`; `revision` is null, so the exact
  upstream commit cannot be recovered from this card.
- **Adapter weights SHA-256:** `7cb27194db9d9816897afdf4e2e486fde8280f44e7646c67dbbb3a6c89efc15e`
  (`adapter_model.safetensors`, 7,391,728 bytes).
- **Experiment code:** Week-4 result commit `1955ec9`; metrics in `../metrics.json`.
- **Data:** `week4/data/paired_train` (288 train / 72 val rows; 360 test rows).
- **Tokenizer:** `week3/_ref/tokenizer/` (Qwen tokenizer).

## Training

| item | value |
|---|---|
| mask | `gold_union=64` |
| distances | 450, 1646, 4051 |
| rank / alpha | 8 / 16 |
| target modules | `q_proj`, `v_proj` |
| dropout | 0.0 |
| lr / batch / accumulation | 1e-4 / 1 / 4 |
| epochs | 5; epoch 1 selected |
| validation | 72/72 pairs |

## Evaluation

| condition | single | twin pairs |
|---|---:|---:|
| frozen, gold_union=64 | 25/360 | 7/180 |
| this adapter, gold_union=64 | 360/360 | 180/180 |
| this adapter, analyzer_union=64 | 360/360 | 180/180 |
| this adapter, window=64 | 89/360 | 2/180 |
| this adapter, window at 4051 | 5/120 | 0/60 |

This is the **gold_union** adapter, not the window control. It is an upper-bound visibility experiment: gold/analyzer visibility uses
annotations or a restricted synthetic analyzer and is not a deployable selector.

## Load

```python
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

base = AutoModelForCausalLM.from_pretrained(
    "Qwen/Qwen2.5-Coder-3B-Instruct", torch_dtype=torch.bfloat16,
    attn_implementation="sdpa",
)
model = PeftModel.from_pretrained(base, "week4/results/lora_gu/adapter")
tokenizer = AutoTokenizer.from_pretrained("week3/_ref/tokenizer")
```

## Scope

This adapter is a controlled probe of whether a frozen model can use a definition
that is already visible. It is not a general long-context code model and it does
not establish real-code dependency selection. Other run adapters are not tracked;
their metrics and per-item predictions are, and reevaluating them requires the lab
weights or retraining.
