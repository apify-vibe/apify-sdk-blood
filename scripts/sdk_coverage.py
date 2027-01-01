"""Check the pinned feature inventory and reproduce the coverage table offline."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


PIN = "0d11ffb2a06d813b46b3ca41b4e454c37b98f464b7f22519f90edc454d1c7c34"


def without_comments(source: str) -> str:
    return re.sub(r'r#".*?"#|"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', "", source, flags=re.DOTALL)


def calls_feature(method: str, source: str) -> bool:
    owner, _, name = method.rpartition(".")
    code = without_comments(source)
    receiver = r"\." if owner else r"\b"
    # Storage classes share method names. Identify handles from constructors and parameters.
    opener = {"Dataset": "dataset", "KeyValueStore": "key_value_store", "RequestQueue": "request_queue"}.get(owner)
    if opener:
        handles = set(re.findall(rf"\blet\s+(\w+)\s*=\s*\w+\.open_{opener}(?:_by_id|_alias)?\(", code))
        handles.update(re.findall(rf"\b(\w+)\s*:\s*{owner}\b", code))
        if not handles:
            return False
        receiver = rf"\b(?:{'|'.join(sorted(handles))})\."
    return re.search(receiver + re.escape(name) + r"\s*\(", code) is not None


def symbols(source: str) -> set[str]:
    return set(re.findall(r"^pub fn (\w+(?:\.\w+)?)\(", without_comments(source), re.MULTILINE))


def inventory(root: Path) -> tuple[str, list[str]]:
    raw = (root / "spec/sdk.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Pinned SDK inventory changed. Review upstream sources before updating the checksum.")
    spec = json.loads(raw)
    js, python = spec["javascript"], spec["python"]
    if not all(re.fullmatch(r"[a-f0-9]{40}", pin) for pin in (js, python)):
        raise ValueError("Both source versions must be full commit IDs")
    declared = set()
    for path in (root / "sdk").glob("*.blood"):
        declared.update(symbols(path.read_text()))
    bridge = (root / "integrations/scrapy/bridge.py").read_text()
    declared.update("bridge." + name for name in re.findall(r"^def (\w+)\(", bridge, re.MULTILINE))
    missing, rows = [], []
    seen = set()
    for left, right, method, test in spec["features"]:
        if left == right == "-" or (left, right, method) in seen:
            raise ValueError(f"Bad or repeated mapping for {method}")
        seen.add((left, right, method))
        path = "integrations/scrapy/test_bridge.py" if test == "scrapy" else f"sdk/tests/{test}_tests.blood"
        if test == "scrapy":
            example = (root / "integrations/scrapy/main.blood").read_text()
            witness = (root / path).read_text() if method.startswith("bridge.") else example
            tested = calls_feature(method.split(".")[-1], witness)
            if right.startswith("scrapy."):
                tested = tested and right.partition(".")[2] in bridge + witness
        else:
            code = (root / path).read_text() if (root / path).exists() else ""
            tested = re.search(r'^test "', code, re.MULTILINE) and calls_feature(method, code)
        implemented = method in declared and tested
        if not implemented:
            missing.append(method)
        status = "done" if implemented else "missing"
        rows.append(f"| {left} | {right} | `{method}` | {status} | [{test}](../{path}) |")

    if not rows:
        raise ValueError("Empty SDK feature inventory")
    introduction = f"""# SDK coverage

We compared [Apify SDK for JavaScript at {js[:7]}](https://github.com/apify/apify-sdk-js/tree/{js}/src) and [Apify SDK for Python at {python[:7]}](https://github.com/apify/apify-sdk-python/tree/{python}/src/apify). The [pinned inventory](../spec/sdk.json) groups overloads, static and instance forms, type exports and options with their operations. It covers the Actor API, supporting services, storage operations and optional request integrations.

**{len(rows) - len(missing)} of {len(rows)} mappings implemented.** A done row means the entry point exists and links to a test suite for the feature area. The guard checks the pinned digest, public declarations, matching calls in test sources and the generated table. The test suites check behavior. A row does not guarantee identical defaults, errors, third-party APIs or live platform behavior.

- BLOOD uses explicit handles and callbacks. Call tick while doing work, close the event socket yourself, and use finish for child cleanup. Named children require a trusted default store with one writer.
- Once you load pricing, Actor and Dataset writes reserve the full cost of default dataset items. Use `push_data_with_charging` to submit just the affordable prefix and bill a named event after the write succeeds.
- A missing spending limit permits charges up to the integer maximum. An explicit zero blocks paid events, as in Python. JavaScript treats zero as unlimited. `load_charging` reads `APIFY_ACTOR_PRICING_INFO` and `APIFY_CHARGED_ACTOR_EVENT_COUNTS` directly (falling through on Standby runs with empty pricing), resolves multi-tenant Actor `pricingInfos` by `startedAt <= now`, and parses decimal and scientific-notation USD amounts to six decimal places. Single-tenant runs refuse explicit tier-priced charges; multi-tenant runs bill flat and tiered events with `request_id` and skip unknown events. A local test event costs one simulated dollar.
- Use `child_save_pending` after a start. If true, retry `save_child_runs` with the same handle. Retrying an unnamed start could launch another paid run. The SDK uses the current platform credentials for child operations. Read child logs explicitly. Metamorph accepts omitted, JSON, or raw typed input. After a successful reboot or metamorph request, the SDK closes the handle, sleeps for `APIFY_METAMORPH_AFTER_SLEEP_MILLIS` (or `after_sleep_ms`), and returns control to the caller. A failed reboot keeps the handle and listeners intact.
- The SDK expects strict JSON and leaves encrypted input fields untouched. Use `listen_events` for bounded reconnection (stopping on permanent close codes) and `set_auto_reboot(false)` with `is_migrating()` to persist `event_state` before rebooting. Use `set_read_retries` for transient GET responses in the SDK transport. Use `initialize_proxy` for the password lookup and the access check of Apify Proxy. Select proxy tiers explicitly.
- Storage counters track calls per handle. Named dataset views require platform storage. The transport limits response size to 8 MiB. Keep dataset batches below 9 MB and split large reads into smaller pages. Public record URLs are unsigned.
- Request filters accept glob wildcards and bracketed BLOOD regular expressions. Save a request list position explicitly and restore it against the same source list.
- The [Scrapy bridge](../integrations/scrapy/bridge.py) runs Python plugins in a Python process. The optional Scrapy suite checks registration, logging, the runner and a request round trip through a compiled BLOOD executable.

| JavaScript feature | Python feature | Entry point | Status | Test suite |
|---|---|---|---|---|
"""
    return introduction + "\n".join(rows) + "\n", missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Update docs/coverage.md")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    expected, missing = inventory(root)
    target = root / "docs/coverage.md"
    if args.write:
        target.write_text(expected)
    if missing:
        print("Missing SDK features: " + ", ".join(sorted(set(missing))), file=sys.stderr)
        return 1
    if target.read_text() != expected:
        print("SDK matrix differs from the pinned inventory. Regenerate docs/coverage.md.", file=sys.stderr)
        return 1
    print(expected.split("**")[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
