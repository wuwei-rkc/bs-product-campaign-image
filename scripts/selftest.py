"""In-memory smoke tests. No files, API calls or chargeable generation."""
from copy import deepcopy
import sys

from core import VERSION, Invalid, main, need
from plan import plan


def example():
    c = dict(question="轮廓是否清楚", evidence="主体外沿",
             visual="测试任务，仅验证主体外沿", size="1200×1200",
             quality=8, supported=True, tags=["一","二","三","四","五","六"],
             geometry=dict(kind="isolated",part="主体",frame=[.4,.7],contact="rest",
                           cues="none",support="底部贴合水平承托面",camera="平视",
                           lighting="落影贴合",protect="原始外沿",pose="稳定放置"))
    return dict(mode="explore",count=1,identity="自检用几何体",reference="A",
                exclude="旧布景",max_calls=0,candidates=[c])


def run(args):
    need(not args,"用法 python -B scripts/selftest.py")
    passed=[]
    d=example()
    result=plan(d)
    need(not result["image_generated"] and result["max_calls"]==0,"规划状态错误")
    passed.append("zero_calls")
    need(result["jobs"][0]["target_size"]=="1200x1200","尺寸解析错误")
    passed.append("size")
    out=plan(dict(d,mode="adapt"))
    need(out["background"]=="keep","保留背景错误")
    passed.append("keep")
    def must_fail(case,label):
        try:
            plan(case)
        except Invalid:
            passed.append(label)
            return
        raise Invalid("未拦截 "+label)
    must_fail(dict(d,exact_scale=True),"unknown_scale")
    must_fail(dict(d,count=2,candidates=d["candidates"]*4),"repeated_scene")
    case=deepcopy(d)
    case["candidates"][0]["text"]="待审批"
    must_fail(case,"copy")
    case=deepcopy(d)
    case["identity"]="腕表"
    case["candidates"][0]["geometry"].update(kind="soft",pose="直立",frame=[.12,.25])
    must_fail(case,"unstable")
    case["candidates"][0]["geometry"].update(pose="平放",frame=[.4,.5])
    must_fail(case,"oversize")
    try:
        from PIL import features
        media={"pillow":True,"webp":bool(features.check("webp"))}
    except (ImportError,OSError):
        media={"pillow":False,"webp":False}
    return dict(version=VERSION,status="ok",planning_tests=passed,media=media,
                image_generated=False,note="只检查本地策划与可选依赖，未调用或验证出图工具。")


if __name__=="__main__":
    sys.exit(main(run))
