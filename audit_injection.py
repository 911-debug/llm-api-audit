#!/usr/bin/env python3
"""Minimal zero-dependency probe to audit hidden token injection and latency
on OpenAI-compatible and Anthropic-compatible LLM API endpoints.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request


def build_request(protocol: str, base_url: str, api_key: str, model: str, prompt: str):
    base = base_url.rstrip("/")
    if protocol == "openai-chat":
        url = base if base.endswith("/chat/completions") else (
            f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"
        )
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 16,
            "temperature": 0,
        }
    elif protocol == "openai-responses":
        url = base if base.endswith("/responses") else (
            f"{base}/responses" if base.endswith("/v1") else f"{base}/v1/responses"
        )
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "input": prompt,
            "max_output_tokens": 16,
        }
    elif protocol == "anthropic":
        url = base if base.endswith("/messages") else (
            f"{base}/messages" if base.endswith("/v1") else f"{base}/v1/messages"
        )
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 16,
            "messages": [{"role": "user", "content": prompt}],
        }
    else:
        raise ValueError(f"Unsupported protocol: {protocol}")
    return url, headers, payload


def extract_usage(protocol: str, data: dict):
    usage = data.get("usage") or {}
    if protocol == "openai-chat":
        inp = usage.get("prompt_tokens", 0)
        out = usage.get("completion_tokens", 0)
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        cache_write = 0
    elif protocol == "openai-responses":
        inp = usage.get("input_tokens", 0)
        out = usage.get("output_tokens", 0)
        cached = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0)
        cache_write = 0
    else:
        inp = usage.get("input_tokens", 0)
        out = usage.get("output_tokens", 0)
        cached = usage.get("cache_read_input_tokens", 0)
        cache_write = usage.get("cache_creation_input_tokens", 0)
    return int(inp or 0), int(out or 0), int(cached or 0), int(cache_write or 0)


def main():
    parser = argparse.ArgumentParser(description="Audit LLM API hidden token injection & latency.")
    parser.add_argument("--protocol", choices=["openai-chat", "openai-responses", "anthropic"], default="openai-chat")
    parser.add_argument("--base-url", required=True, help="API base URL (e.g. https://example.com/v1)")
    parser.add_argument("--api-key", required=True, help="API key (kept strictly local)")
    parser.add_argument("--model", required=True, help="Target model name")
    parser.add_argument("--prompt", default="Reply OK only.", help="Minimal probe prompt")
    parser.add_argument("--threshold", type=int, default=100, help="Input token threshold for injection warning")
    parser.add_argument("--timeout", type=int, default=30, help="Request timeout in seconds")
    args = parser.parse_args()

    url, headers, payload = build_request(args.protocol, args.base_url, args.api_key, args.model, args.prompt)
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")[:500]
        print(json.dumps({"ok": False, "http_status": e.code, "url": url, "error": err_body}, ensure_ascii=False, indent=2))
        sys.exit(2)
    except Exception as e:
        print(json.dumps({"ok": False, "url": url, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False, indent=2))
        sys.exit(2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    data = json.loads(raw)
    inp, out, cached, cache_write = extract_usage(args.protocol, data)
    total_effective_input = inp + cached + cache_write if args.protocol == "anthropic" else inp
    verdict = "CLEAN_ZERO_INJECTION" if total_effective_input <= args.threshold else "WARNING_POSSIBLE_HIDDEN_INJECTION"

    report = {
        "ok": True,
        "http_status": status,
        "protocol": args.protocol,
        "model": args.model,
        "latency_ms": elapsed_ms,
        "input_tokens": inp,
        "cached_read_tokens": cached,
        "cache_write_tokens": cache_write,
        "output_tokens": out,
        "effective_input_tokens": total_effective_input,
        "threshold": args.threshold,
        "verdict": verdict,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
