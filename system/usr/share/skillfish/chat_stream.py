"""The answer of the AI engine read while it is being written.

Shared by the Remote Manager and the Control Center: both ask the same engine
(/v1/chat/completions with "stream": true) and show the words as they come.
"""
import http.client
import json
import time


def pieces(answer):
    """What the engine writes, as it writes it: {"text"} and {"think"} for the words, at
    the end {"done", "speed", "count"}, or {"error"}, or {"cut"} when it stopped half way.
    `speed` is tokens per second: the engine's own figure when it gives one, else counted
    here, a piece being a token."""
    count, first, speed, ended = 0, 0.0, None, False
    try:
        for line in answer:
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            line = line[5:].strip()
            if line == b"[DONE]":
                ended = True
                break
            d = json.loads(line.decode("utf-8", "replace"))
            if d.get("error"):
                said = d["error"]
                yield {"error": str(said.get("message", said) if isinstance(said, dict) else said)}
                return
            speed = (d.get("timings") or {}).get("predicted_per_second") or speed
            for choice in d.get("choices") or []:
                ended = ended or bool(choice.get("finish_reason"))
                delta = choice.get("delta") or {}
                for ours, theirs in (("think", "reasoning_content"), ("text", "content")):
                    if delta.get(theirs):
                        count += 1
                        first = first or time.monotonic()
                        yield {ours: delta[theirs]}
    except (OSError, ValueError, http.client.HTTPException) as e:
        yield {"error": str(e) or type(e).__name__}
        return
    if not ended:
        yield {"cut": True}
        return
    took = time.monotonic() - first if first else 0
    if not speed and count > 1 and took > 0:
        speed = (count - 1) / took
    yield {"done": True, "speed": round(speed, 1) if speed else None, "count": count}
