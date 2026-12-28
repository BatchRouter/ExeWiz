"""Frame-independent motion and tally settings."""

from math import cos, tau
from pathlib import Path
import re
from statistics import median

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def load_limit(path=ASSETS / "limit.txt"):
    data = path.read_bytes()
    if not re.fullmatch(rb"[0-9]{1,3}(?:\r?\n)?", data) or int(data) < 1:
        raise ValueError("Expected a limit between 1 and 999")
    return int(data)


def update(count, action, limit):
    if action == "add":
        return min(limit, count + 1)
    if action == "undo":
        return max(0, count - 1)
    if action == "reset":
        return 0
    raise ValueError(action)


def motion(seconds):
    angle = seconds % 6 * tau / 6
    morph = (1 - cos(angle)) / 2
    x = 1 - abs(seconds % 4 / 2 - 1)
    y = 1 - abs(seconds % 3 / 1.5 - 1)
    return angle, morph, x, y


def timing(samples):
    if not samples:
        return 0, 0, 0
    ordered = sorted(samples)
    return 1000 * len(samples) / sum(samples), median(ordered), ordered[(95 * len(samples) - 1) // 100]
