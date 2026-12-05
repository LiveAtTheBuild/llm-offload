#!/usr/bin/env python3
"""llm-offload: route grunt work to a cheap OpenAI-compatible LLM (local or hosted).

Usage:
  echo "text" | llm_offload.py --task extract --json
  echo "text" | llm_offload.py --task draft --system "Write a two-sentence reply."

Environment:
  LLM_BASE_URL   default http://localhost:8080/v1  (any OpenAI-compatible server)
  LLM_API_KEY    bearer token (never printed)
  LLM_TASKS      optional path to a JSON file: {"task": {"model": "...", "max_tokens": 300}}
  LLM_USAGE_LOG  optional path; one JSON line per call (token counts only, no text)

Exit codes: 0 ok, 2 backend unavailable (caller should fall back to its normal model).
"""
import argparse, datetime, json, os, sys, urllib.request

DEFAULT_TASKS = {
    "extract": {"model": "fast", "max_tokens": 300},    # pull fields out of text
    "bucket":  {"model": "fast", "max_tokens": 150},    # classify / tag / shortlist
    "draft":   {"model": "smart", "max_tokens": 400},   # short rewrites, first drafts
    "general": {"model": "smart", "max_tokens": 800},
}


def load_tasks():
    p = os.environ.get("LLM_TASKS")
    if p:
        with open(p) as f:
            return json.load(f)
    return DEFAULT_TASKS


def build_request(prompt, task, tasks, system=None, as_json=False, max_tokens=None):
    cfg = tasks[task]
    sysmsg = system or ("Reply with valid JSON only, no markdown fences." if as_json
                        else "Be accurate and concise. Never invent facts; use null/unknown when not stated.")
    return {"model": cfg["model"],
            "messages": [{"role": "system", "content": sysmsg}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens or cfg.get("max_tokens", 400),
            "temperature": 0.2,
            "chat_template_kwargs": {"enable_thinking": False}}   # ignored by servers that don't know it


def call(body, base_url=None, api_key=None, timeout=120):
    base_url = (base_url or os.environ.get("LLM_BASE_URL") or "http://localhost:8080/v1").rstrip("/")
    api_key = api_key if api_key is not None else os.environ.get("LLM_API_KEY", "")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(base_url + "/chat/completions", data=json.dumps(body).encode(), headers=headers)
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def log_usage(task, model, resp):
    path = os.environ.get("LLM_USAGE_LOG")
    if not path:
        return
    u = resp.get("usage", {})
    rec = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "task": task, "model": model,
           "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens")}
    with open(path, "a") as f:
        f.write(json.dumps(rec) + "\n")


def main(argv=None):
    tasks = load_tasks()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--task", default="general", choices=sorted(tasks))
    p.add_argument("--system")
    p.add_argument("--max-tokens", type=int)
    p.add_argument("--json", action="store_true", help="ask for JSON only")
    a = p.parse_args(argv)
    body = build_request(sys.stdin.read(), a.task, tasks, a.system, a.json, a.max_tokens)
    try:
        resp = call(body)
    except Exception as e:
        sys.stderr.write(f"LLM backend unavailable ({e}); fall back to the normal model.\n")
        return 2
    log_usage(a.task, body["model"], resp)
    print((resp["choices"][0]["message"].get("content") or "").strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
