---
base_model: Qwen/Qwen2.5-Coder-1.5B-Instruct
library_name: peft
pipeline_tag: text-generation
tags:
- lora
- transformers
---

# Arduino LoRA

Local Arduino text-generation adapter. The base model is downloaded separately;
its pinned revision is recorded in `adapter_config.json`.

Run `python scripts/infer.py --prompt "Write an Arduino LED blink sketch."` or
`python scripts/serve.py` from the repository root. Both load this adapter by default.
See the root [README](../../README.md) for installation and API usage, and
[THIRD_PARTY_NOTICES](../../THIRD_PARTY_NOTICES.md) for source attribution.
