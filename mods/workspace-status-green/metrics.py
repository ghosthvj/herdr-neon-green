#!/usr/bin/env python3
"""One line of host load for the Herdr status bar: CPU, memory and disk as percentages.

The `workspace-status-green` mod runs this through `herdr`'s `exec`: a mod has no
filesystem of its own, and the core has no stats command, so the figures have to
come from a process. Anything this machine cannot measure is reported as null and
the bar leaves that figure out instead of showing a number it does not have.

    metrics.py [folder]     # {"cpu": 12.3, "mem": 41.8, "disk": 63.0}

Linux reads /proc; every other platform asks `psutil` when it is installed.
Disk is `shutil`'s, so it works wherever Python does.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time

# Seconds between the two /proc/stat samples: long enough to see work, short
# enough that the mod's timer does not overlap the next run.
WINDOW = 0.15


def percent(part: float, whole: float) -> float | None:
    if not whole:
        return None
    return round(max(0.0, min(100.0, 100.0 * part / whole)), 1)


def cpu_linux() -> float | None:
    def sample() -> tuple[int, int]:
        with open("/proc/stat", encoding="utf-8") as stat:
            fields = [int(value) for value in stat.readline().split()[1:]]
        idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
        return sum(fields), idle

    total_a, idle_a = sample()
    time.sleep(WINDOW)
    total_b, idle_b = sample()
    if total_b <= total_a:
        return None
    return percent((total_b - total_a) - (idle_b - idle_a), total_b - total_a)


def mem_linux() -> float | None:
    facts: dict[str, int] = {}
    with open("/proc/meminfo", encoding="utf-8") as info:
        for line in info:
            name, _, rest = line.partition(":")
            fields = rest.split()
            if fields:
                facts[name] = int(fields[0])
    total = facts.get("MemTotal", 0)
    available = facts.get("MemAvailable")
    if available is None:
        available = facts.get("MemFree", 0) + facts.get("Buffers", 0) + facts.get("Cached", 0)
    used = total - available
    return percent(used, total)


def psutil_figures() -> tuple[float | None, float | None]:
    try:
        import psutil  # noqa: PLC0415 - optional, and only on the other platforms
    except ImportError:
        return None, None
    return round(psutil.cpu_percent(interval=WINDOW), 1), round(psutil.virtual_memory().percent, 1)


def main() -> int:
    folder = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else ""
    # The mod hands over the space's folder as it is written, which is `~/…` under home.
    folder = os.path.expanduser(folder) if folder else os.path.expanduser("~")
    cpu = mem = None
    try:
        if sys.platform.startswith("linux"):
            cpu, mem = cpu_linux(), mem_linux()
        else:
            cpu, mem = psutil_figures()
    except Exception:  # noqa: BLE001 - a figure is never worth failing the bar over
        pass
    try:
        usage = shutil.disk_usage(folder)
        disk = percent(usage.used, usage.total)
    except OSError:
        disk = None
    print(json.dumps({"cpu": cpu, "mem": mem, "disk": disk}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
