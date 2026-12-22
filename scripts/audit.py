"""Post-generation checks with optional plan binding. No automatic commercial approval."""
from itertools import combinations
from pathlib import Path
import sys
from core import MAX_COUNT, VERSION, Invalid, keys, load, local_file, main, need, norm, positive, size, text
from geometry import describe, limits, ratio
from framing import proposal
from pixels import aligned, compare, sample

REVIEW={"support":"承托与遮挡","identity":"商品及原字","light":"光影与反射","claims":"销售承诺及配件",
        "scale":"场景比例","background":"背景","copy":"新增文字","layout":"裁切与可读性"}


def mismatch(target,w,h):
    s=size(target)
    if ":" in s:
        a,b=map(int,s.split(":"))
        return abs(w*b-h*a)>max(a,b)
    return s!=f"{w}x{h}"


def check_one(row,job,info,root):
    jid=row["id"]
    fail,wait,notes=[],[],[]
    if row.get("file") is None:
        return dict(id=jid,status="missing",errors=["尚无文件"]),None
    box=row.get("box")
    item=sample(root,row["file"],box)
    (w,h),_,_,_,alpha=item
    rec=dict(id=jid,size=[w,h],errors=fail,pending=wait,notes=notes)
    if alpha:
        notes.append("透明通道按白底计算，请另核边缘")
    g=job["geometry"] if job else row.get("geometry",{})
    need(isinstance(g,dict),"geometry 应为对象")
    if job:
        describe(g,info["traits"],info["exact_scale"])
        if mismatch(job["target_size"],w,h):
            fail.append("实际尺寸或比例与目标不符")
        elif ":" in job["target_size"]:
            a,b=map(int,job["target_size"].split(":"))
            if w*b!=h*a:
                notes.append("目标宽高比有不超过一像素的舍入差，严格交付前请对齐")
        if info["layer_lock"]:
            if row.get("layer_verified") is False:
                fail.append("原商品图层未保护")
            elif row.get("layer_verified") is not True:
                wait.append("核实原商品图层")
    else:
        wait.append("未绑定事前计划")
    rec["part"]=g.get("part",row.get("part",""))
    if rec["part"]:
        text(rec["part"],"part",360)
    if box is None:
        wait.append("缺少可见部位框")
    else:
        fraction=(box[2]-box[0])/w
        rec["width_fraction"]=round(fraction,5)
        if "frame" in g:
            lo,hi=limits(g["frame"])
            if not lo-1/w<=fraction<=hi+1/w:
                fail.append("部位宽度超出计划取景范围")
        else:
            wait.append("缺少取景范围")
        if g.get("kind")=="calibrated":
            if row.get("projection_confirmed") is True:
                a=row.get("anchor_px")
                need(positive(a) and a<=w,"参照宽度无效")
                err=(box[2]-box[0])/a/ratio(g)-1
                rec["relative_error"]=round(err,5)
                if abs(err)>.15+1e-10:
                    fail.append("投影宽比偏差超过 15%，需复核尺度")
                if "anchor_frame" in g and abs(a/w-g["anchor_frame"])>.05:
                    wait.append("参照物取景偏差超过 5 个百分点")
            else:
                wait.append("未确认测量方向和景深关系")
    if g.get("kind")!="calibrated":
        notes.append("未作实物标定，不得宣称为实际尺寸")
    if job and box is not None:
        fix=proposal(job["target_size"],w,h,box,g["frame"],row,rec.get("relative_error"))
        if fix:
            rec["correction"]=fix
    for field,label in REVIEW.items():
        if row.get(field) is False:
            fail.append(label+"不通过")
        elif row.get(field) is not True:
            wait.append(label+"待核")
    return rec,item


