"""KVMem / PolyStrata benchmark driver for Qwen4-35B-A3B on RTX 4060 Laptop 8G + 16G RAM.

Self-contained: reads probes from ./probes, records per-request TTFT, engine timings,
whole-card VRAM peak, system RAM peak, KVMem metrics, and output hash.
"""
import argparse, ctypes, hashlib, json, os, statistics, subprocess, sys, threading, time, urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
PROBES = os.path.join(ROOT, "probes")
BASE = os.environ.get("KV_BASE", "http://127.0.0.1:18200")


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def mem_status():
    m = MEMORYSTATUSEX(); m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullTotalPhys, m.ullAvailPhys


def load_probes():
    short = ("请用中文分点回答：为什么冬天更容易产生静电？请给出三个原因，并各用一两句话解释。全文控制在300字以内。")
    code_text = open(os.path.join(PROBES, "build_longform_wf.py"), encoding="utf-8", errors="replace").read()[:6500]
    code = ("下面是一段 Python 工作流构建脚本，请阅读后回答：\n- 它总体做什么（一句话）\n- 列出关键步骤/函数的执行顺序\n"
            "- 指出一个可能的脆弱点或风险\n请用中文回答，200 字以内。\n\n```python\n" + code_text + "\n```")
    dtxt = open(os.path.join(PROBES, "2019年408真题详解.md"), encoding="utf-8", errors="replace").read()
    start = dtxt.find("## ")
    if start < 0:
        start = 0
    longp = ("请阅读以下材料，用中文分三点概括其主旨，每点不超过 40 字，总字数 200 字以内。\n\n" + dtxt[start:start + 11000])
    return {"short": short, "code": code, "long": longp}


GREEDY = {"temperature": 0.0, "top_p": 1.0, "top_k": 1, "presence_penalty": 0.0, "frequency_penalty": 0.0}


def sse_chat(messages, max_tokens=200, timeout=1800, base=BASE):
    body = {"model": "qwen4", "messages": messages, "max_tokens": max_tokens,
            "stream": True, "stream_options": {"include_usage": True}}
    body.update(GREEDY)
    req = urllib.request.Request(base + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    ttft = None
    text_parts, reasoning_parts = [], []
    usage, finish = None, None
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            try:
                j = json.loads(payload)
            except Exception:
                continue
            if j.get("usage"):
                usage = j["usage"]
            for ch in (j.get("choices") or []):
                d = ch.get("delta") or {}
                if d.get("reasoning_content"):
                    reasoning_parts.append(d["reasoning_content"])
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                if d.get("content"):
                    text_parts.append(d["content"])
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                if ch.get("finish_reason"):
                    finish = ch["finish_reason"]
    t1 = time.perf_counter()
    return {"wall_s": round(t1 - t0, 3), "ttft_s": round(ttft, 3) if ttft is not None else None,
            "output_tokens": (usage or {}).get("completion_tokens"),
            "prompt_tokens": (usage or {}).get("prompt_tokens"), "finish": finish,
            "text": "".join(text_parts), "reasoning": "".join(reasoning_parts), "usage": usage}


class Sampler(threading.Thread):
    def __init__(self, interval=0.25):
        super().__init__(daemon=True)
        self.interval = interval; self.stop_ev = threading.Event()
        self.gpu_peak = 0; self.ram_peak = 0; self.ram_min_free = 1 << 60

    def run(self):
        while not self.stop_ev.is_set():
            try:
                o = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                            stderr=subprocess.DEVNULL, timeout=5).decode()
                self.gpu_peak = max(self.gpu_peak, int(o.strip().splitlines()[0]))
            except Exception:
                pass
            try:
                total, avail = mem_status()
                used = (total - avail) // 2**20
                self.ram_peak = max(self.ram_peak, used)
                self.ram_min_free = min(self.ram_min_free, avail // 2**20)
            except Exception:
                pass
            self.stop_ev.wait(self.interval)

    def stop(self):
        self.stop_ev.set(); self.join(timeout=2)


def get_json(path, base=BASE):
    try:
        with urllib.request.urlopen(base + path, timeout=20) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:
        return {"_error": str(e)}


def wait_ready(base=BASE, timeout_s=900):
    t0 = time.time(); last = ""
    while time.time() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(base + "/health", timeout=5) as r:
                if r.status == 200:
                    return True, r.read().decode("utf-8", "replace")[:300]
        except Exception as e:
            last = str(e)
        time.sleep(3)
    return False, last or "timeout"


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 1) if xs else None


