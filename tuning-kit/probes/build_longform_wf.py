# -*- coding: utf-8 -*-
"""生成 MiniMaxH3-长视频分期链 工作流（UI + API 两版）。
结构全部克隆自 E:\\▶▷MiniMaxH3-加速视频流整合.json 的真实节点，只重连线、重设值。
"""
import json, copy, uuid, os, sys

SRC = r"E:\▶▷MiniMaxH3-加速视频流整合.json"
OUT_UI = r"D:\AI\H3\工作流\MiniMaxH3-长视频分期链.json"
OUT_UI2 = r"D:\AI\ComfyUI-aki-v3.2\ComfyUI\user\default\workflows\MiniMaxH3-长视频分期链.json"
OUT_API = r"C:\Users\werner\WorkBuddy\spaces\2026_11_17_09-32-06\longform_segment_api.json"

src = json.load(open(SRC, encoding="utf-8"))
by_id = {n["id"]: n for n in src["nodes"]}

TPL = {
    "UNETLoader": 129,
    "LoraLoaderModelOnly": 140,
    "MiniMaxH3MemoryEfficientSageAttentionPatch": 138,
    "CLIPLoader": 130,
    "VAELoader": 121,
    "MiniMaxH3ReferenceToVideo": 316,
    "BasicGuider": 128,
    "LoadImage": 114,
    "ImageResizeKJv2": 334,
    "ResolutionSelector": 115,
    "PrimitiveFloat": 135,
    "ComfyMathExpression": 134,
    "RandomNoise": 131,
    "KSamplerSelect": 125,
    "BasicScheduler": 126,
    "SamplerCustomAdvanced": 127,
    "VAEDecode": 124,
    "VAEDecodeAudio": 123,
    "CreateVideo": 188,
    "SaveVideo": 193,
    "MarkdownNote": 118,
}
tpl = {k: copy.deepcopy(by_id[v]) for k, v in TPL.items()}

def _io(name, typ, widget=False, optional=False):
    d = {"localized_name": name, "name": name, "type": typ}
    if optional:
        d["shape"] = 7
    if widget:
        d["widget"] = {"name": name}
        d["link"] = None
    else:
        d["link"] = None
    return d

tpl["MiniMaxH3AddGuide"] = {
    "id": 0, "type": "MiniMaxH3AddGuide", "pos": [0, 0], "size": [300, 150], "flags": {},
    "order": 0, "mode": 0,
    "inputs": [_io("positive", "CONDITIONING"), _io("latent", "LATENT"),
               _io("frame_idx", "INT", widget=True),
               _io("vae", "VAE", optional=True), _io("audio_vae", "VAE", optional=True),
               _io("image", "IMAGE", optional=True), _io("audio", "AUDIO", optional=True)],
    "outputs": [{"localized_name": "positive", "name": "positive", "type": "CONDITIONING", "links": []}],
    "properties": {"Node name for S&R": "MiniMaxH3AddGuide"},
    "widgets_values": [0],
}

PROMPT = """subject_definitions:
<Picture 1> 是 <Subject 1> 的角色设定四视图（正面全身 / 侧面全身 / 背面全身 / 面部特写），是人物外观的唯一依据：黑色盘发带碎发、白皙皮肤、米白色短款连帽针织外套（内搭黑色吊带）、黑色铆钉百褶超短裙、白色堆堆袜、黑色厚底马丁靴、银色月亮项链，全程不得改变。
<Picture 2> 是视频的起始画面，视频第一帧必须与 <Picture 2> 完全一致（构图、站位、机位、光影、服装细节）。

summary:
[reference generation] 城市街道，白天，自然光。[Shot 1] <Subject 1> 从 <Picture 2> 的站位开始，自然地向镜头方向走来，步伐轻快有节奏，手臂自然摆动，盘发与外套下摆随走动轻微晃动，裙摆小幅摆动；镜头机位固定、与人物距离保持不变、始终全身全景构图，人物在画面中的大小与起始画面一致，背景街道与行人自然向后移动；不要推镜、不要拉近、不要改变景别；人物表情放松自然，视线看向前方。动作连贯流畅，人体结构稳定，无变形、无跳帧、无多余人物。"""

