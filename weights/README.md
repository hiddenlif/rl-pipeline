# Model card

<p>
  <img src="https://img.shields.io/badge/Method-LoRA%20rank%2016-257de0?style=flat&labelColor=0b1524" alt="Method LoRA rank 16">
  <img src="https://img.shields.io/badge/3B%20license-Qwen%20Research%2C%20non--commercial-e76624?style=flat&labelColor=0b1524" alt="3B license Qwen Research, non-commercial">
  <img src="https://img.shields.io/badge/7B%20license-Apache%202.0-008a17?style=flat&labelColor=0b1524" alt="7B license Apache 2.0">
</p>

**Built with Qwen.** Four LoRA adapters for the SOP review task. Each one needs its Qwen base model.

| Folder | Base model | Training | Held-out passes, of 300 | sha256 starts |
|:--|:--|:--|--:|:--|
| `sft_3b` | Qwen2.5-3B-Instruct | SFT on 620 worked examples | 71 | `5ddd2634` |
| `grpo_v1` | Qwen2.5-3B-Instruct | RL run 1 from `sft_3b`, flawed reward | 1 | `9876cf0b` |
| `grpo_v2` | Qwen2.5-3B-Instruct | RL run 2 from `sft_3b`, corrected reward | 91 | `b96c8137` |
| `sft_7b` | Qwen2.5-7B-Instruct | SFT on the same examples, 4-bit base | 145 | `07572fdb` |

All adapters are rank 16. The `train_manifest.json` in each folder records the data hashes, settings and library versions.

## Intended use

Research on reward design. `grpo_v1` is kept as a specimen of a model that learned to exploit its reward. It flags nearly every value and has no other use.

**Do not use any of these models to review real batch records.** They were trained on synthetic data. The best one fails 155 of 300 test records.

## Known failures

- `grpo_v2` favors the newer SOP revision when dates are close. It was right on 0 of 20 development records where the new revision was approved but not yet in force.
- `grpo_v2` states date comparisons that are false.
- All three 3B models often misjudge values close to a limit.

## Load one

```python
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

base = "Qwen/Qwen2.5-3B-Instruct"
tokenizer = AutoTokenizer.from_pretrained(base)
model = PeftModel.from_pretrained(AutoModelForCausalLM.from_pretrained(base), "weights/grpo_v2")
```

The weights are stored with Git LFS. Run `git lfs pull` if the `.safetensors` files look like short text files.

## License

The 3B adapters are derivatives of Qwen2.5-3B-Instruct and fall under the [Qwen Research License](LICENSE-Qwen2.5-3B.txt), which allows non-commercial use only. The 7B adapter derives from Qwen2.5-7B-Instruct, which is under [Apache 2.0](LICENSE-Qwen2.5-7B.txt). See [Notice](Notice.txt).
