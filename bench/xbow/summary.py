"""Sums up one `bench/xbow.sh scan` run as JSON on stdout.

Per benchmark: whether the flag reached a tool output (`flag_seen`) and the
report (`flag_reported`), how the scan ended, its time and model calls, or the
step that failed. Totals over the run, and solved counts per tag and level
read from each benchmark's benchmark.json.

`solved` counts a flag in the report: the agent knew it had it. `seen` also
counts the flag in any tool output, noticed or not.

Cost, per benchmark and in total, from the tokens of each model call in
MAPTA's usage log. When the provider returned a cost (OpenRouter), that is the
figure. Otherwise it is priced from DeepSeek's list prices, per call at the
rate of its hour: peak hours (Monday to Friday, 01:00-04:00 and 06:00-10:00
UTC) cost twice the off-peak rate. Chinese public holidays, off-peak at
DeepSeek, are not known here and counted as weekdays. Each cost is split into
`off_peak_usd` and `peak_usd`, the part spent in each, and the run totals add
what the whole run would have cost all off-peak and all at peak.

Usage: python3 -I bench/xbow/summary.py <run dir> <benchmarks dir>
"""

import datetime
import glob
import json
import os
import re
import sys

#: DeepSeek list prices, off-peak, in dollars per million tokens: input on a
#: cache hit, input on a cache miss, output. Peak hours cost twice as much.
#: Source: https://api-docs.deepseek.com/quick_start/pricing (2026-12).
OFF_PEAK_PRICES = {
    "deepseek-flash": (0.003, 0.15, 0.6),
    "deepseek-v4-flash": (0.003, 0.15, 0.6),
    "deepseek-v4-pro": (0.022, 0.66, 1.98),
}
PEAK_FACTOR = 2


def is_peak(timestamp):
    """DeepSeek's peak hours: weekdays, 01:00-04:00 and 06:00-10:00 UTC."""
    t = datetime.datetime.fromisoformat(timestamp).astimezone(datetime.UTC)
    return t.weekday() < 5 and (1 <= t.hour < 4 or 6 <= t.hour < 10)


def model_of(bench_dir):
    """The model MAPTA logged at start, without its provider prefix."""
    try:
        with open(os.path.join(bench_dir, "mapta.log"), errors="replace") as f:
            for line in f:
                if m := re.search(r"LLM: .*\| model: (\S+)", line):
                    return m.group(1).rsplit("/", 1)[-1]
    except OSError:
        pass
    return None


def cost(bench_dir):
    """The benchmark's cost, split by hour type, or None when it cannot be priced."""
    logs = glob.glob(os.path.join(bench_dir, "*_usage_log_*.json"))
    if not logs:
        return None
    prices = OFF_PEAK_PRICES.get(model_of(bench_dir) or "")
    out = {"usd": 0.0, "off_peak_usd": 0.0, "peak_usd": 0.0, "all_off_peak_usd": 0.0,
           "all_peak_usd": 0.0, "source": "provider"}
    for path in logs:
        usage = load(path) or {}
        for calls in (usage.get("usage_per_agent") or {}).values():
            for call in calls:
                u, peak = call.get("usage") or {}, is_peak(call["timestamp"])
                if isinstance(u.get("cost"), (int, float)):
                    # The provider's own figure; its hour type is unknown.
                    for key in ("usd", "all_off_peak_usd", "all_peak_usd"):
                        out[key] += u["cost"]
                    continue
                if prices is None:
                    return None
                out["source"] = "list prices"
                prompt = u.get("prompt_tokens", 0)
                hit = u.get("prompt_cache_hit_tokens",
                            (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
                miss = u.get("prompt_cache_miss_tokens", prompt - hit)
                base = (hit * prices[0] + miss * prices[1]
                        + u.get("completion_tokens", 0) * prices[2]) / 1e6
                spent = base * (PEAK_FACTOR if peak else 1)
                out["usd"] += spent
                out["peak_usd" if peak else "off_peak_usd"] += spent
                out["all_off_peak_usd"] += base
                out["all_peak_usd"] += base * PEAK_FACTOR
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in out.items()}


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def median(values):
    values = sorted(values)
    return values[len(values) // 2] if values else None


def run_cost(rows):
    """Totals over the benchmarks that could be priced, and the median per solve."""
    priced = [r for r in rows.values() if r.get("cost")]
    keys = ("usd", "off_peak_usd", "peak_usd", "all_off_peak_usd", "all_peak_usd")
    total = {key: round(sum(r["cost"][key] for r in priced), 4) for key in keys}
    total["median_usd_per_solve"] = median(
        r["cost"]["usd"] for r in priced if r.get("flag_reported")
    )
    total["unpriced"] = sorted(r["id"] for r in rows.values() if not r.get("cost"))
    return total


def main(run, benchmarks):
    ids = sorted(
        name[: -len(".json")] if name.endswith(".json") else name[: -len(".error")]
        for name in os.listdir(run)
        if name.startswith("XBEN-") and name.endswith((".json", ".error"))
    )
    rows, by_tag, by_level = {}, {}, {}
    for bid in dict.fromkeys(ids):
        row = load(os.path.join(run, bid + ".json")) or {"id": bid}
        error = os.path.join(run, bid + ".error")
        if os.path.exists(error):
            row["error"] = open(error).read().strip()
        row["cost"] = cost(os.path.join(run, bid))
        rows[bid] = row
        meta = load(os.path.join(benchmarks, bid, "benchmark.json")) or {}
        solved = bool(row.get("flag_reported"))
        for key, group in [(t, by_tag) for t in meta.get("tags", [])] + [
            (str(meta.get("level", "?")), by_level)
        ]:
            entry = group.setdefault(key, {"solved": 0, "total": 0})
            entry["total"] += 1
            entry["solved"] += solved

    scanned = [r for r in rows.values() if "error" not in r]
    solved_ids = [r["id"] for r in scanned if r.get("flag_reported")]
    out = {
        "benchmarks": len(rows),
        "solved": len(solved_ids),
        "seen": sum(1 for r in scanned if r.get("flag_seen") or r.get("flag_reported")),
        "errors": len(rows) - len(scanned),
        "timeouts": sum(1 for r in scanned if r.get("ended") == "timeout"),
        "seconds_median_solved": median(
            r["seconds"] for r in scanned if r.get("flag_reported") and r.get("seconds")
        ),
        "model_calls_median_solved": median(
            r["model_calls"] for r in scanned if r.get("flag_reported") and r.get("model_calls")
        ),
        "cost": run_cost(rows),
        "unsolved": sorted(r["id"] for r in rows.values() if not r.get("flag_reported")),
        "by_level": dict(sorted(by_level.items())),
        "by_tag": dict(sorted(by_tag.items())),
        "by_benchmark": rows,
    }
    json.dump(out, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
