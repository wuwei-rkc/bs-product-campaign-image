"""Bounded still-image metrics. All comparisons are advisory."""
from functools import lru_cache
from pathlib import Path
import hashlib
import warnings
from core import MAX_PIXELS, Invalid, local_file, need


@lru_cache(maxsize=1)
def pillow():
    try:
        from PIL import Image, ImageChops, ImageOps, ImageStat
    except ImportError:
        raise Invalid("此项需要 Pillow。可改用宿主目检，策划不需要 Pillow", "pillow_missing") from None
    return Image, ImageChops, ImageOps, ImageStat


def sample(root, file, box=None):
    Image, _, ImageOps, _ = pillow()
    path = local_file(root, file)
    expected = {".png":"PNG",".webp":"WEBP",".jpg":"JPEG",".jpeg":"JPEG"}.get(path.suffix.lower())
    need(expected, "审图支持 PNG、WebP 和 JPEG")
    need(0 < path.stat().st_size <= 32*1024*1024, "图片为空或超过 32 MiB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path, formats=[expected]) as pic:
                need(pic.width * pic.height <= MAX_PIXELS, "图片超过 2400 万像素，请单独检查")
                need(getattr(pic,"n_frames",1)==1, "请使用静态图片")
                im = ImageOps.exif_transpose(pic)
                w,h = im.size
                if box is not None:
                    need(isinstance(box,list) and len(box)==4 and all(type(k) is int for k in box),
                         "box 须为四个像素整数")
                    x,y,X,Y=box
                    need(0<=x<X<=w and 0<=y<Y<=h, "box 超出校正方向后的图片边界")
                alpha = "A" in im.getbands() or "transparency" in im.info
                if alpha:
                    rgba=im.convert("RGBA")
                    channel=rgba.getchannel("A")
                    need(channel.getbbox() is not None, "图片全透明，不能作为成品")
                    rgb=Image.new("RGB", im.size, "white")
                    rgb.paste(rgba,mask=channel)
                else:
                    rgb=im.convert("RGB")
                thumb=rgb.resize((96,96))
                patch=rgb.crop(box).resize((96,96)) if box is not None else None
        sha=hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda:f.read(65536),b""):
                sha.update(chunk)
        return (w,h),thumb,patch,sha.digest(),alpha
    except Invalid:
        raise
    except Exception:
        raise Invalid("图像无法解码、格式与后缀不一致或缺少对应解码能力", "image_decode") from None


def difference(first, second):
    _,ImageChops,_,ImageStat=pillow()
    return sum(ImageStat.Stat(ImageChops.difference(first,second)).mean)/3


def compare(a,b):
    whole=difference(a[1],b[1])
    bands=[(0,0,96,12),(0,84,96,96),(0,12,12,84),(84,12,96,84)]
    edges=sum(difference(a[1].crop(r), b[1].crop(r)) for r in bands)/4
    w,h=a[0]
    W,H=b[0]
    out=dict(identical_bytes=a[3]==b[3],aspect_comparable=abs(w*H/(h*W)-1)<.02)
    if out["aspect_comparable"]:
        out.update(full_mae=round(whole,2),edge_mae=round(edges,2),
                   near_image=whole<6,similar_edges=edges<12)
    return out


def aligned(a,b):
    ref=a.crop((5,5,91,91))
    return min(difference(ref,b.crop((x,y,x+86,y+86))) for x in range(11) for y in range(11))