NOTE = """## 长视频分期链 — 单段引擎 v1

**用法**：本工作流只负责「生成一段 5~10s 视频」。多段串联由 LongForm Studio 自动化程序驱动，程序会按顺序改下面 6 个字段后提交。

### 程序注入点（字段名固定，勿改名）
| 节点 | 字段 | 说明 |
|---|---|---|
| `① 角色四视图` LoadImage | image | 整版角色卡（Krea2 QuadView 输出） |
| `② 上段尾帧` LoadImage | image | 首段填起始图，之后每段由程序自动写入 |
| `③ 本段提示词` ReferenceToVideo | prompt | 见提示词库 schema |
| `④ 时长(秒)` PrimitiveFloat | value | 5~10，自动对齐 17k+5 帧网格 |
| `⑤ 画幅` ResolutionSelector | aspect_ratio / megapixels | 默认 9:16 / 0.4MP = 480×832 |
| `⑥ 种子` RandomNoise | noise_seed | 程序按段固定，保证纹理稳定 |

### 模型（已按本机库存设置）
- UNET：`Cobijada_H3_Hybrid_Uncensored_pruned_hybrid_w4a8_convrot_pruned.safetensors`
- 加速 LoRA：`TaoMate-H3-3step.safetensors`（配 `simple / 3 步`）
- CLIP：`qwen3vl_32b_minimax_h3_int8_convrot.safetensors`（type=minimax）
- VAE：视频 `minimax_h3_video_vae_fp16` / 音频 `minimax_h3_audio_vae_fp32`

> 若换回你原来的 `minimax_h3_fl2va_pruned_int8` + `lightx2v_turbo_4step`，只需改 UNET / LoRA 两个下拉，并把步数改回 4。

### 出片后
程序用 ffmpeg 取**倒数第 3 帧**作为下一段的首帧，并以真实尾帧做 0.3s 交叉淡化接缝。
单段手动检验：跑完看 `output/video/longform/` 的 mp4，确认人物没崩、首帧贴近 `②` 图。
"""

# ---- 组装 ----
nodes = []
links = []
order = [0]


def mk(t, pos, title=None, wv=None, size=None):
    n = copy.deepcopy(tpl[t])
    nid = len(nodes) + 1
    n["id"] = nid
    n["pos"] = list(pos)
    n["flags"] = {}
    n["order"] = order[0]
    n["mode"] = 0
    order[0] += 1
    if title:
        n["title"] = title
    if size:
        n["size"] = list(size)
    for i in n.get("inputs", []):
        if "link" in i:
            i["link"] = None
    for o in n.get("outputs", []):
        o["links"] = []
    if wv is not None:
        n["widgets_values"] = wv
    nodes.append(n)
    return n


def connect(a, slot, b, in_name, typ):
    lid = len(links) + 1
    if isinstance(slot, str):
        slot = [o["name"] for o in a["outputs"]].index(slot)
    ti = [i["name"] for i in b["inputs"]].index(in_name)
    links.append([lid, a["id"], slot, b["id"], ti, typ])
    b["inputs"][ti]["link"] = lid
    a["outputs"][slot]["links"].append(lid)


unet = mk("UNETLoader", (60, 80), "底模 UNET", [
    "Cobijada_H3_Hybrid_Uncensored_pruned_hybrid_w4a8_convrot_pruned.safetensors", "default"])
