# costrep-cli

Reads a token usage log (one JSON object per line) and prints per-day and
per-model cost tables. Everything is stdlib, prices live in their own file.

```json
{"model": "gpt-small", "date": "2024-05-01", "input_tokens": 1200, "output_tokens": 800}
```

```
python -m costrep.cli usage.jsonl --prices prices.json
```

`prices.json` maps model names to rates per million tokens:

```json
{"models": [{"model": "gpt-small", "input_per_million": 0.5, "output_per_million": 1.5}]}
```

Handy flags: `--format json`, `--group-by day`, `--db costs.sqlite`.

A model with no price stops the run with exit code 2 instead of guessing.

Tests: `python -m unittest discover -s tests`
