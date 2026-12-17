"""Long-context 3-needle recall probe for KVMem."""
import argparse, json, os, sys, time, urllib.request
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from bench import sse_chat, get_json, wait_ready, Sampler, BASE, ROOT

PROBES = os.path.join(ROOT, "probes")
NEEDLES = [
    ("K1", "KV-7Q3-A9F", "开头第一处"),
    ("K2", "KV-4M8-B2D", "资料中部"),
    ("K3", "KV-9X1-E6C", "资料末尾附近"),
]


def build_prompt(target_chars):
    doc = open(os.path.join(PROBES, "2019年408真题详解.md"), encoding="utf-8", errors="replace").read()
    # remove any accidental occurrences of the codes
    for _, code, _ in NEEDLES:
        doc = doc.replace(code, "XXXX")
    base = doc + "\n\n"
    total = target_chars
    body = (base * (total // len(base) + 2))[:total]
    # inject at 10%, 50%, 90% of the body
    parts = []
    last = 0
    for (tag, code, where), frac in zip(NEEDLES, (0.10, 0.50, 0.90)):
        pos = int(len(body) * frac)
        parts.append(body[last:pos])
        parts.append(f"\n\n【关键记录 {tag}（{where}）】这是一条必须记住的档案记录。记录代号：{code}。请勿改动代号。\n\n")
        last = pos
    parts.append(body[last:])
    body = "".join(parts)
    prompt = ("下面是一份很长的中文资料，其中夹带三条【关键记录】，分别位于开头、中部和末尾附近。"
              "请通读并准确找出三条记录的代号（形如 KV-XXXX-XXX）。"
              "只输出三行，格式为：K1=代号，K2=代号，K3=代号。不要解释。\n\n" + body +
              "\n\n问题：三条【关键记录】的代号分别是什么？只输出 K1=... K2=... K3=... 三行。")
    return prompt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--chars", type=int, default=220000)
    ap.add_argument("--max-tokens", type=int, default=96)
    ap.add_argument("--timeout", type=int, default=2400)
    ap.add_argument("--wait-ready", action="store_true")
    ap.add_argument("--config", default="")
    args = ap.parse_args()
    if args.wait_ready:
        ok, body = wait_ready(BASE, timeout_s=args.timeout)
        print("ready:", ok, body, flush=True)
        if not ok:
            raise SystemExit(2)
    prompt = build_prompt(args.chars)
    print("prompt chars:", len(prompt), flush=True)
    s = Sampler(0.5); s.start()
    r = sse_chat([{"role": "user", "content": prompt}], max_tokens=args.max_tokens, timeout=args.timeout)
    s.stop()
    last = get_json("/v1/status")
    timings = last.get("last_timings") or {}
    mm = get_json("/metrics")
    rec = mm["requests"][-1] if isinstance(mm, dict) and mm.get("requests") else {}
    text = r["text"]
    hits = {tag: (code in text) for tag, code, _ in NEEDLES}
    out = {"tag": args.tag, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
           "target_chars": args.chars, "prompt_chars": len(prompt), "prompt_tokens": r["prompt_tokens"],
           "output_tokens": r["output_tokens"], "wall_s": r["wall_s"], "ttft_s": r["ttft_s"],
           "finish": r["finish"], "prompt_per_second": timings.get("prompt_per_second"),
           "predicted_per_second": timings.get("predicted_per_second"),
           "gpu_peak_mib": s.gpu_peak, "ram_peak_mib": s.ram_peak,
           "hit_rate": rec.get("hit_rate"), "needle_hits": hits,
           "all_hits": all(hits.values()), "text": text[:1000]}
    if args.config and os.path.exists(args.config):
        out["config"] = json.load(open(args.config, encoding="utf-8"))
    print(json.dumps(out, ensure_ascii=False, indent=1), flush=True)
    outdir = os.path.join(ROOT, "results"); os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, args.tag + ".json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
