"""Vision probe: image QA + post-image text decode + optional expert-slot recovery."""
import argparse, base64, json, os, sys, time
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from bench import sse_chat, get_json, wait_ready, Sampler, BASE, ROOT

IMG = os.path.join(ROOT, "probes", "vision-test.png")


def engine_state():
    m = get_json("/metrics")
    e = m.get("engine", {}) if isinstance(m, dict) else {}
    hw = m.get("hardware", {}) if isinstance(m, dict) else {}
    return {"expert_slots": e.get("expert_slots"), "expert_cache_mib": e.get("expert_cache_mib"),
            "vram_free_mib": e.get("vram_free_mib"), "gpu_mem_used_mib": round(hw.get("gpu_mem_used", 0) / 2**20) if hw.get("gpu_mem_used") else None}


def text_decode(label, max_tokens=120):
    r = sse_chat([{"role": "user", "content": "请用中文分点说明：为什么固态硬盘适合做本地大模型的专家权重存储？控制在 150 字内。"}],
                 max_tokens=max_tokens, timeout=600)
    last = get_json("/v1/status"); tim = last.get("last_timings") or {}
    row = {"label": label, "decode_tok_s": tim.get("predicted_per_second"), "prefill_tok_s": tim.get("prompt_per_second"),
           "ttft_s": r["ttft_s"], "wall_s": r["wall_s"], "out": r["output_tokens"], "text": r["text"][:200]}
    print("TEXT", json.dumps(row, ensure_ascii=False), flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--wait-recover", type=int, default=0)
    ap.add_argument("--warmups", type=int, default=1)
    ap.add_argument("--config", default="")
    args = ap.parse_args()
    for w in range(args.warmups):
        wr = sse_chat([{"role": "user", "content": "请用一句话说明什么是哈希表。"}], max_tokens=32, timeout=600)
        print(f"[warmup {w}] wall={wr['wall_s']}", flush=True)
    before = engine_state(); print("BEFORE", json.dumps(before), flush=True)
    b64 = base64.b64encode(open(IMG, "rb").read()).decode()
    messages = [{"role": "user", "content": [
        {"type": "text", "text": "图中有哪些几何图形？分别是什么颜色？请用中文简短回答，并按 圆形/正方形/三角形 三点列出。"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
    ]}]
    s = Sampler(0.5); s.start()
    r = sse_chat(messages, max_tokens=160, timeout=900)
    s.stop(); time.sleep(1.0)
    after = engine_state()
    txt = r["text"]
    checks = {"red_circle": any(k in txt for k in ("红", "圆")), "blue_square": any(k in txt for k in ("蓝", "正方", "方")),
              "green_triangle": any(k in txt for k in ("绿", "三角"))}
    out = {"tag": args.tag, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "before": before, "after_image": after,
           "image": {"wall_s": r["wall_s"], "ttft_s": r["ttft_s"], "prompt_tokens": r["prompt_tokens"],
                     "output_tokens": r["output_tokens"], "finish": r["finish"], "gpu_peak_mib": s.gpu_peak,
                     "ram_peak_mib": s.ram_peak, "text": txt[:800], "checks": checks,
                     "all_checks": all(checks.values())}}
    print("IMAGE", json.dumps(out["image"], ensure_ascii=False), flush=True)
    out["text_after_image"] = text_decode("after_image")
    if args.wait_recover > 0:
        print(f"waiting {args.wait_recover}s for idle recovery...", flush=True)
        time.sleep(args.wait_recover)
        out["after_idle"] = engine_state()
        out["text_after_idle"] = text_decode("after_idle")
        print("AFTER_IDLE", json.dumps(out["after_idle"]), flush=True)
    if args.config and os.path.exists(args.config):
        out["config"] = json.load(open(args.config, encoding="utf-8"))
    p = os.path.join(ROOT, "results", args.tag + ".json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("WROTE", p)


if __name__ == "__main__":
    main()
