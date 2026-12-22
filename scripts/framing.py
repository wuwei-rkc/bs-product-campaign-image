"""Recommend whole-frame coordinates. This module never writes or edits an image."""
import math
from core import need, size


def proposal(target, w, h, box, bounds, row, relative_error=None):
    if row.get("scale") is False or (relative_error is not None and abs(relative_error) > .150000001):
        return dict(action="restage", instruction="实物相对比例异常。重排商品与参照物，同步更新接触影和反射，整体裁扩无效。")
    if row.get("support") is False or row.get("light") is False:
        return dict(action="restage", instruction="先修复姿态、支撑和光向，再检查取景。")
    x,y,X,Y=box
    width=X-x
    lo,hi=bounds
    if lo-1/w <= width/w <= hi+1/w:
        return None
    if row.get("scale") is not True or row.get("support") is not True:
        return dict(action="check_scene",instruction="先排除巨物感与支撑错误，再计算整体取景。")
    a,b=map(int, size(target).replace("x",":").split(":"))
    factor=math.gcd(a,b)
    a,b=a//factor,b//factor
    mid=round(width/((lo+hi)*.5*a))
    first=max(1,math.ceil(width/(hi*a)-1e-10))
    last=math.floor(width/(lo*a)+1e-10)
    if width/w>hi:
        first=max(first,math.ceil(w/a),math.ceil(h/b))
    else:
        safe=row.get("protected_box")
        if safe is None:
            return dict(action="mark_protected_area",instruction="先框选完整商品、必要阴影和文字安全区，再计算裁切。")
        need(isinstance(safe,list) and len(safe)==4 and all(type(i)==int for i in safe),
             "protected_box 应为四个像素整数")
        L,T,R,B=safe
        need(0<=L<=x<X<=R<=w and 0<=T<=y<Y<=B<=h,"安全区须在图内并包含测量框")
        first=max(first,math.ceil((R-L)/a),math.ceil((B-T)/b))
        last=min(last,w//a,h//b)
    if first>last:
        return dict(action="recompose",instruction="画幅、占比和保留区域不能同时满足，请更换构图。")
    k=max(first,min(mid,last))
    W,H=a*k,b*k
    result=dict(canvas=[W,H],predicted_width_fraction=round(width/W,5),
                caution="仅为中间画布建议，需保留原物与阴影，核对商品、边缘、分辨率及最终交付尺寸。")
    if width/w>hi:
        dx,dy=(W-w)//2,(H-h)//2
        result.update(action="extend_background",padding_ltrb=[dx,dy,W-w-dx,H-h-dy],
                      instruction=f"原画面不拉伸，向左、上、右、下分别扩 {dx}、{dy}、{W-w-dx}、{H-h-dy} 像素，仅续接周围环境。")
    else:
        l=max(0,R-W,min((w-W)//2,L,w-W))
        t=max(0,B-H,min((h-H)//2,T,h-H))
        result.update(action="crop",crop_ltrb=[l,t,l+W,t+H],
                      instruction="裁切全图，不单独放大商品。裁切框右下为开区间。")
    return result
