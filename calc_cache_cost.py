#!/usr/bin/env python3
"""Zero-dependency OpenAI & Anthropic prompt-cache billing calculator."""
import argparse
import json


def calc_openai(usage: dict, in_price: float, out_price: float, cache_read_factor: float, multiplier: float):
    prompt_total = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details") or {}
    cached = int(details.get("cached_tokens") or 0)
    uncached = max(0, prompt_total - cached)
    output_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)

    uncached_cost = (uncached / 1_000_000) * in_price * multiplier
    cached_cost = (cached / 1_000_000) * in_price * cache_read_factor * multiplier
    output_cost = (output_tokens / 1_000_000) * out_price * multiplier
    total = uncached_cost + cached_cost + output_cost
    return {
        "protocol": "openai",
        "uncached_input_tokens": uncached,
        "cached_input_tokens": cached,
        "output_tokens": output_tokens,
        "cache_hit_ratio": round(cached / prompt_total, 4) if prompt_total else 0.0,
        "uncached_cost": round(uncached_cost, 6),
        "cached_cost": round(cached_cost, 6),
        "output_cost": round(output_cost, 6),
        "total_cost": round(total, 6),
    }


def calc_anthropic(usage: dict, in_price: float, out_price: float, cache_write_factor: float, cache_read_factor: float, multiplier: float):
    uncached = int(usage.get("input_tokens") or 0)
    cache_write = int(usage.get("cache_creation_input_tokens") or 0)
    cache_read = int(usage.get("cache_read_input_tokens") or 0)
    output_tokens = int(usage.get("output_tokens") or 0)
    total_in = uncached + cache_write + cache_read

    uncached_cost = (uncached / 1_000_000) * in_price * multiplier
    write_cost = (cache_write / 1_000_000) * in_price * cache_write_factor * multiplier
    read_cost = (cache_read / 1_000_000) * in_price * cache_read_factor * multiplier
    output_cost = (output_tokens / 1_000_000) * out_price * multiplier
    total = uncached_cost + write_cost + read_cost + output_cost
    return {
        "protocol": "anthropic",
        "uncached_input_tokens": uncached,
        "cache_write_tokens": cache_write,
        "cache_read_tokens": cache_read,
        "output_tokens": output_tokens,
        "cache_hit_ratio": round(cache_read / total_in, 4) if total_in else 0.0,
        "uncached_cost": round(uncached_cost, 6),
        "cache_write_cost": round(write_cost, 6),
        "cache_read_cost": round(read_cost, 6),
        "output_cost": round(output_cost, 6),
        "total_cost": round(total, 6),
    }


def main():
    parser = argparse.ArgumentParser(description="Reconcile OpenAI / Anthropic prompt-cache API billing.")
    parser.add_argument("--protocol", choices=["openai", "anthropic"], required=True)
    parser.add_argument("--input-price", type=float, required=True, help="Base input price per 1M tokens")
    parser.add_argument("--output-price", type=float, required=True, help="Base output price per 1M tokens")
    parser.add_argument("--cache-write-factor", type=float, default=1.25, help="Anthropic cache write multiplier (1.25 for 5m, 2.0 for 1h)")
    parser.add_argument("--cache-read-factor", type=float, default=None, help="Cache read multiplier (default 0.5 openai, 0.1 anthropic)")
    parser.add_argument("--multiplier", type=float, default=1.0, help="Gateway billing ratio/multiplier (default 1.0)")
    parser.add_argument("--usage", required=True, help="JSON string of the API response usage object")
    args = parser.parse_args()

    usage = json.loads(args.usage)
    if args.protocol == "openai":
        crf = 0.5 if args.cache_read_factor is None else args.cache_read_factor
        res = calc_openai(usage, args.input_price, args.output_price, crf, args.multiplier)
    else:
        crf = 0.1 if args.cache_read_factor is None else args.cache_read_factor
        res = calc_anthropic(usage, args.input_price, args.output_price, args.cache_write_factor, crf, args.multiplier)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