def audit(data,base):
    info=None
    jobs={}
    if isinstance(data,dict):
        keys(data,"plan rows")
        need(data["plan"]=="jobs.json","只读取同目录 jobs.json")
        info=load(local_file(base,"jobs.json"))
        need(isinstance(info,dict) and info.get("version")==VERSION and
             info.get("mode") in ("adapt","series","explore") and
             isinstance(info.get("jobs"),list) and 1<=len(info["jobs"])<=MAX_COUNT,
             "请使用当前版本生成的 jobs.json")
        for i,job in enumerate(info["jobs"],1):
            need(isinstance(job,dict) and job.get("id")==f"J{i:02}" and
                 "geometry" in job and "target_size" in job,"计划分镜不完整")
            jobs[job["id"]]=job
        rows=data["rows"]
    else:
        rows=data
    need(isinstance(rows,list) and 1<=len(rows)<=MAX_COUNT,"请提供 1 至 16 行审图数据")
    by_id={}
    for i,row in enumerate(rows,1):
        keys(row,"file",("id box protected_box projection_confirmed anchor_px layer_verified "+" ".join(REVIEW)
                         + ("" if jobs else " part geometry")),f"记录 {i}")
        jid=row.get("id") if jobs else f"J{i:02}"
        need(isinstance(jid,str) and jid not in by_id and (not jobs or jid in jobs),"缺少、重复或未知的任务编号")
        for k in list(REVIEW)+["layer_verified","projection_confirmed"]:
            need(row.get(k) is None or type(row[k]) is bool,k+" 应为 true、false 或 null")
        by_id[jid]=dict(row,id=jid)
    records={}
    items={}
    for jid in jobs or by_id:
        row=by_id.get(jid,dict(id=jid,file=None))
        try:
            rec,item=check_one(row,jobs.get(jid),info,base)
            if item is not None:
                items[jid]=item
        except Invalid as exc:
            rec=dict(id=jid,status="invalid",errors=[str(exc)])
        except OSError:
            rec=dict(id=jid,status="invalid",errors=["图片读取失败"])
        records[jid]=rec
    pairs=[]
    mode=info["mode"] if info else "explore"
    for i,j in combinations(items,2):
        a,b=items[i],items[j]
        left,right=records[i],records[j]
        pair=dict(pair=[i,j],**compare(a,b))
        if pair["identical_bytes"]:
            right["errors"].append("文件与 "+i+" 完全重复")
        elif pair.get("near_image") and mode!="adapt":
            right["pending"].append("整图与 "+i+" 过近，复核是否重复")
        if a[2] is not None and b[2] is not None and norm(left["part"])==norm(right["part"]):
            err=aligned(a[2],b[2])
            close=abs(left["width_fraction"]-right["width_fraction"])<.08
            pair.update(part_mae=round(err,2),check_pose=err<30 and close)
            if pair["check_pose"] and mode=="explore":
                right["pending"].append("与 "+i+" 的局部姿态及占幅接近，请并排复核")
        pairs.append(pair)
    for rec in records.values():
        if "status" not in rec:
            rec["status"]="needs_revision" if rec["errors"] else ("review_pending" if rec["pending"] else "checked")
    statuses={v["status"] for v in records.values()}
    if not items:
        status="error" if "invalid" in statuses else "awaiting_images"
    elif len(items)<len(records):
        status="partial"
    elif "needs_revision" in statuses:
        status="needs_revision"
    elif "review_pending" in statuses:
        status="review_pending"
    else:
        status="checked"
    return dict(version=VERSION,status=status,files_read=len(items),expected=len(records),
                requires_action=status!="checked",images=list(records.values()),pairs=pairs,
                note="checked 仅表示所填检查项齐全且无数值告警，不能替代上架前人工确认。")


def run(args):
    need(len(args)==1,"用法 python -B scripts/audit.py checks.json")
    p=Path(args[0]).resolve()
    result=audit(load(p),p.parent)
    if result["status"]=="error":
        raise Invalid("没有可检查的有效文件，请查看 images", "no_valid_files",images=result["images"])
    return result


if __name__=="__main__":
    sys.exit(main(run))
