"""Reads a Claude Code stream-json log back as a list of steps: what the session was, each tool call with its input,
each result cut short, and how the run ended. Usage: read-stream.py <stream.jsonl> [chars of each result]"""
import json
import sys

path = sys.argv[1]
cut = int(sys.argv[2]) if len(sys.argv) > 2 else 300
calls = 0
for raw in open(path, encoding="utf-8", errors="replace"):
    raw = raw.strip()
    if not raw:
        continue
    try:
        e = json.loads(raw)
    except Exception:
        print("?? not json:", raw[:120])
        continue
    t = e.get("type")
    if t == "system" and e.get("subtype") == "init":
        print("INIT model=%s mode=%s cwd=%s" % (e.get("model"), e.get("permissionMode"), e.get("cwd")))
        print("  tools:", ",".join(e.get("tools", [])))
        print("  mcp:", e.get("mcp_servers"), " skills:", len(e.get("skills", []) or []), " plugins:", len(e.get("plugins", []) or []))
    elif t == "assistant":
        for b in e.get("message", {}).get("content", []):
            if b.get("type") == "text" and b.get("text", "").strip():
                print("SAYS:", b["text"].strip()[: cut * 2].replace("\n", "\n      "))
            elif b.get("type") == "tool_use":
                calls += 1
                i = b.get("input", {})
                brief = i.get("command") or i.get("url") or i.get("file_path") or i.get("query") or json.dumps(i)
                more = ""
                if b.get("name") == "WebFetch":
                    more = "  | prompt: " + str(i.get("prompt", ""))[:80]
                print("%3d CALL %s: %s%s" % (calls, b.get("name"), str(brief)[: cut * 3].replace("\n", "\n         "), more))
    elif t == "user":
        content = e.get("message", {}).get("content", [])
        if isinstance(content, list):
            for b in content:
                if b.get("type") == "tool_result":
                    c = b.get("content")
                    if isinstance(c, list):
                        c = " ".join(x.get("text", "") for x in c if isinstance(x, dict))
                    flag = " (error)" if b.get("is_error") else ""
                    print("    RESULT%s: %s" % (flag, str(c)[:cut].replace("\n", "\n            ")))
    elif t == "result":
        print("END subtype=%s turns=%s ms=%s cost=%s denials=%s" % (
            e.get("subtype"), e.get("num_turns"), e.get("duration_ms"), e.get("total_cost_usd"),
            len(e.get("permission_denials", []) or [])))
        for d in e.get("permission_denials", []) or []:
            print("   DENIED:", d.get("tool_name"), json.dumps(d.get("tool_input"))[:200])
        print("FINAL:", str(e.get("result", ""))[: cut * 6])
print("tool calls:", calls)
