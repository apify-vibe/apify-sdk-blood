"""Check the pinned feature inventory and reproduce the coverage table offline."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


PIN = "f9f8d341589b95f8a358d7fdaed3860e821fea4ec683646fd062925f5a22d3d6"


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
- Use push_data_with_charging for automatic per-item tracking. The immutable push_data path writes without updating the in-memory counters. Restore flat pay-per-event prices, a finite budget and counts with load_charging, or supply prices and the remaining budget in millionths of a dollar. The manager returns a snapshot.
- The SDK caps submissions at the affordable count, including zero, and reserves ambiguous requests until you reconcile them. Upstream SDKs can submit one extra item to trigger termination. Tier prices and sub-microdollar charges require application handling.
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
