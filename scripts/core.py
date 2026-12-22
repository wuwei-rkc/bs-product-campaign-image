"""Shared offline validation and JSON CLI helpers. No external services."""
import json
import math
import re
import sys
import unicodedata
from pathlib import Path, PureWindowsPath

VERSION = "5.0.0"
MAX_COUNT = 16
MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELS = 24_000_000


class Invalid(ValueError):
    def __init__(self, message, code="invalid_input", **details):
        super().__init__(message)
        self.code = code
        self.details = details


def need(ok, msg):
    if not ok:
        raise Invalid(msg)


def positive(x):
    return type(x) in (float, int) and 0 < x <= 10**9 and math.isfinite(x)


def text(s, label, limit=1600):
    need(isinstance(s, str) and 0 < len(s.strip()) <= limit, label + " 应为非空、长度合适的文字")
    need(not any(unicodedata.category(c) in ("Cs", "Cc") and c not in "\r\n\t" for c in s),
         label + " 含非法字符")
    need(not re.fullmatch(r"[<＜][^<>]+[>＞]", s.strip()), label + " 仍为示意值")
    need(not re.search(r"(?i)(?:https?://|data:image/|sk-[a-z0-9_-]{18,}|bearer\s+\S{8,}|"
                       r"(?:api[_-]?key|access[_-]?token|password)\s*[:=]\s*\S+)", s),
         label + " 疑似含链接或凭据，请改用脱敏内容")
    return s.strip()


def norm(s):
    return "".join(unicodedata.normalize("NFKC", s).casefold().split())


def alias(s):
    s = text(s, "reference", 160)
    need(not re.search(r'[\\/:*?"<>|\r\n\t]', s) and s not in (".", ".."),
         "reference 请用附件别名或文件名，不传路径和链接")
    return s


def keys(d, required, optional="", label="输入"):
    need(isinstance(d, dict), label + " 应为对象")
    missing = set(required.split()) - set(d)
    need(not missing, label + " 缺少 " + "、".join(sorted(missing)))
    need(not set(d).difference((required + " " + optional).split()), label + " 存在未定义字段，请核对接口")


def size(s):
    value = norm(text(s, "size", 40)).replace("×", "x").replace("*", "x")
    m = re.fullmatch(r"([1-9]\d{0,4})(x|:)([1-9]\d{0,4})(px)?", value)
    need(m and not (m[2] == ":" and m[4]), "size 示例 1200x1200 或 3:4")
    a, b = int(m[1]), int(m[3])
    if m[2] == ":":
        k = math.gcd(a, b)
        return f"{a//k}:{b//k}"
    need(a * b <= MAX_PIXELS, "单图超过本地审图像素预算，请分屏或用宿主检查")
    return f"{a}x{b}"


def _unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "JSON 有重复键")
        out[key] = value
    return out


def _finite(s):
    x = float(s)
    need(math.isfinite(x), "JSON 数值应有限")
    return x


def load(path):
    need(path.is_file(), "找不到 JSON 文件")
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    need(len(raw) <= MAX_BYTES, "JSON 超过 2 MiB，请分批")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique,
                      parse_constant=_finite, parse_float=_finite)


def dumps(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def local_file(root, name):
    name = text(name, "file", 512)
    win = PureWindowsPath(name)
    need(not win.drive and not win.root and ":" not in name and ".." not in win.parts,
         "图片须位于清单目录或其子目录，用相对路径")
    root = root.resolve()
    path = root
    for part in win.parts:
        need(not re.match(r"(?i)^(con|prn|aux|nul|conin\$|conout\$|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)", part) and not part.endswith((" ", ".")),
             "名称不适合本地文件")
        path = path / part
        need(not path.is_symlink() and not getattr(path, "is_junction", lambda: False)(),
             "不接受链接图片或链接目录")
    path = path.resolve()
    need(root in path.parents and path.is_file(), "图片不存在或超出清单目录")
    return path


def main(fn):
    """Return one JSON object on stdout, exit 2 on input or dependency errors."""
    try:
        data = fn(sys.argv[1:])
        payload, status = dumps(data), 0
    except Invalid as e:
        payload = dumps(dict(status="error", code=e.code, message=str(e), **e.details))
        status = 2
    except Exception as e:
        if isinstance(e, FileExistsError):
            error = ("exists", "输出目录已存在，请使用新目录。旧文件未改动")
        elif isinstance(e, (UnicodeError, json.JSONDecodeError, RecursionError, ValueError)):
            error = ("bad_input", "请检查 UTF-8 JSON、字段类型与嵌套深度")
        elif isinstance(e, OSError):
            error = ("io", "本地文件不可用，请检查路径、格式、权限和剩余空间")
        else:
            error = ("unexpected", "未完成，请保留脱敏输入并记录版本与错误类型 " + type(e).__name__)
        payload, status = dumps(dict(status="error", code=error[0], message=error[1])), 2
    sys.stdout.buffer.write(payload.encode("utf-8"))
    return status
