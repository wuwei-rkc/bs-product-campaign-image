"""Composition is not physical size. All real lengths come from the operator."""
from core import need, norm, positive, text, keys

FIELDS = "kind part frame support camera lighting protect pose"
METRIC = "product_mm anchor_mm anchor anchor_frame source parallel depth_ratio"
AUX = "contact cues"
KINDS = ("soft", "isolated", "detail", "calibrated")
CONTACTS = ("rest", "mounted", "worn", "held", "hanging", "installed")


def limits(r):
    need(isinstance(r, list) and len(r) == 2 and all(map(positive, r)) and r[0] <= r[1] <= 1,
         "frame 应为画宽占比，0 < 下限 ≤ 上限 ≤ 1")
    return r


def ratio(g):
    need(g.get("parallel") is True, "比较方向或成像面不可比，请补充视角")
    for k in ("product_mm", "anchor_mm", "depth_ratio"):
        need(positive(g.get(k)) and g[k] >= 0.000001, k + " 需为有据的正数")
    need(norm(text(g.get("source"), "source")) not in ("无", "未知", "估计", "猜测", "待定"),
         "请记录可靠的尺寸与深度来源")
    return g["product_mm"] / g["anchor_mm"] * g["depth_ratio"]


def describe(g, traits=(), exact=False):
    need(isinstance(g, dict), "缺少 geometry")
    kind = g.get("kind")
    need(kind in KINDS, "kind 无效")
    keys(g, FIELDS + (" " + METRIC if kind == "calibrated" else ""), AUX, "geometry")
    for key in ("part", "support", "camera", "lighting", "protect", "pose"):
        text(g[key], key, 360)
    lo, hi = limits(g["frame"])
    need(not exact or kind == "calibrated", "精确尺寸对比需要标定证据")
    cues = g.get("cues", "comparable" if kind == "calibrated" else None)
    contact = g.get("contact")
    need(contact in CONTACTS, "请标记实际承托方式 contact")
    need(cues in ("none", "distant", "comparable"), "请标记画面中的尺度参照 cues")
    need((cues == "comparable") == (kind == "calibrated"), "强尺度参照需标定，无法标定时移除近处道具")
    need(norm(g["support"]) not in ("无", "无支架", "悬浮", "未知", "不适用", "待定"), "请明确承托点")
    if "wearable" in traits and contact == "rest":
        need(not any(k in norm(g["pose"] + g["support"]) for k in ("竖立", "直立", "站立", "立放")),
             "穿戴小件不能无支撑直立，请改平放或有据的展示架")
    if "small" in traits and kind == "soft":
        need(hi <= 0.33, "小件未标定环境图触发保守取景提示，缩小占幅或改为明确的特写/独立展示")
    if contact in ("worn", "held") and kind != "calibrated":
        need("fit_reference" in traits, "佩戴或手持需对应参考或可核对的尺度")
    if "precision" in traits:
        need(len(norm(g["protect"])) >= 4, "请列出需要逐项比对的标识或结构")
    guidance = {
        "soft":"近处不放显眼的尺度参照物，环境仅作氛围。借焦点而非放大主体突出商品。",
        "isolated":"清楚呈现商品轮廓，不加入容易误判大小的物体。",
        "detail":"明确为局部特写，按计划裁切，勿暗示真实尺寸。",
        "calibrated":""
    }[kind]
    if kind == "calibrated":
        anchor = text(g["anchor"], "anchor", 128)
        a = g["anchor_frame"]
        need(positive(a) and a <= 1, "参照部位画宽占比无效")
        r = ratio(g)
        need(lo - 1e-10 <= a * r <= hi + 1e-10, "实物投影比例与取景冲突，请重排")
        guidance = f"让{anchor}的可见宽度约占画宽{a:.2%}，目标部位投影宽为其约{r:.4g}倍。"
    return (f"{g['part']}可见宽度占画宽{lo:.1%}至{hi:.1%}。{guidance}"
            f"姿态与支撑：{g['pose']}，{g['support']}。机位：{g['camera']}。"
            f"光影：{g['lighting']}。严格保留{g['protect']}。")
