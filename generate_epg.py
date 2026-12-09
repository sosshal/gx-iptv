#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只刷新 epg.xml：生成今明两天节目，按频道择优 112114 > 电视猫(老张EPG) > 移动官方当前节目。

频道表沿用 generate.py 里的抓取/归一化逻辑，但本脚本不写 channels.m3u，
避免频道没变化时产生无意义提交。依赖同目录的 generate.py 和 epg_merge.py。
"""
import logging
import sys

import generate as g
import epg_merge as em

log = logging.getLogger("epg")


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
        g.write("epg.xml", xml)
        log.info("已刷新 epg.xml：官方当前节目 %d 条，命中 %d/%d 频道，合并频道 %d 个",
                 len(progs), hit, len(recs), uniq)
    except Exception as exc:
        log.warning("EPG 刷新失败（保留旧 epg.xml）: %s", exc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
