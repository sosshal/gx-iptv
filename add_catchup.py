#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 channels.m3u 补上回看（catchup）参数，供酷9等支持 m3u catchup 的播放器使用。

原理：
  广西移动直播地址形如
    http://cdnrrs.gx.chinamobile.com/PLTV/77777777/224/3221225934/index.m3u8?servicetype=1
  回看地址只需把路径里的 PLTV 换成 TVOD，并把 servicetype 改成 3，再带
    &PlaySeek=YYYYMMDDHHMMSS-YYYYMMDDHHMMSS
  酷9会把节目单里已播完节目的开始/结束时间填进
    ${(b)yyyyMMddHHmmss}-${(e)yyyyMMddHHmmss}
  所以每个频道写一条 catchup-source 即可，点节目单里的旧节目就回看。

用法：
    python3 add_catchup.py channels.m3u          # 原地改写
    python3 add_catchup.py in.m3u -o out.m3u     # 另存

没有 PLTV 地址的频道（本来就不支持回看）保持原样，播放器会提示不支持回看。
"""
import argparse
import re
import sys

CATCHUP_ATTRS = ('catchup="default" '
                 'catchup-source="%s" '
                 'catchup-days="7"')
TIME_TPL = "${(b)yyyyMMddHHmmss}-${(e)yyyyMMddHHmmss}"
GLOBAL_TPL = 'playseek=' + TIME_TPL

PLTV_RE = re.compile(r"/PLTV/", re.I)
SERVICE_RE = re.compile(r"([?&])servicetype=\d+", re.I)


def catchup_source(url):
    """由直播地址推导 TVOD 回看地址模板；不是 PLTV 地址返回空串。"""
    if not PLTV_RE.search(url):
        return ""
    base = url.split("?", 1)[0]
    tvod = PLTV_RE.sub("/TVOD/", base)
    return "%s?servicetype=3&PlaySeek=%s" % (tvod, TIME_TPL)


def add_attr(line, attrs):
    """把属性插到 #EXTINF 行的末尾（逗号前）。"""
    idx = line.rfind(",")
    if idx < 0:
        return line + " " + attrs
    return line[:idx] + " " + attrs + line[idx:]


def process(text):
    lines = text.splitlines()
    if not lines:
        return text, 0
    if lines[0].startswith("#EXTM3U") and "catchup" not in lines[0]:
        lines[0] = lines[0].rstrip() + ' catchup="default" catchup-source="%s"' % GLOBAL_TPL

    out = []
    pending = None
    count = 0
    for line in lines:
        if line.startswith("#EXTINF"):
            out.append(line)
            pending = len(out) - 1
            continue
        if pending is not None and line and not line.startswith("#"):
            src = catchup_source(line.strip())
            if src and "catchup-source" not in out[pending]:
                out[pending] = add_attr(out[pending], CATCHUP_ATTRS % src)
                count += 1
            pending = None
            out.append(line)
            continue
        out.append(line)
    return "\n".join(out) + "\n", count


def main():
    ap = argparse.ArgumentParser(description="给 M3U 补回看参数")
    ap.add_argument("path", help="channels.m3u 路径")
    ap.add_argument("-o", "--output", default="", help="输出路径，默认原地改写")
    args = ap.parse_args()

    with open(args.path, "r", encoding="utf-8") as fh:
        text = fh.read()
    new_text, n = process(text)
    with open(args.output or args.path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(new_text)
    print("已写入回看参数：%d 个频道 -> %s" % (n, args.output or args.path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
