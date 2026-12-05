# llm-offload

**Send the boring 80% of agent work to a cheap or local LLM, and keep your expensive model for judgment.**

When I run a team of AI agents, a lot of what they do is mechanical: pull fields out of an email, tag a lead as apply/skip, summarize a long page, produce a first draft. Paying a frontier model for that is waste. `llm-offload` is a ~90-line stdlib-only CLI that pipes text to any OpenAI-compatible endpoint (llama.cpp, vLLM, llama-swap, Ollama's `/v1`, or a hosted API) and returns only the answer.

## Use

```bash
export LLM_BASE_URL=http://localhost:8080/v1
export LLM_API_KEY=...            # optional for local servers
echo "Invoice 4471 from Acme, due Jan 3, total $212.40" | python3 llm_offload.py --task extract --json \
  --system 'Return {"vendor","invoice","due","total"} as JSON'
```

Tasks map to models, so agents say *what* they need, not *which* model:

| task | default model | use for |
|---|---|---|
| `extract` | `fast` | fields out of emails and postings (`--json`) |
| `bucket` | `fast` | classify, tag, shortlist |
| `draft` | `smart` | short rewrites and first drafts |
| `general` | `smart` | other mechanical text work |

Override the map with `LLM_TASKS=tasks.json` (`{"extract": {"model": "qwen-fast", "max_tokens": 300}}`).

## Design choices

- **Fail soft.** If the backend is down it exits `2` and says so on stderr; the calling agent does the work itself.
- **Never prints the key; never logs text.** The optional `LLM_USAGE_LOG` records only token counts, so you can measure how much work you actually offloaded.
- **Rules go in the prompt.** Small models follow explicit rules well and guess poorly. Put thresholds, allow/deny lists and the output schema in the prompt.
- **Cheap output never leaves the building unreviewed.** Anything user-facing is drafted with `draft` and checked by the stronger model.

Tests (spin up a mock server): `python3 -m unittest discover -s tests`.
