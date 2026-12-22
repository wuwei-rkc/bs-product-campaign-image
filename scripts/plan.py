"""Select independent proposals. Only writes local instructions and review forms."""
from itertools import combinations
from math import comb
from pathlib import Path
import re
import sys

from core import MAX_COUNT, VERSION, Invalid, alias, dumps, keys, load, main, need, norm, size, text
from geometry import describe

TRAITS = set("small precision wearable flexible clear large set fit_reference".split())
BG = {
    "keep": "锁定原背景、环境与已有道具，只做用户指定的适配，禁止更换场景。",
    "replace": "原图仅作商品外观依据。重建周围环境，处理孔洞和旧阴影，不带回旧布景。",
    "design": "按本屏构图组织场景，延续系列视觉语言。"
}


def requests(visual, pattern):
    # Narrow text check for common contradictions. Remove only the negated action,
    # never a whole clause which might also contain a conflicting positive request.
    negative = r"(?:严禁|切勿|不允许|不可以|不要|禁止|不可|无需|不得|不能|避免|不|勿)(?:再|继续|直接)?"
    remaining = re.sub(negative + "(?:" + pattern + ")", "", visual)
    return re.search(pattern, remaining) is not None


def candidate(c, d, traits, background):
    keys(c, "question evidence visual size supported quality tags geometry",
         "text copy_approved slot", "候选")
    need(c["supported"] is True, "缺少商品依据")
    need(type(c["quality"]) is int and 6 <= c["quality"] <= 10, "评分须为 6 至 10 的整数")
    for k in ("question", "evidence", "visual"):
        text(c[k], k)
    target = size(c["size"])
    slot = c.get("slot", 0)
    need(type(slot) is int and 0 <= slot <= d["count"], "slot 超出目标数量")
    tags = c["tags"]
    need(isinstance(tags, list) and len(tags) == 6, "须有六个可比较的创意标签")
    tags = tuple(norm(text(s, "标签", 100)) for s in tags)
    copy = c.get("text", "")
    need(isinstance(copy, str), "排版文案应为字符串")
    if norm(copy) in ("无", "不新增文字", "不新增文字。", "无新增文字", "无文字", "无文案", "不加字", ""):
        copy = ""
    if copy:
        text(copy, "文案", 500)
        need(c.get("copy_approved") is True, "文案未确认，勿带入成品")
    desc = describe(c["geometry"], traits, d.get("exact_scale", False))
    visual = norm(c["visual"] + d.get("continuity", ""))
    need(not requests(visual, r"(?:添加|排印|写上|印上|叠加|标注)(?:标题|文案|广告词|促销语|价格)|"
                              r"(?:限时特价|全网最低|买一送一|到手价|立即抢购|百分百有效)"),
         "底图混入营销要求，请将已确认的文案单独放入 text")
    if background == "replace":
        need(not requests(visual, "保留原(?:图)?(?:背景|布景|场景)|背景不变|沿用原场景"),
             "换景与保留原背景冲突")
    if background == "keep":
        need(not requests(visual, "替换原?背景|更换背景|重建背景|移除原背景|换成新场景|更换场景|换场景"),
             "固定背景与换景冲突")
    if "wearable" in traits and c["geometry"]["contact"] == "rest":
        need(not re.search("无支[架撑].{0,6}(直立|竖立)|悬浮在", visual), "姿态与承托冲突")
    if d.get("layer_lock", False):
        need(not requests(visual,"改换视角|旋转到背面|重绘商品|重绘表盘"), "原图层保护不支持重建商品视角")
    return dict(c=c, tags=tags, slot=slot, target=target, copy=copy, desc=desc)


def choose(pool, mode, count, background):
    slotted = any(item["slot"] for item in pool.values())
    need(not slotted or all(item["slot"] for item in pool.values()), "分版位时请为每个候选标明 slot")
    distance = {}
    conflicts = {i: set() for i in pool}
    for i, j in combinations(pool, 2):
        a, b = pool[i], pool[j]
        x, y = a["c"], b["c"]
        t, u = a["tags"], b["tags"]
        diff = sum(p != q for p, q in zip(t, u))
        distance[i, j] = diff
        bad = slotted and a["slot"] == b["slot"]
        same = norm(x["visual"]) == norm(y["visual"])
        if mode == "adapt":
            bad |= same and a["target"] == b["target"] and a["copy"] == b["copy"]
        elif mode == "series":
            bad |= same or norm(x["question"]) == norm(y["question"])
        else:
            g, h = x["geometry"], y["geometry"]
            close = abs(sum(g["frame"]) - sum(h["frame"])) < 0.20
            same_pose = norm(g["pose"]) == norm(h["pose"])
            bad |= same or diff < 3 or t[1:4] == u[1:4] or (t[0] == u[0] and background != "keep")
            bad |= same_pose and t[1:3] == u[1:3] and close
        if bad:
            conflicts[i].add(j)
            conflicts[j].add(i)

    def quality(group):
        scores = sum(pool[i]["c"]["quality"] for i in group)
        spread = min((distance[i, j] for i, j in combinations(sorted(group), 2)), default=0)
        return scores * 2 + (spread if mode == "explore" else 0)

    # Exact selection for short lists. Use a bounded beam for a large catalogue.
    exact = comb(len(pool), count) <= 50000
    if exact:
        ok = (g for g in combinations(pool, count) if not any(j in conflicts[i] for i,j in combinations(g, 2)))
    else:
        order = sorted(pool, key=lambda i: -pool[i]["c"]["quality"])
        frontier = [()]
        for k in range(count):
            expanded = [old + (j,) for old in frontier for j in order
                        if (not old or j > old[-1]) and all(j not in conflicts[i] for i in old)
                        and sum(index > j for index in pool) >= count-k-1]
            frontier = sorted(expanded, key=quality, reverse=True)[:96]
        ok = frontier
    best = max(ok, key=quality, default=())
    return sorted(best, key=lambda i: pool[i]["slot"]), distance, exact


