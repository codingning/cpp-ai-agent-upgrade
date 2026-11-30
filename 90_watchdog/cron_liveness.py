#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cron 存活看门狗 —— 教练欠账第 24 次挂账后于 2026-11-30 落实。

背景：2026-11-21 ~ 11-29，三条 cron（09:30 推送 / 21:30 督促 / 23:00 结账）
连续 9 天共 27 次应执行 0 次执行，无任何告警，直到 11-30 才被发现。
根因：jobs.json 三条均 enabled、cron 表达式正常 → 不是配置问题，
是 Hermes 进程 / 主机在该区间没运行。

本脚本的唯一职责：每次任一 cron job 跑起来时调用，
① 读上次存活时间戳 ② 若与现在的间隔 > 阈值，返回缺口天数清单 ③ 写入本次时间戳。
任何 job 发现缺口 > 0，必须在当次推送里显式报出来，不许静默跳过。

用法（在 cron job 的 shell 步骤里）：
    python3 -X utf8 90_watchdog/cron_liveness.py
退出码 0 = 无缺口；退出码 3 = 检测到缺口（stdout 为缺口报告）。
"""
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STAMP = os.path.join(HERE, "cron-liveness.json")
# 三条 job 每天都应执行，所以正常间隔不会超过 ~14h（23:00 → 次日 09:30）
GAP_HOURS = 20.0


def load():
    if not os.path.exists(STAMP):
        return {}
    try:
        with open(STAMP, "r", encoding="utf-8") as f:
            return json.load(f)
    except (ValueError, OSError):
        return {}


def save(data):
    with open(STAMP, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    now = datetime.datetime.now()
    data = load()
    prev_iso = data.get("last_seen")
    report = []
    gap_days = []

    if prev_iso:
        prev = datetime.datetime.fromisoformat(prev_iso)
        delta_h = (now - prev).total_seconds() / 3600.0
        if delta_h > GAP_HOURS:
            d = prev.date() + datetime.timedelta(days=1)
            while d < now.date():
                gap_days.append(d.isoformat())
                d += datetime.timedelta(days=1)
            report.append(
                "🔴 cron 存活缺口：上次执行 %s，本次 %s，间隔 %.1f 小时。"
                % (prev.strftime("%Y-%m-%d %H:%M"), now.strftime("%Y-%m-%d %H:%M"), delta_h)
            )
            if gap_days:
                report.append(
                    "完全没有任何 job 执行的日期（%d 天）：%s"
                    % (len(gap_days), ", ".join(gap_days))
                )
            report.append(
                "→ 这些天他没收到过题面，不许计入连零序列，必须按『教练侧停机』单列补盘。"
            )

    data["last_seen"] = now.isoformat(timespec="seconds")
    history = data.setdefault("gaps", [])
    if gap_days:
        history.append({"detected_at": data["last_seen"], "missing_days": gap_days})
    save(data)

    if report:
        print("\n".join(report))
        return 3
    print("cron 存活正常，无缺口。last_seen 已更新为 %s" % data["last_seen"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