lora = mk("LoraLoaderModelOnly", (60, 220), "加速 LoRA", ["TaoMate-H3-3step.safetensors", 1.0])
sage = mk("MiniMaxH3MemoryEfficientSageAttentionPatch", (60, 360), "省显存注意力")
clip = mk("CLIPLoader", (60, 500), "文本编码器", [
    "qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "minimax", "default"])
vae_v = mk("VAELoader", (60, 660), "视频 VAE", ["minimax_h3_video_vae_fp16.safetensors"])
vae_a = mk("VAELoader", (60, 780), "音频 VAE", ["minimax_h3_audio_vae_fp32.safetensors"])

sheet = mk("LoadImage", (60, 940), "① 角色四视图", ["longform_sheet.jpg", "image"],
           size=(336, 420))
rz = mk("ImageResizeKJv2", (60, 1200), "尾帧对齐画幅", [480, 832, "lanczos", "crop", "0, 0, 0", "center", 32, "cpu"],
        size=(210, 336))
start = mk("LoadImage", (60, 1600), "② 上段尾帧 / 起始帧", ["longform_start.png", "image"],
           size=(336, 420))

res = mk("ResolutionSelector", (620, 700), "⑤ 画幅", ["9:16 (Portrait Widescreen)", 0.4, 32])
dur = mk("PrimitiveFloat", (620, 860), "④ 时长(秒)", [5])
math = mk("ComfyMathExpression", (620, 970), "秒 → 帧(17k+5)",
          ["max(5, round(a * 24)) + (5 - (max(5, round(a * 24)) % 17)) % 17"])

r2v = mk("MiniMaxH3ReferenceToVideo", (1120, 60), "③ 本段提示词 + 参考图", [
    PROMPT, 480, 832, 124, "match"], size=(432, 560))
guide = mk("BasicGuider", (1120, 760), "引导器")
addguide = mk("MiniMaxH3AddGuide", (1120, 560), "第0帧锚定上一段尾帧", [0], size=(300, 150))

noise = mk("RandomNoise", (1720, 60), "⑥ 种子", [20261204, "randomize"])
samp = mk("KSamplerSelect", (1720, 200), None, ["res_multistep"])
sched = mk("BasicScheduler", (1720, 320), None, ["simple", 3, 1])
sca = mk("SamplerCustomAdvanced", (1720, 480), "采样", size=(242, 400))

dec = mk("VAEDecode", (2160, 60))
deca = mk("VAEDecodeAudio", (2160, 160), "音频解码")
cv = mk("CreateVideo", (2160, 260), None, [24, 8])
sv = mk("SaveVideo", (2160, 400), "分段输出", ["video/longform/seg", "auto", "auto"], size=(441, 106))

note = mk("MarkdownNote", (620, 1120), "使用说明", [NOTE], size=(460, 560))

connect(unet, "MODEL", lora, "model", "MODEL")
connect(lora, "MODEL", sage, "model", "MODEL")
connect(sage, "model", guide, "model", "MODEL")
connect(sage, "model", sched, "model", "MODEL")
connect(clip, "CLIP", r2v, "clip", "CLIP")
connect(vae_v, 0, r2v, "vae", "VAE")
connect(vae_a, 0, r2v, "audio_vae", "VAE")
connect(sheet, "IMAGE", r2v, "ref_images.ref_image_0", "IMAGE")
connect(start, "IMAGE", rz, "image", "IMAGE")
connect(rz, "IMAGE", r2v, "ref_images.ref_image_1", "IMAGE")
connect(res, "width", r2v, "width", "INT")
connect(res, "height", r2v, "height", "INT")
connect(dur, "FLOAT", math, "values.a", "FLOAT")
connect(math, "INT", r2v, "length", "INT")
connect(r2v, "positive", addguide, "positive", "CONDITIONING")
connect(r2v, "LATENT", addguide, "latent", "LATENT")
connect(vae_v, 0, addguide, "vae", "VAE")
connect(rz, "IMAGE", addguide, "image", "IMAGE")
connect(addguide, "positive", guide, "conditioning", "CONDITIONING")
connect(r2v, "LATENT", sca, "latent_image", "LATENT")
connect(noise, "NOISE", sca, "noise", "NOISE")
connect(samp, "SAMPLER", sca, "sampler", "SAMPLER")
connect(sched, "SIGMAS", sca, "sigmas", "SIGMAS")
connect(guide, "GUIDER", sca, "guider", "GUIDER")
connect(sca, "output", dec, "samples", "LATENT")
connect(sca, "output", deca, "samples", "LATENT")
connect(vae_v, 0, dec, "vae", "VAE")
connect(vae_a, 0, deca, "vae", "VAE")
connect(dec, "IMAGE", cv, "images", "IMAGE")
connect(deca, "AUDIO", cv, "audio", "AUDIO")
connect(cv, "VIDEO", sv, "video", "VIDEO")

groups = [
    {"title": "模型加载", "bounding": [40, 40, 560, 820], "color": "#3f789e", "font_size": 24, "flags": {}},
    {"title": "参考素材", "bounding": [40, 880, 560, 1160], "color": "#8A8", "font_size": 24, "flags": {}},
    {"title": "参数与说明", "bounding": [600, 640, 520, 1080], "color": "#a1309b", "font_size": 24, "flags": {}},
    {"title": "条件构建", "bounding": [1100, 40, 500, 800], "color": "#b58b2a", "font_size": 24, "flags": {}},
    {"title": "采样", "bounding": [1700, 40, 320, 880], "color": "#88A", "font_size": 24, "flags": {}},
    {"title": "解码与输出", "bounding": [2140, 40, 500, 520], "color": "#3f789e", "font_size": 24, "flags": {}},
]

wf = {
    "id": str(uuid.uuid4()),
    "revision": 0,
    "last_node_id": len(nodes),
    "last_link_id": len(links),
    "nodes": nodes,
    "links": links,
    "groups": groups,
    "config": {},
    "extra": {},
    "version": 0.4,
}

for p in (OUT_UI, OUT_UI2):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(wf, open(p, "w", encoding="utf-8"), ensure_ascii=False)

# ---- API 格式（供自动化程序）----
WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COMFY_DYNAMICCOMBO_V3", "COMFY_AUTOGROW_V3", "IMAGEUPLOAD"}
api = {}
for n in nodes:
    if n["type"] in ("MarkdownNote", "Note"):
        continue
    ins = {}
    inputs = n.get("inputs", [])
    wv = n.get("widgets_values") or []
    wi = 0
    for i in inputs:
        if "widget" in i:
            if i["type"] == "IMAGEUPLOAD":
                wi += 1
                continue
            if wi < len(wv):
                ins[i["widget"]["name"]] = wv[wi]
            wi += 1
        elif i.get("link") is not None:
            l = next(x for x in links if x[0] == i["link"])
            ins[i["name"]] = [str(l[1]), l[2]]
    api[str(n["id"])] = {"class_type": n["type"], "inputs": ins,
                         "_meta": {"title": n.get("title", n["type"])}}

json.dump(api, open(OUT_API, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 节点角色清单（程序按角色取 id，避免硬编码）
role = {}
for nid, n in api.items():
    c, t = n["class_type"], (n.get("_meta") or {}).get("title", "")
    if c == "LoadImage" and "四视图" in t: role["sheet"] = int(nid)
    elif c == "LoadImage" and "尾帧" in t: role["start"] = int(nid)
    elif c == "MiniMaxH3ReferenceToVideo": role["prompt"] = int(nid)
    elif c == "MiniMaxH3AddGuide": role["addguide"] = int(nid)
    elif c == "RandomNoise": role["noise"] = int(nid)
    elif c == "BasicScheduler": role["scheduler"] = int(nid)
    elif c == "SaveVideo": role["save"] = int(nid)
man = os.path.join(os.path.dirname(OUT_API), "LongFormStudio", "assets", "nodes.json")
os.makedirs(os.path.dirname(man), exist_ok=True)
json.dump(role, open(man, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("nodes.json ->", role)
print("nodes=%d links=%d" % (len(nodes), len(links)))
print("UI  ->", OUT_UI)
print("UI2 ->", OUT_UI2)
print("API ->", OUT_API)
