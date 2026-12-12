#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""刷新 epg.xml：当天节目（112114 > 电视猫 > 移动官方）+ 历史回看节目。

流程：
  1) epg_merge 按原有规则生成「今天」的节目单；
  2) 若仓库里有 epg-past.xml（build_past.py 每天生成），把其中的历史节目合并进来；
  3) 写出 epg.xml，播放器即可在节目单里点已播完的节目回看。

频道表沿用 generate.py 的抓取/归一化逻辑，本脚本不写 channels.m3u。
"""
import logging
import os
import sys
import xml.etree.ElementTree as ET

import generate as g
import epg_merge as em

log = logging.getLogger("epg")

PAST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "epg-past.xml")


def inject_past(xml_text):
    """把 epg-past.xml 的 programme 合并进当天节目单。"""
    if not os.path.isfile(PAST_FILE):
        log.warning("没有 epg-past.xml，本次只写当天节目")
        return xml_text
    try:
        past = ET.parse(PAST_FILE).getroot()
    except Exception as exc:  # noqa: BLE001
        log.warning("epg-past.xml 解析失败：%s", exc)
        return xml_text

    tv = ET.fromstring(xml_text)
    ids = {c.get("id") for c in tv.findall("channel")}
    added = 0
    for ch in past.findall("channel"):
        cid = ch.get("id")
        if cid and cid not in ids:
            tv.append(ch)
            ids.add(cid)
    for p in past.findall("programme"):
        if p.get("channel") in ids:
            tv.append(p)
            added += 1
    if not added:
        log.warning("epg-past.xml 里没有可合并的节目")
        return xml_text

    progs = list(tv.findall("programme"))
    progs.sort(key=lambda p: (p.get("channel") or "", p.get("start") or ""))
    for p in progs:
        tv.remove(p)
    for p in progs:
        tv.append(p)

    tv.set("source", (tv.get("source") or "") + " + 历史回看")
    if hasattr(ET, "indent"):
        ET.indent(tv, space="  ")
    log.info("已合并历史节目 %d 条", added)
    return ET.tostring(tv, encoding="UTF-8", xml_declaration=True).decode("utf-8")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        raw = g.fetch(g.CHANNELS_URL)
        recs, st = g.build_records(g.channel_list(raw))
        if st["valid"] < 20:
            log.error("有效频道仅 %d，低于阈值，跳过 EPG 刷新", st["valid"])
            return 2
        progs = g.parse_programs(g.fetch(g.PROGRAMS_URL))
        day_start, day_end = em.day_window()
        sources = em.load_external_sources(day_start, day_end)
        xml, hit, uniq = em.build_merged_xml(g, recs, progs, raw, sources)
        xml = inject_past(xml)
        g.write("epg.xml", xml)
        log.info("已刷新 epg.xml：官方当前节目 %d 条，命中 %d/%d 频道，合并频道 %d 个",
                 len(progs), hit, len(recs), uniq)
    except Exception as exc:  # noqa: BLE001
        log.warning("EPG 刷新失败（保留旧 epg.xml）: %s", exc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
