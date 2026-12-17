"""Multi-turn Agent/prefix-reuse probe for KVMem."""
import argparse, hashlib, json, os, sys, time
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from bench import sse_chat, get_json, wait_ready, Sampler, mem_status, BASE, ROOT

PROBES = os.path.join(ROOT, "probes")


def build_messages():
    doc = open(os.path.join(PROBES, "2019年408真题详解.md"), encoding="utf-8", errors="replace").read()
    start = doc.find("## ")
    if start < 0:
        start = 0
    ref = doc[start:start + 18000]
    system = ("你是一个严谨的中文技术助理。请只依据用户提供的参考资料回答；不确定时明确说明。回答简洁，分点陈述。\n\n"
              "【参考资料】\n" + ref)
    turns = [
        "请用三点概括这份参考资料的主旨，每点不超过 40 字。",
        "资料中提到了哪些数据结构或算法题型？请列出至少 4 个，并各用一句话说明。",
        "把第一点展开成 3 条可执行的学习建议，保持简洁。",
    ]
    return system, turns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--max-tokens", type=int, default=160)
    ap.add_argument("--warmups", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--wait-ready", action="store_true")
    ap.add_argument("--config", default="")
    args = ap.parse_args()
    if args.wait_ready:
        ok, body = wait_ready(args.base, timeout_s=args.timeout)
        print("ready:", ok, body, flush=True)
        if not ok:
            raise SystemExit(2)
    for w in range(args.warmups):
        wr = sse_chat([{"role": "user", "content": "请用一句话说明什么是快速排序。"}],
                      max_tokens=48, timeout=args.timeout, base=args.base)
        print(f"[warmup {w}] wall={wr['wall_s']} prompt={wr['prompt_tokens']} out={wr['output_tokens']}", flush=True)
    system, turns = build_messages()
    messages = [{"role": "system", "content": system}]
    result = {"tag": args.tag, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "turns": [],
              "system_chars": len(system), "max_tokens": args.max_tokens}
    if args.config and os.path.exists(args.config):
        result["config"] = json.load(open(args.config, encoding="utf-8"))
    for idx, q in enumerate(turns, 1):
        messages.append({"role": "user", "content": q})
        s = Sampler(); s.start()
        r = sse_chat(messages, max_tokens=args.max_tokens, timeout=args.timeout, base=args.base)
        s.stop(); time.sleep(0.4)
        last = get_json("/v1/status", args.base)
        timings = last.get("last_timings") or {}
        mm = get_json("/metrics", args.base)
        rec = mm["requests"][-1] if isinstance(mm, dict) and mm.get("requests") else {}
        row = {"turn": idx, "wall_s": r["wall_s"], "ttft_s": r["ttft_s"],
               "prompt_tokens": r["prompt_tokens"], "output_tokens": r["output_tokens"],
               "finish": r["finish"], "prompt_per_second": timings.get("prompt_per_second"),
               "predicted_per_second": timings.get("predicted_per_second"),
               "gpu_peak_mib": s.gpu_peak, "ram_peak_mib": s.ram_peak,
               "hit_rate": rec.get("hit_rate"), "draft_n": timings.get("draft_n"),
               "draft_n_acc": timings.get("draft_n_accepted"),
               "text_sha": hashlib.sha256(r["text"].encode()).hexdigest()[:10],
               "text_len": len(r["text"]), "text": r["text"][:1200]}
        result["turns"].append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        print("TEXT:", r["text"][:400].replace("\n", " | "), flush=True)
        messages.append({"role": "assistant", "content": r["text"]})
    outdir = os.path.join(ROOT, "results"); os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, args.tag + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("WROTE", path)


if __name__ == "__main__":
    main()
