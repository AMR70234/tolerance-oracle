# ToleranceOracle

A reusable **GenLayer Intelligent Contract primitive** for bringing a live, numeric value from the web on-chain with validator consensus — without requiring validators to agree on a byte-for-byte identical number.

## The problem

Live web data (prices, star ratings, sports scores, sensor readings...) drifts slightly every time it's fetched. Different validators fetch the source page at slightly different moments and can get slightly different numbers — a price feed one second apart, a rating recalculated after one new review, etc.

GenLayer's default equivalence check, `gl.eq_principle.strict_eq`, requires validators' results to match **exactly**. For genuinely volatile web data, that's the wrong tool — it will reject legitimate updates constantly, just because the number moved a fraction between two fetches.

## The primitive

`ToleranceOracle` solves this using `gl.eq_principle.prompt_comparative` instead of `strict_eq`. Rather than requiring an identical number, each validator independently:

1. Fetches the configured page (`gl.nondet.web.render`)
2. Asks an LLM to extract the numeric value described by `extraction_task`
3. Compares its own extracted value against the leader's, judged by an LLM against a configurable **tolerance principle** (e.g. *"within 1% of each other"*, *"within 0.1 points of each other"*)

Consensus is reached on *closeness*, not *identity* — which is the correct way to model real-world, time-sensitive measurements on-chain.

## Why it's reusable

This contract has **no hardcoded data source or subject matter**. Everything domain-specific is passed in at deploy time via the constructor:

```python
def __init__(self, source_url: str, extraction_task: str, tolerance_principle: str):
```

Examples of instances the same contract code can power:

| Use case | `source_url` | `extraction_task` | `tolerance_principle` |
|---|---|---|---|
| Crypto price feed | `https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd` | "Extract the numeric USD price of bitcoin from this JSON data." | "within 1% of each other" |
| Product rating oracle | a product page | "Extract the average star rating out of 5." | "within 0.1 points of each other" |
| Weather oracle | a weather page | "Extract the current temperature in Celsius." | "within 0.5°C of each other" |

No forking, no code edits — just different constructor arguments.

> **A note on data sources:** prefer plain data endpoints (JSON APIs, simple text pages) over consumer-facing websites. Many consumer sites (e.g. coingecko.com's own HTML pages) sit behind bot-detection ("Verifying you are human") that blocks automated fetches with a 403 — that's a source-side limitation, not something this contract can work around. Public JSON APIs, like CoinGecko's own `/api/v3/` endpoints, are the reliable choice and are what this contract was tested against.

## Interface

```python
@gl.public.write
def update_value(self) -> None: ...      # fetch + reach consensus on a fresh value

@gl.public.view
def get_value(self) -> str: ...           # last agreed-upon value

@gl.public.view
def get_update_count(self) -> int: ...    # how many times consensus was reached

@gl.public.view
def get_config(self) -> dict: ...         # this instance's source/task/tolerance
```

## Deploying your own instance

1. Open [studio.genlayer.com](https://studio.genlayer.com), create a new file, paste in `tolerance_oracle.py`
2. On deploy, fill in the constructor:
   - `source_url` — a page that reliably contains the number you care about (a plain JSON/text endpoint, not a bot-protected consumer site)
   - `extraction_task` — a plain-language instruction telling the LLM what number to pull out
   - `tolerance_principle` — how close two independent extractions need to be to count as "the same"
3. Call `update_value()` to fetch and reach consensus on the first value
4. Call `get_value()` / `get_update_count()` to read the result

**Tested live** with:
```
source_url:          https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd
extraction_task:      Extract the numeric USD price of bitcoin from this JSON data.
tolerance_principle:  within 1% of each other
```
Two consecutive `update_value()` calls both reached consensus and finalized on-chain, returning `63506` and `63524` respectively — a natural, small drift between calls a few minutes apart, exactly the kind of variance `prompt_comparative` (rather than `strict_eq`) is designed to tolerate.

## Notes for reviewers

- Consensus logic: uses `gl.eq_principle.prompt_comparative`, not `strict_eq` — the core design decision this primitive exists to demonstrate.
- State design: three configuration fields set once at construction (`source_url`, `extraction_task`, `tolerance_principle`), plus two pieces of derived state (`last_value`, `update_count`).
- The tolerance itself is data, not code — the same deployed contract logic generalizes to any numeric web value a builder wants to bring on-chain.
