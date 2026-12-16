# Efficient attention for long-context code

Experiments on how much of a long code context a small frozen model can actually use,
and how attention masks / trained adapters change that.

## Weeks

| Week | Branch / entry | What it contains |
|---|---|---|
| 1 | `main` / `week1/` | small model, data and interpreter |
| 2 | `main` / `week2/` | selection baselines and analyzer |
| 3 | `main` / `week3/` | frozen Qwen visibility study |
| 4 | [week4 branch](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/tree/week4) | paired counterfactuals, O2 LoRA, LCC evidence selection, four-position test |
| 5 | [week5 branch](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/tree/week5) | real-code remote evidence and selector upgrades (in progress) |

## Week 4

Start with the [Week 4 README](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/week4/week4/README.md) or the bilingual summaries:

- [Week 4 中文总结](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/week4/week4/docs/summary/WEEK4_WORK_SUMMARY_ZH.md)
- [Week 4 English summary](https://github.com/ruaruascandy/efficient_attention_for_long_context_code/blob/week4/week4/docs/summary/WEEK4_WORK_SUMMARY_EN.md)

The main adapter is tracked at `week4/results/lora_gu/adapter/`. Large run outputs and other adapter weights are not tracked.

## Reproduce Week 4

```bash
git clone -b week4 https://github.com/ruaruascandy/efficient_attention_for_long_context_code.git
cd efficient_attention_for_long_context_code/week4
# follow docs/runbooks/LAB_SETUP_ZH.md
```