def run_probe(name, prompt, args, meta=None):
    messages = [{"role": "user", "content": prompt}]
    for w in range(args.warmups):
        r = sse_chat(messages, max_tokens=args.max_tokens, timeout=args.timeout)
        print(f"[warmup {name} {w}] wall={r['wall_s']} out={r['output_tokens']} prompt={r['prompt_tokens']}", flush=True)
    rows = []
    last_r = None
    for i in range(args.runs):
        s = Sampler(); s.start()
        r = sse_chat(messages, max_tokens=args.max_tokens, timeout=args.timeout)
        s.stop()
        time.sleep(0.4)
        last = get_json("/v1/status")
        timings = last.get("last_timings") or {}
        mm = get_json("/metrics")
        rec = mm["requests"][-1] if isinstance(mm, dict) and mm.get("requests") else {}
        hw = mm.get("hardware", {}) if isinstance(mm, dict) else {}
        row = {"i": i, "wall_s": r["wall_s"], "ttft_s": r["ttft_s"],
               "prompt_tokens": r["prompt_tokens"], "output_tokens": r["output_tokens"],
               "finish": r["finish"], "gpu_peak_mib": s.gpu_peak,
               "ram_peak_mib": s.ram_peak, "ram_min_free_mib": s.ram_min_free,
               "prompt_per_second": timings.get("prompt_per_second"),
               "predicted_per_second": timings.get("predicted_per_second"),
               "decode_ms": timings.get("predicted_ms"), "prompt_ms": timings.get("prompt_ms"),
               "draft_n": timings.get("draft_n"), "draft_n_acc": timings.get("draft_n_accepted"),
               "hit_rate": rec.get("hit_rate"), "pcie_share": rec.get("pcie_share"),
               "ram_used_mb": round(hw.get("ram_used", 0) / 2**20) if hw.get("ram_used") else None,
               "disk_read_mb": round(hw.get("disk_read_mb", 0), 1) if hw.get("disk_read_mb") is not None else None,
               "disk_write_mb": round(hw.get("disk_write_mb", 0), 1) if hw.get("disk_write_mb") is not None else None,
               "gpu_mem_used_mib": round(hw.get("gpu_mem_used", 0) / 2**20) if hw.get("gpu_mem_used") else None,
               "gpu_util": hw.get("gpu_util"),
               "text_sha": hashlib.sha256(r["text"].encode()).hexdigest()[:10], "text_len": len(r["text"])}
        rows.append(row); last_r = r
        print(json.dumps(row, ensure_ascii=False), flush=True)
        time.sleep(0.8)
    pps = [x["prompt_per_second"] for x in rows]; dec = [x["predicted_per_second"] for x in rows]
    ttft = [x["ttft_s"] for x in rows]; pk = [x["gpu_peak_mib"] for x in rows]
    hr = [x["hit_rate"] for x in rows if x["hit_rate"] is not None]
    acc = [(x["draft_n_acc"] / x["draft_n"]) if x["draft_n"] else None for x in rows]
    summary = {"prompt_tokens": rows[0]["prompt_tokens"],
               "decode_tok_s_med": med(dec), "decode_tok_s": dec,
               "prefill_tok_s_med": med(pps), "prefill_tok_s": pps,
               "ttft_s_med": med(ttft), "ttft_s": ttft,
               "gpu_peak_mib_max": max(pk), "gpu_peak_mib": pk,
               "ram_peak_mib_max": max(x["ram_peak_mib"] for x in rows),
               "ram_min_free_mib_min": min(x["ram_min_free_mib"] for x in rows),
               "hit_rate_med": med(hr), "draft_accept_rate_med": med(acc),
               "out_tokens": [x["output_tokens"] for x in rows],
               "text_sha": [x["text_sha"] for x in rows]}
    print("SUMMARY", name, json.dumps(summary, ensure_ascii=False), flush=True)
    return {"rows": rows, "summary": summary, "sample_text": last_r["text"][:2000] if last_r else "",
            "sample_reasoning": last_r["reasoning"][:500] if last_r else "", "prompt_chars": len(prompt)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--warmups", type=int, default=2)
    ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--probes", default="short,code,long")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--note", default="")
    ap.add_argument("--wait-ready", action="store_true")
    ap.add_argument("--config", default="", help="path to config JSON for provenance")
    args = ap.parse_args()
    if args.wait_ready:
        ok, body = wait_ready(timeout_s=args.timeout)
        print("ready:", ok, body, flush=True)
        if not ok:
            sys.exit(2)
    probes = load_probes()
    names = [p.strip() for p in args.probes.split(",") if p.strip()]
    outdir = os.path.join(ROOT, "results"); os.makedirs(outdir, exist_ok=True)
    result = {"tag": args.tag, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "note": args.note,
              "runs_per_probe": args.runs, "warmups": args.warmups, "max_tokens": args.max_tokens,
              "probes": {}, "summary": {}}
    if args.config and os.path.exists(args.config):
        result["config"] = json.load(open(args.config, encoding="utf-8"))
    m0 = get_json("/metrics")
    result["engine_facts"] = m0.get("engine") if isinstance(m0, dict) else None
    for name in names:
        result["probes"][name] = run_probe(name, probes[name], args)
        result["summary"][name] = result["probes"][name]["summary"]
    path = os.path.join(outdir, args.tag + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("WROTE", path)


if __name__ == "__main__":
    main()
