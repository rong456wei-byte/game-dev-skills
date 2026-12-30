"""Small deterministic resource models. Only complete searches certify failure."""

import argparse
from collections import deque
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(n):
    return type(n) is int and n >= 0


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"duplicate key: {key}")
        obj[key] = value
    return obj


def solve(model, first=None, max_states=20000):
    require(number(max_states) and max_states > 0, "max_states must be positive")
    require(isinstance(model, dict) and set(model) == {"initial", "goal", "actions"},
            "expected initial, goal and actions")
    initial, goal = model["initial"], model["goal"]
    require(isinstance(initial, dict) and initial and all(k.strip() for k in initial),
            "declare all resource names in initial")
    names = tuple(initial)

    def vector(data):
        require(isinstance(data, dict) and data.keys() <= initial.keys()
                and all(number(v) for v in data.values()),
                "resources must be declared and amounts nonnegative integers")
        return tuple(data.get(k, 0) for k in names)

    start = vector(initial)
    require(isinstance(goal, dict) and len(goal) == 1, "declare a single goal")
    vector(goal)
    target, threshold = next(iter(goal.items()))
    pos = names.index(target)
    actions = []
    ids = []
    limits = []
    require(isinstance(model["actions"], list), "actions must be a list")
    for row in model["actions"]:
        require(isinstance(row, dict) and set(row) == {"id", "cost", "gain", "limit"},
                "each action needs id, cost, gain and limit")
        name, limit = row["id"], row["limit"]
        require(isinstance(name, str) and name.strip() and name not in ids,
                "action id must be unique and nonempty")
        require(limit is None or number(limit), "invalid limit")
        ids.append(name)
        actions.append((vector(row["cost"]), vector(row["gain"])))
        limits.append(limit)

    def take(state, index):
        stock, left = state
        cost, gain = actions[index]
        if left[index] == 0 or any(s < c for s, c in zip(stock, cost)):
            return None
        after = tuple(s - c + g for s, c, g in zip(stock, cost, gain))
        if left[index] is not None:
            left = left[:index] + (left[index] - 1,) + left[index + 1:]
        return after, left

    root = (start, tuple(limits))
    if first is not None:
        require(start[pos] < threshold, "goal already met before first action")
        require(first in ids, "unknown first action")
        root = take(root, ids.index(first))
        require(root is not None, "first action is not legal")

    queue = deque([root])
    parent = {root: None}
    best = root
    status = "unreachable"
    while queue:
        current = queue.popleft()
        if current[0][pos] > best[0][pos]:
            best = current
        if current[0][pos] >= threshold:
            status = "reachable"
            best = current
            break
        for idx, name in enumerate(ids):
            nxt = take(current, idx)
            if nxt is None or nxt in parent:
                continue
            if len(parent) >= max_states:
                status = "unknown"
                continue
            parent[nxt] = (current, name)
            queue.append(nxt)

    path = []
    end = best
    while parent[end] is not None:
        end, name = parent[end]
        path.append(name)
    if first is not None:
        path.append(first)
    result = {"status": status, "path": path[::-1], "stock": dict(zip(names, best[0])),
              "states_seen": len(parent)}
    if status != "reachable":
        result["legal_next"] = [name for i, name in enumerate(ids) if take(best, i) is not None]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--first")
    parser.add_argument("--max-states", type=int, default=20000)
    args = parser.parse_args()
    try:
        data = json.loads(args.model.read_text(encoding="utf-8-sig"),
                          object_pairs_hook=unique_object)
        print(json.dumps(solve(data, args.first, args.max_states), ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
