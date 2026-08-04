# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *


class ToleranceOracle(gl.Contract):
    """
    A reusable primitive for bringing a live, numeric value from the web
    on-chain with validator consensus -- without requiring validators to
    agree on a byte-for-byte identical number.

    Why this exists:
    Live web data (prices, ratings, scores, sensor readings...) drifts
    slightly every time it's fetched -- different validators fetch the
    page at slightly different moments and may get slightly different
    numbers. `gl.eq_principle.strict_eq` would reject this constantly,
    since it requires an exact match. This contract instead uses
    `gl.eq_principle.prompt_comparative`, so validators independently
    judge whether their extracted value is "close enough" to the
    leader's, under a tolerance rule set at deploy time.

    Reusable by design: any builder can deploy their own instance of
    this contract for a completely different data source just by
    passing different constructor arguments -- no code changes needed.
    e.g.:
      - source_url="https://example.com/btc-price",
        extraction_task="Extract the current BTC/USD price.",
        tolerance_principle="within 1% of each other"
      - source_url="https://example.com/product/123",
        extraction_task="Extract the average star rating (out of 5).",
        tolerance_principle="within 0.1 points of each other"
    """

    source_url: str
    extraction_task: str
    tolerance_principle: str
    last_value: str
    update_count: u32

    def __init__(self, source_url: str, extraction_task: str, tolerance_principle: str):
        self.source_url = source_url
        self.extraction_task = extraction_task
        self.tolerance_principle = tolerance_principle
        self.last_value = ""
        self.update_count = u32(0)

    @gl.public.write
    def update_value(self) -> None:
        """
        Fetches the configured page, asks an LLM to extract the numeric
        value described by `extraction_task`, and reaches validator
        consensus on it under the configured tolerance -- instead of
        requiring an exact match.
        """
        source_url = self.source_url
        extraction_task = self.extraction_task

        def fetch_and_extract() -> str:
            page_text = gl.nondet.web.render(source_url, mode="text")

            prompt = f"""
{extraction_task}

Page content:
{page_text}

Respond with ONLY the extracted numeric value.
No units, no currency symbols, no explanation -- just the number
(e.g. "42890.13"). If the value truly cannot be found, respond with
exactly: NOT_FOUND
"""
            return gl.nondet.exec_prompt(prompt).strip()

        principle = f"""
Both values below were extracted independently from the same live web
page at roughly the same time. They should be treated as equivalent if
they represent the same underlying real-world measurement, even if not
character-for-character identical.

Tolerance rule: {self.tolerance_principle}

If both values are "NOT_FOUND", treat them as equivalent.
"""

        result = gl.eq_principle.prompt_comparative(fetch_and_extract, principle)
        self.last_value = result
        self.update_count += 1

    @gl.public.view
    def get_value(self) -> str:
        """Returns the last value the network reached consensus on."""
        return self.last_value

    @gl.public.view
    def get_update_count(self) -> int:
        """Returns how many times consensus has been reached on a new value."""
        return int(self.update_count)

    @gl.public.view
    def get_config(self) -> dict:
        """Returns this instance's configuration, for transparency/reuse."""
        return {
            "source_url": self.source_url,
            "extraction_task": self.extraction_task,
            "tolerance_principle": self.tolerance_principle,
        }
