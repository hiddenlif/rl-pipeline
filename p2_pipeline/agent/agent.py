"""Episode agent: the program that runs inside the worker container.

Contract (the worker's side is p2_pipeline/worker.py):
  reads   /input/bundle.json   (read-only mount): {"messages": [...], "params": {...}, "model": "<name>"}
  writes  /output/completion.json   (this attempt's own write-once output dir)
  env     EPISODE_SEED, MODEL_URL, ATTEMPT_ID, ATTEMPT_NUMBER

The container never sees the task's ground truth: only bundle.json is mounted.

Exit codes the worker understands:
  0   finished (a missing or invalid output file is still treated as an agent error by the worker)
  75  the model endpoint was unreachable or answered with an error: infrastructure, not the agent's
      fault, so the worker records `crash` (retryable) instead of `agent_error`
  other non-zero: the agent failed; the worker records `agent_error`

Modes (bundle params["mode"]):
  chat             POST the messages to an OpenAI-compatible /v1/chat/completions at MODEL_URL
  echo             write params["completion"] (default "echo")                      [pipeline test]
  sleep            sleep params["seconds"], then echo                                [timeouts]
  flaky            sleep params["seconds"] while ATTEMPT_NUMBER <= params["fail_first"], else echo
                   (a hang on early attempts only, so a retry test needs no host-side marker) [retries]
  exit             exit with params["code"] without writing output                   [agent_error]
  oom              allocate memory until the container's limit kills it              [oom]
  crash_no_output  exit 0 without writing output                                     [no-output handling]
  fs_probe         write the listing of /input as the completion                     [truth-isolation test]

Standard library only.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

EXIT_MODEL_UNAVAILABLE = 75


def write_output(obj, path="/output/completion.json"):
    """Write then rename, so a reader never sees a half-written file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, path)


def echo(params):
    write_output({"completion": params.get("completion", "echo"), "finish_reason": "stop", "usage": None})


def chat(bundle, params):
    base = os.environ.get("MODEL_URL", "").rstrip("/")
    if not base:
        print("MODEL_URL is not set", file=sys.stderr)
        return EXIT_MODEL_UNAVAILABLE
    url = base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")
    body = {"model": bundle["model"], "messages": bundle["messages"],
            "temperature": params.get("temperature", 0.0), "max_tokens": params.get("max_tokens", 768)}
    seed = params.get("seed", os.environ.get("EPISODE_SEED"))
    if seed is not None:
        body["seed"] = int(seed)
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=float(params.get("request_timeout_s", 600))) as r:
            resp = json.loads(r.read())
        choice = resp["choices"][0]
        text = choice["message"]["content"]
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as e:
        detail = getattr(e, "read", lambda: b"")()[:300] if isinstance(e, urllib.error.HTTPError) else b""
        print(f"model endpoint failure at {url}: {e!r} {detail!r}", file=sys.stderr)
        return EXIT_MODEL_UNAVAILABLE
    write_output({"completion": text, "finish_reason": choice.get("finish_reason"), "usage": resp.get("usage")})
    return 0


def oom():
    hog = []
    while True:
        hog.append(bytearray(b"\xff") * (16 * 1024 * 1024))  # multiplication touches every page


def main():
    with open("/input/bundle.json", encoding="utf-8") as f:
        bundle = json.load(f)
    params = bundle.get("params", {})
    mode = params.get("mode", "chat")
    print(f"agent start mode={mode} attempt={os.environ.get('ATTEMPT_ID')} seed={os.environ.get('EPISODE_SEED')}",
          flush=True)
    if mode == "chat":
        return chat(bundle, params)
    if mode == "echo":
        echo(params)
    elif mode == "sleep":
        time.sleep(float(params["seconds"]))
        echo(params)
    elif mode == "flaky":
        if int(os.environ.get("ATTEMPT_NUMBER", "1")) <= int(params["fail_first"]):
            time.sleep(float(params["seconds"]))
        echo(params)
    elif mode == "exit":
        return int(params["code"])
    elif mode == "oom":
        oom()
    elif mode == "crash_no_output":
        return 0
    elif mode == "fs_probe":
        write_output({"completion": json.dumps(sorted(os.listdir("/input"))), "finish_reason": "stop", "usage": None})
    else:
        print(f"unknown mode {mode!r}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