def plan(d):
    keys(d, "mode count reference identity candidates",
         "exclude continuity background traits exact_scale layer_lock max_calls", "任务")
    mode, n = d["mode"], d["count"]
    need(mode in ("explore", "series", "adapt"), "mode 须为 explore、series 或 adapt")
    need(type(n) is int and 1 <= n <= MAX_COUNT, "每批 1 至 16 个目标，长任务请分批")
    calls = d.get("max_calls", n)
    need(type(calls) is int and 0 <= calls <= 2*n, "max_calls 为 0 至目标数两倍的整数")
    ref = alias(d["reference"])
    identity = text(d["identity"], "identity")
    for k in ("exact_scale", "layer_lock"):
        need(type(d.get(k, False)) is bool, k + " 必须为布尔值")
    traits = d.get("traits", [])
    need(isinstance(traits, list) and all(isinstance(k, str) and k in TRAITS for k in traits), "traits 标签无效")
    traits = set(traits)
    if re.search(r"腕表|手表|表壳|怀表|\bwatch\b", identity, re.I):
        traits.update(["wearable", "precision", "small"])
    if re.search(r"耳钉|戒指|耳环|袖扣", identity):
        traits.update(["small", "wearable"])
    bg = d.get("background", {"adapt":"keep", "series":"design", "explore":"replace"}[mode])
    need(isinstance(bg, str) and bg in BG, "background 无效")
    need(bg != "design" or mode == "series", "design 适用于系列图")
    if bg == "replace":
        text(d.get("exclude"), "换景时的 exclude")
    if "exclude" in d:
        text(d["exclude"], "exclude")
    continuity = text(d["continuity"], "continuity") if "continuity" in d else ""
    if mode == "series":
        need(continuity, "系列图需要说明统一的视觉要求 continuity")
    candidates = d["candidates"]
    minimum = 2*n if mode == "explore" and n > 1 else n
    need(isinstance(candidates, list) and minimum <= len(candidates) <= 48,
         f"本批需 {minimum} 至 48 个候选，数量指方案数，不是出图次数")
    pool, rejected = {}, {}
    for i, c in enumerate(candidates, 1):
        try:
            pool[i] = candidate(c, d, traits, bg)
        except Invalid as exc:
            rejected[str(i)] = str(exc)
    if len(pool) < n:
        raise Invalid("有效候选数量不足，请只补齐缺口", "insufficient", rejected=rejected)
    best, distance, exact = choose(pool, mode, n, bg)
    if not best:
        raise Invalid("未找到兼容组合，请检查重复场景、姿态、版位或缩小批次", "conflict", rejected=rejected)
    jobs = []
    for number, index in enumerate(best, 1):
        a = pool[index]
        c = a["c"]
        lock = "原商品图层不重绘，若无法保护请停止图像编辑。" if d.get("layer_lock") else ""
        layout = "请为后期排字留出清晰空间。" if a["copy"] else ""
        prompt = (f"{c['visual']}。{BG[bg]}{continuity}。商品依据为{identity}。{lock}"
                  f"{a['desc']}本图突出{c['evidence']}。{a['target']}，只输出一张图。"
                  f"保留商品原字和标识，不增加营销文字或未知配件。{layout}").replace("。。", "。")
        jobs.append(dict(id=f"J{number:02}", candidate=index, reference=ref, question=c["question"],
                         target_size=a["target"], geometry=c["geometry"], prompt=prompt, overlay=a["copy"]))
    return dict(version=VERSION, status="brief_ready", image_generated=False, review="pending",
                mode=mode, traits=sorted(traits), background=bg, max_calls=calls,
                layer_lock=d.get("layer_lock", False), exact_scale=d.get("exact_scale", False),
                exclude=d.get("exclude",""), jobs=jobs, rejected=rejected,
                selection="exact" if exact else "bounded",
                label_distances=[[i,j,distance[i,j]] for i,j in combinations(sorted(best),2)])


def write_plan(out, dest):
    # Validation first. Reserve a fresh directory, then write jobs.json last as the commit marker.
    files = {f"prompt-{i:02}.txt": job["prompt"] + "\n" for i,job in enumerate(out["jobs"],1)}
    checks = {"plan":"jobs.json","rows":[{"id":j["id"], "file":None, "box":None} for j in out["jobs"]]}
    files["checks.json"] = dumps(checks)
    files["jobs.json"] = dumps(out)
    need(len(files["jobs.json"].encode()) <= 2*1024*1024, "结果过大，请分批")
    dest.mkdir(parents=True, exist_ok=False)
    created = []
    try:
        for name, content in files.items():
            path = dest / name
            with path.open("x", encoding="utf-8", newline="\n") as f:
                created.append(path)
                f.write(content)
    except Exception:
        for path in created:
            try:
                path.unlink()
            except OSError:
                pass
        try:
            dest.rmdir()
        except OSError:
            pass
        raise


def run(args):
    need(len(args) == 2, "用法 python -B scripts/plan.py plan.json 新目录")
    out = plan(load(Path(args[0])))
    write_plan(out, Path(args[1]))
    return {k:out[k] for k in ("version","status","image_generated","max_calls","rejected")} | {"count":len(out["jobs"])}


if __name__ == "__main__":
    sys.exit(main(run))
