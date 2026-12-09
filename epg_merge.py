#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外部 XMLTV EPG 源解析与多源合并。

按天 + 逐级择优（不是按节目混合），生成今明两天（EPG_DAYS=2）节目。
每一天对每个频道独立选源，因为 112114 只提供当天节目：
  1) 112114：该天有节目就用
  2) 电视猫（老张 EPG 51zmt 镜像，与 liliu.serv00.net/epg 同源）：该天 112114 没有才用
  3) 广西移动官方「当前节目」：以上都没有、且落在该天时用
  4) 占位：该天全都没有（不跨天）
可选自定义源（如广西电信镜像）通过环境变量 TELECOM_EPG_URL 追加。
"""
import gzip
import logging
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
EPG_DAYS = 2  # 生成今天 + 明天两天的节目
log = logging.getLogger("epg.merge")


class EPGSourceError(RuntimeError):
    pass


def clean(v):
    if v is None:
        return ""
    if isinstance(v, bytes):
        v = v.decode("utf-8", "replace")
    s = "".join(" " if ord(c) < 32 or ord(c) == 127 else c for c in str(v))
    return re.sub(r"\s+", " ", s).strip().replace('"', "'")


def alias_key(name):
    """频道名归一化，用于把本项目 tvg-id 映射到外部源频道。"""
    s = clean(name)
    if not s:
        return ""
    s = re.sub(r"^(?:H\.?\s?26[45]|HEVC|AVC)[\s\-_—]*", "", s, flags=re.I)
    s = re.sub(r"^(CCTV|CGTN|CETV)[\s\-_—]+", lambda m: m.group(1).upper(), s, flags=re.I)
    s = re.sub(r"^(?:广西|GX)[\s\-_—]+", "", s, flags=re.I)
    for _ in range(3):
        t = re.sub(r"[\s\-_—]*\d+(?:\.\d+)?\s*[MK]$", "", s, flags=re.I)
        t = re.sub(r"[\s\-_—]*(?:标清|高清|超高清|超清|蓝光)\s*\d*(?:\.\d+)?\s*[MK]?$", "", t, flags=re.I)
        t = re.sub(r"[\s\-_—]*(?:HD|SD|FHD|UHD|4K|8K)$", "", t, flags=re.I).strip(" \t-_—")
        if t == s:
            break
        s = t
    s = re.sub(r"^(中国教育[0-9一二三四五六]+)套$", r"\1台", s)
    # 部分源的凤凰频道名带「台」后缀（凤凰中文台 vs 凤凰中文）
    s = re.sub(r"^(凤凰[\u4e00-\u9fa5]{2,6})台$", r"\1", s)
    return re.sub(r"[\s\-_—（）()]+", "", s).casefold()


def parse_time(value):
    """把 XMLTV 时间转换为北京时间 datetime。"""
    s = clean(value)
    if not s:
        return None
    for fmt in ("%Y%m%d%H%M%S %z", "%Y%m%d%H%M%S%z", "%Y%m%d%H%M%S",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=CST)
            return dt.astimezone(CST)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CST)
        return dt.astimezone(CST)
    except ValueError:
        return None


def fmt_time(dt):
    return dt.strftime("%Y%m%d%H%M%S %z")


def day_window(now=None, days=None):
    """返回今明两天的窗口：今天 00:00 到后天 00:00（默认 EPG_DAYS=2 天）。"""
    now = now or datetime.now(CST)
    days = EPG_DAYS if days is None else days
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=days)


def fetch_xml(urls, timeout=25, retries=2):
    """读取 XMLTV 源；支持 http(s) 与本地路径，自动处理 gzip。"""
    if isinstance(urls, str):
        urls = [urls]
    last = ""
    for url in urls:
        if not url:
            continue
        for i in range(1, retries + 1):
            try:
                if url.startswith(("http://", "https://")):
                    req = urllib.request.Request(
                        url, headers={"User-Agent": UA, "Accept": "application/xml,text/xml,*/*"}
                    )
                    with urllib.request.urlopen(req, timeout=timeout) as r:
                        data = r.read()
                        if r.headers.get("Content-Encoding") == "gzip":
                            data = gzip.decompress(data)
                else:
                    with open(url, "rb") as f:
                        data = f.read()
                if data[:2] == b"\x1f\x8b":
                    data = gzip.decompress(data)
                return ET.fromstring(data)
            except Exception as exc:
                last = "%s: %s" % (url, exc)
                log.warning("外部 EPG 源读取失败 %d/%d: %s", i, retries, last)
    log.warning("外部 EPG 源全部不可用：%s", last)
    return None


class XMLTVSource:
    """已解析的外部 XMLTV 当天节目。"""

    def __init__(self, root, day_start, day_end, label):
        self.label = label
        self.aliases = {}
        self.programs = {}
        for ch in root.findall("channel"):
            cid = clean(ch.get("id"))
            if not cid:
                continue
            keys = [cid] + [n.text or "" for n in ch.findall("display-name")]
            for key in keys:
                a = alias_key(key)
                if a:
                    self.aliases.setdefault(a, cid)

        for p in root.findall("programme"):
            cid = clean(p.get("channel"))
            start = parse_time(p.get("start"))
            stop = parse_time(p.get("stop"))
            if not (cid and start and stop):
                continue
            start = max(start, day_start)
            stop = min(stop, day_end)
            if start >= stop:
                continue
            title = next((n.text for n in p.findall("title") if clean(n.text)), "")
            if not title:
                continue
            desc = next((n.text for n in p.findall("desc") if clean(n.text)), "")
            icon = next((n.get("src") for n in p.findall("icon") if n.get("src")), "")
            self.programs.setdefault(cid, []).append({
                "s": start, "e": stop, "t": clean(title), "d": clean(desc),
                "img": clean(icon), "source": label,
            })
        for items in self.programs.values():
            items.sort(key=lambda x: x["s"])

    def programs_for(self, rec):
        tried = set()
        for key in (rec.get("tvg_id", ""), rec.get("name", "")):
            a = alias_key(key)
            if not a or a in tried:
                continue
            tried.add(a)
            cid = self.aliases.get(a)
            if cid and self.programs.get(cid):
                return self.programs[cid]
        return []


def merge_day(recs, official, sources, day_start, day_end):
    """按频道、按天逐级择优取节目源。

    对每一天的每一个频道，按 sources 顺序取第一个有该天节目的源：
      1) 112114：有该天节目就用
      2) 电视猫（老张 EPG 51zmt 镜像）：112114 该天没有才用
      3) 移动官方当前节目：以上都没有、且当前时段落在该天时用
      4) 占位：该天全都没有

    之所以按天而不是按频道整取：112114 只提供当天节目，若整频道采用
    会导致第二天全空；按天择优可在保留优先级的同时用电视猫补齐次日。

    official: {tvg_id: {"s":datetime,"e":datetime,"t":...,"d":...,"img":...}}
    sources: XMLTVSource 列表，按优先级排列（112114, 电视猫, ...）
    """
    result = {}
    stats = {"external": 0, "official_only": 0, "empty": 0, "by_source": {}}
    n_days = max(1, int((day_end - day_start).total_seconds() // 86400 + 0.5))
    for rec in recs:
        tid = rec.get("tvg_id", "")
        if not tid or tid in result:
            continue
        off = official.get(tid)
        items = []
        for d in range(n_days):
            ds = day_start + timedelta(days=d)
            de = ds + timedelta(days=1)

            # 该天按源优先级择优：命中第一个有该天节目的源
            day_items = []
            used = ""
            for src in sources:
                found = src.programs_for(rec)
                hit = [dict(p) for p in found if ds <= p["s"] < de and p["e"] > ds]
                if hit:
                    day_items = hit
                    used = src.label
                    break
            if day_items:
                items.extend(day_items)
                stats["external"] += 1
                stats["by_source"][used] = stats["by_source"].get(used, 0) + 1
                continue

            # 该天无外部源：官方当前节目若落在该天则用它
            if off and ds <= off["s"] < de:
                items.append(dict(off))
                stats["official_only"] += 1
                continue

            # 该天全都没有：写一条当天占位
            items.append({
                "s": ds, "e": de, "t": "暂无节目信息",
                "d": "112114、电视猫及移动官方均未提供该频道当天节目",
                "img": "", "source": "placeholder",
            })
            stats["empty"] += 1

        seen = set()
        unique = []
        for p in sorted(items, key=lambda x: x["s"]):
            key = (p["s"], p["e"], p["t"])
            if key in seen:
                continue
            seen.add(key)
            unique.append(p)
        result[tid] = unique
    return result, stats


E112114_URLS = (
    "https://epg.112114.xyz/pp.xml.gz",
    "https://epg.112114.xyz/pp.xml",
    "https://raw.githubusercontent.com/sparkssssssssss/epg/main/pp.xml.gz",
)
# 第二级：电视猫 / 老张 EPG（51zmt），与 liliu.serv00.net/epg 站点同源。
# taksssss/tv 每 2 小时同步一次，gitee 为主、github 为备，均为 gzip XMLTV。
TVMAO_URLS = (
    "https://gitee.com/taksssss/tv/raw/main/epg/51zmte1.xml.gz",
    "https://raw.githubusercontent.com/taksssss/tv/main/epg/51zmte1.xml.gz",
    "https://gitee.com/taksssss/tv/raw/main/epg/51zmt.xml.gz",
)


def load_external_sources(day_start, day_end):
    """按优先级加载外部源：112114 → 电视猫（老张 EPG 51zmt）。任一源失败只记录警告。"""
    sources = []

    root = fetch_xml(E112114_URLS)
    if root is not None:
        src = XMLTVSource(root, day_start, day_end, "112114")
        if src.programs:
            sources.append(src)
            log.info("112114 当天节目已加载：%d 个频道", len(src.programs))
        else:
            log.warning("112114 XMLTV 中没有当天节目")
    else:
        log.warning("112114 不可用，将由电视猫源顶上")

    # 第二级：电视猫（老张 EPG 51zmt 镜像），覆盖央视卫视与凤凰等 112114 缺失频道。
    # 频道 id 为数字，靠 display-name 匹配。
    root = fetch_xml(TVMAO_URLS)
    if root is not None:
        src = XMLTVSource(root, day_start, day_end, "电视猫")
        if src.programs:
            sources.append(src)
            log.info("电视猫（51zmt）当天节目已加载：%d 个频道", len(src.programs))
        else:
            log.warning("电视猫（51zmt）XMLTV 中没有当天节目")

    # 可选第三级：自定义源（如电信镜像），通过 TELECOM_EPG_URL 指定
    extra = tuple(u.strip() for u in os.environ.get("TELECOM_EPG_URL", "").split(",") if u.strip())
    if extra:
        root = fetch_xml(extra)
        if root is not None:
            src = XMLTVSource(root, day_start, day_end, "备用源")
            if src.programs:
                sources.append(src)
                log.info("备用源已加载：%d 个频道", len(src.programs))
    return sources


def build_merged_xml(g, recs, programs, raw, sources):
    """生成合并后的 XMLTV。g 为原 generate 模块，复用其频道匹配逻辑。"""
    by_url, by_name, name_by_uid = {}, {}, {}
    if isinstance(raw, list):
        for ch in raw:
            if isinstance(ch, dict):
                uid = g.clean(ch.get("uuid"))
                name_by_uid[uid] = g.clean(ch.get("channelName"))
                p = programs.get(uid)
                url = g.clean(ch.get("livePlayUrl"))
                if p and url:
                    by_url.setdefault(url, p)
    for uid, p in programs.items():
        for u in [p.get("url", "")] + p.get("res", []):
            if u:
                by_url.setdefault(u, p)
        name = name_by_uid.get(uid, "")
        tid = g.norm_id(name) if name else ""
        if tid:
            by_name.setdefault(tid, p)

    matched, hit = {}, 0
    for r in recs:
        p = by_url.get(r["url"]) or by_name.get(r["tvg_id"])
        if p:
            hit += 1
            matched.setdefault(r["tvg_id"], p)

    day_start, day_end = day_window()
    official = {}
    for tid, p in matched.items():
        s, e = parse_time(p["xs"]), parse_time(p["xe"])
        if s and e:
            official[tid] = {"s": s, "e": e, "t": p["t"], "d": p.get("d", ""),
                             "img": p.get("img", ""), "source": "广西移动官方"}
    merged, stats = merge_day(recs, official, tuple(sources), day_start, day_end)

    tv = ET.Element("tv", {
        "generator": "gx-iptv-github",
        "source": "今明两天 | 112114（优先） > 电视猫/老张EPG（兜底） > 广西移动官方（当前节目）",
    })
    seen = set()
    for r in recs:
        tid = r["tvg_id"]
        if not tid or tid in seen:
            continue
        seen.add(tid)
        node = ET.SubElement(tv, "channel", {"id": tid})
        d = ET.SubElement(node, "display-name", {"lang": "zh"})
        d.text = r["name"]
        if r.get("logo"):
            ET.SubElement(node, "icon", {"src": r["logo"]})

    for tid, items in merged.items():
        for p in items:
            node = ET.SubElement(tv, "programme", {
                "channel": tid, "start": fmt_time(p["s"]), "stop": fmt_time(p["e"]),
            })
            t = ET.SubElement(node, "title", {"lang": "zh"})
            t.text = p["t"]
            if p.get("d"):
                d = ET.SubElement(node, "desc", {"lang": "zh"})
                d.text = p["d"]
            if p.get("img"):
                ET.SubElement(node, "icon", {"src": p["img"]})

    if hasattr(ET, "indent"):
        ET.indent(tv, space="  ")
    log.info("EPG 合并：外部源 %d 频道（%s），仅官方 %d 频道，无节目 %d 频道",
             stats["external"], stats["by_source"], stats["official_only"], stats["empty"])
    return ET.tostring(tv, encoding="UTF-8", xml_declaration=True).decode("utf-8"), hit, len(merged)
