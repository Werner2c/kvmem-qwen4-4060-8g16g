"""Agent-style long-system-prompt 3-fact recall + multi-turn prefix reuse probe."""
import argparse, json, os, sys, time
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from bench import sse_chat, get_json, wait_ready, Sampler, BASE, ROOT

PROBES = os.path.join(ROOT, "probes")
FACTS = [("K1", "KV-2H7-P4N"), ("K2", "KV-5R1-T8W"), ("K3", "KV-8C6-Z3M")]


def build_system(target_chars=40000):
    doc = open(os.path.join(PROBES, "2019年408真题详解.md"), encoding="utf-8", errors="replace").read()
    for _, code in FACTS:
        doc = doc.replace(code, "XXXX")
    base = doc + "\n\n"
    body = (base * (target_chars // len(base) + 2))[:target_chars]
    parts, last = [], 0
    for (tag, code), frac in zip(FACTS, (0.10, 0.50, 0.90)):
        pos = int(len(body) * frac)
        parts.append(body[last:pos])
        parts.append(f"\n\n【关键记录 {tag}】档案代号：{code}。\n\n")
        last = pos
    parts.append(body[last:])
    body = "".join(parts)
    return ("你是严谨的中文助理。请只依据下面的参考资料回答。\n\n【参考资料】\n" + body +
            "\n\n【回答规则】若问题要求列出关键记录代号，只输出三行：K1=... K2=... K3=...")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--chars", type=int, default=40000)
    ap.add_argument("--max-tokens", type=int, default=96)
    ap.add_argument("--warmups", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--config", default="")
    args = ap.parse_args()
    for w in range(args.warmups):
        wr = sse_chat([{"role": "user", "content": "请用一句话说明什么是快速排序。"}], max_tokens=32, timeout=args.timeout)
        print(f"[warmup {w}] wall={wr['wall_s']} prompt={wr['prompt_tokens']} out={wr['output_tokens']}", flush=True)
    system = build_system(args.chars)
    turns = [
        "请从参考资料中找出三处【关键记录】的档案代号，只输出 K1=... K2=... K3=... 三行。",
        "请再确认一次：刚才三条档案代号分别是什么？只输出 K1=... K2=... K3=... 三行。",
        "参考资料主要涵盖哪些计算机学科内容？请用三点、每点不超过 25 字回答。",
    ]
    messages = [{"role": "system", "content": system}]
    out = {"tag": args.tag, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "system_chars": len(system), "turns": []}
    if args.config and os.path.exists(args.config):
        out["config"] = json.load(open(args.config, encoding="utf-8"))
    ok_all = True
    for idx, q in enumerate(turns, 1):
        messages.append({"role": "user", "content": q})
        s = Sampler(); s.start()
        r = sse_chat(messages, max_tokens=args.max_tokens, timeout=args.timeout)
        s.stop(); time.sleep(0.4)
        last = get_json("/v1/status"); tim = last.get("last_timings") or {}
        mm = get_json("/metrics"); rec = mm["requests"][-1] if isinstance(mm, dict) and mm.get("requests") else {}
        hits = {tag: (code in r["text"]) for tag, code in FACTS} if idx <= 2 else None
        if idx <= 2:
            ok_all = ok_all and all(hits.values())
        row = {"turn": idx, "wall_s": r["wall_s"], "ttft_s": r["ttft_s"],
               "prompt_tokens": r["prompt_tokens"], "output_tokens": r["output_tokens"],
               "finish": r["finish"], "prompt_per_second": tim.get("prompt_per_second"),
               "predicted_per_second": tim.get("predicted_per_second"),
               "gpu_peak_mib": s.gpu_peak, "ram_peak_mib": s.ram_peak, "hit_rate": rec.get("hit_rate"),
               "draft_n": tim.get("draft_n"), "draft_n_acc": tim.get("draft_n_accepted"),
               "needle_hits": hits, "text": r["text"][:600]}
        out["turns"].append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        messages.append({"role": "assistant", "content": r["text"]})
    out["facts_ok"] = ok_all
    print("FACTS_OK", ok_all, flush=True)
    path = os.path.join(ROOT, "results", args.tag + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("WROTE", path)


if __name__ == "__main__":
    main()
