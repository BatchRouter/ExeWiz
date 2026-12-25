from pathlib import Path


def next_count(count, action):
    limit = int(Path("assets/counter/limit.txt").read_text(encoding="ascii"))
    return {"add": min(count + 1, limit), "undo": max(count - 1, 0), "reset": 0}[action]
