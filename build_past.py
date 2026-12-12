#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「过去几天」的节目单 epg-past.xml（回看用）。

数据源：112114 的全量 XMLTV（含最近一周），镜像任选其一：
    https://epg.cdn.loc.cc/xml
    https://epg.163189.xyz/pp.xml.gz
    https://epg.112114.xyz/pp.xml.gz
一次下载 5MB 左右，解压后过滤出「昨天、前天…」，写成 XMLTV。
channel id 与 channels.m3u 的 tvg-id 一致，generate_epg.py 合并进 epg.xml；
酷9 点节目单里已播完的节目，就会用 catchup-source 生成回看地址。

用法：
    python3 build_past.py                 # 最近 3 天（不含今天）
    python3 build_past.py --days 5
    python3 build_past.py --out epg-past.xml
"""
import argparse
import gzip
import logging
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import generate as g
from epg_merge import alias_key, clean

CST = timezone(timedelta(hours=8))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

SOURCES = (
    "https://epg.cdn.loc.cc/xml",
    "https://epg.163189.xyz/pp.xml.gz",
    "https://epg.112114.xyz/pp.xml.gz",
)

log = logging.getLogger("past")


def download(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data


def parse_start(value):
    """'20261211060000 +0800' -> datetime"""
    s = clean(value)
    if not s:
        return None
    for fmt in ("%Y%m%d%H%M%S %z", "%Y%m%d%H%M%S%z"):
        try:
            return datetime.strptime(s, fmt).astimezone(CST)
        except ValueError:
            continue
    return None


def fetch_bulk(days):
    """下载并解析全量 XMLTV，只保留目标日期范围内的节目。"""
    wanted = {d.strftime("%Y%m%d") for d in days}
    lo = min(days)
    hi = max(days) + timedelta(days=1)
    for url in SOURCES:
        try:
            data = download(url)
        except Exception as exc:  # noqa: BLE001
            log.warning("源不可用 %s: %s", url, exc)
            continue
        log.info("已下载 %s（%.1f MB）", url, len(data) / 1048576.0)
        names = {}   # channel id -> display-name
        rows = []    # (channel id, start, stop, title)
        try:
            for event, elem in ET.iterparse(_Bytes(data), events=("end",)):
                tag = elem.tag
                if tag == "channel":
                    cid = clean(elem.get("id"))
                    dn = next((clean(n.text) for n in elem.findall("display-name") if clean(n.text)), "")
                    if cid:
                        names[cid] = dn or cid
                    elem.clear()
                elif tag == "programme":
                    cid = clean(elem.get("channel"))
                    start = elem.get("start") or ""
                    if cid and start[:8] in wanted:
                        title = next((clean(n.text) for n in elem.findall("title") if clean(n.text)), "")
                        s = parse_start(start)
                        e = parse_start(elem.get("stop"))
                        if title and s and e:
                            if s < lo:
                                s = lo
                            if e > hi:
                                e = hi
                            if e > s:
                                rows.append((cid, s, e, title))
                    elem.clear()
        except Exception as exc:  # noqa: BLE001
            log.warning("解析失败 %s: %s", url, exc)
            continue
        if rows:
            log.info("命中节目 %d 条，频道 %d 个", len(rows), len(names))
            return names, rows
        log.warning("该源没有目标日期的节目")
    return {}, []


class _Bytes:
    """给 iterparse 提供文件对象接口。"""

    def __init__(self, data):
        import io
        self._f = io.BytesIO(data)

    def read(self, n=-1):
        return self._f.read(n)


def fmt(dt):
    return dt.strftime("%Y%m%d%H%M%S %z")


def main():
    ap = argparse.ArgumentParser(description="生成回看用历史节目单")
    ap.add_argument("--days", type=int, default=3, help="往前几天（不含今天），默认 3")
    ap.add_argument("--out", default="epg-past.xml")
    ap.add_argument("--min-channels", type=int, default=int(os.environ.get("MIN_CHANNELS", "20")))
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    today = datetime.now(CST).replace(hour=0, minute=0, second=0, microsecond=0)
    days = [today - timedelta(days=i) for i in range(1, max(1, args.days) + 1)]

    try:
        raw = g.fetch(g.CHANNELS_URL)
        recs, st = g.build_records(g.channel_list(raw))
        if st["valid"] < args.min_channels:
            log.error("有效频道仅 %d，低于阈值，跳过", st["valid"])
            return 2
    except Exception as exc:  # noqa: BLE001
        log.error("频道表抓取失败：%s", exc)
        return 2

    seen, uniq = set(), []
    for r in recs:
        tid = r.get("tvg_id")
        if tid and tid not in seen:
            seen.add(tid)
            uniq.append(r)

    by_alias = {}
    for r in uniq:
        for key in (r.get("tvg_id"), r.get("name")):
            a = alias_key(key)
            if a:
                by_alias.setdefault(a, r)

    names, rows = fetch_bulk(days)
    if not rows:
        log.warning("没有拿到历史节目，保留旧文件")
        return 0

    picked = {}
    miss = set()
    for cid, s, e, title in rows:
        rec = by_alias.get(alias_key(names.get(cid, cid))) or by_alias.get(alias_key(cid))
        if not rec:
            miss.add(cid)
            continue
        picked.setdefault(rec["tvg_id"], []).append((s, e, title))

    total = sum(len(v) for v in picked.values())
    log.info("对齐到本项目频道 %d/%d，节目 %d 条（未匹配 %d 个源频道）",
             len(picked), len(uniq), total, len(miss))
    if not picked:
        log.warning("没有对齐到任何频道，保留旧文件")
        return 0

    tv = ET.Element("tv", {
        "generator": "gx-iptv-github",
        "source": "112114 全量 EPG 的历史节目，用于回看",
    })
    for rec in uniq:
        node = ET.SubElement(tv, "channel", {"id": rec["tvg_id"]})
        d = ET.SubElement(node, "display-name", {"lang": "zh"})
        d.text = rec["name"]
        if rec.get("logo"):
            ET.SubElement(node, "icon", {"src": rec["logo"]})

    for tid, items in picked.items():
        for s, e, title in sorted(items):
            node = ET.SubElement(tv, "programme", {
                "channel": tid, "start": fmt(s), "stop": fmt(e)})
            t = ET.SubElement(node, "title", {"lang": "zh"})
            t.text = title

    if hasattr(ET, "indent"):
        ET.indent(tv, space="  ")
    xml = ET.tostring(tv, encoding="UTF-8", xml_declaration=True).decode("utf-8")
    g.write(args.out, xml)
    log.info("已生成 %s（%d 频道 / %d 条节目）", args.out, len(picked), total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
