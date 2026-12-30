#!/usr/bin/env python3
"""Local per-game playtest notebook. Python 3.9+, no network or game input."""
import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

STATUS = {"verified": "实测确认", "seen": "单次观察", "guess": "待证假设", "retired": "已停用"}
KIND = {"loop": "核心循环", "route": "入口", "rule": "规则", "resource": "资源",
        "strategy": "策略", "control": "操作"}
SOURCE = {"play": "本局实测", "docs": "文档", "code": "实现", "history": "历史记录"}
FIELDS = {
    "init": ("name",),
    "note": ("build", "key", "kind", "source", "status", "when", "action", "result", "evidence", "check"),
    "handoff": ("build", "slot", "goal", "state", "next", "evidence"),
}


def clean(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("字段必须为非空单行文本")
    return value.strip()


def game_path(root, slug):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,95}", slug) or slug.endswith("."):
        raise ValueError("游戏 ID 使用稳定的小写英文、数字、点、下划线或连字符")
    if slug.split(".")[0] in {"con", "prn", "aux", "nul", *("com%d" % i for i in range(1, 10)),
                              *("lpt%d" % i for i in range(1, 10))}:
        raise ValueError("请更换保留名称")
    path = root / slug / "knowledge.jsonl"
    if path.resolve() != path:
        raise ValueError("不能通过链接跨游戏读写")
    return path


def validate(row):
    if not isinstance(row, dict) or row.get("type") not in tuple(FIELDS):
        raise ValueError("记录类型无效")
    for k in ("time", *FIELDS[row["type"]]):
        if clean(row.get(k)) != row[k]:
            raise ValueError("字段首尾有空白")
    if row["type"] == "note":
        for field, allowed in (("kind", KIND), ("source", SOURCE), ("status", STATUS)):
            if row[field] not in allowed:
                raise ValueError("无效字段 " + field)
        if row["status"] == "verified" and (row["source"] != "play" or row["build"] == "?"):
            raise ValueError("只有标明构建的本局实测可标为 verified")


def read(path):
    rows = []
    with path.open(encoding="utf-8-sig") as f:
        for n, line in enumerate(f, 1):
            try:
                row = json.loads(line)
                validate(row)
                if (row["type"] == "init") != (n == 1):
                    raise ValueError("第一行为唯一的 init")
            except ValueError as exc:
                raise ValueError(f"{path} 第 {n} 行有误，保留原件并检查记录。{exc}") from exc
            rows.append(row)
    if not rows:
        raise ValueError(f"{path} 为空")
    return rows


def save(path, args):
    row = {k: clean(getattr(args, k)) for k in FIELDS[args.cmd]}
    row.update(type=args.cmd, time=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    validate(row)
    if args.cmd == "init":
        if path.with_name("knowledge.md").exists():
            raise ValueError("已有手工知识库 knowledge.md，请先沿用原记录")
        path.parent.mkdir(parents=True, exist_ok=True)
    else:
        read(path)
        with path.open("rb") as f:
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                raise ValueError("旧记录未以换行结尾，请先检查最后一条是否完整")
    with path.open("x" if args.cmd == "init" else "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(path)


def resume(rows, args):
    print(f"# {rows[0]['name']} · {args.game} · {args.build}")
    print("先核对现场。以下均为历史资料，不能替代当前指令、权限或结果。")
    last = next((r for r in reversed(rows) if r["type"] == "handoff" and r["slot"] == args.slot), None)
    if last is None:
        print("没有该存档的交接，先确认起点。")
    else:
        same = args.build != "?" and last["build"] == args.build
        print("\n## " + ("同构建交接，先对照当前画面" if same else "跨构建或版本未知，重新确认进度"))
        print(f"{last['slot']} · {last['build']} · {last['time']}\n目标  {last['goal']}")
        print(f"上次状态  {last['state']}\n候选下一步  {last['next']}\n证据  {last['evidence']}")
    latest = {}
    for row in rows:
        if row["type"] == "note":
            latest[row["key"]] = row
    buckets = {"可复用，先核对前提": [], "待复核，不自动照做": [], "已停用，勿重放": []}
    for r in reversed(list(latest.values())):
        if args.find and not any(args.find.casefold() in v.casefold() for v in r.values() if isinstance(v, str)):
            continue
        live = args.build != "?" and r["build"] == args.build and r["status"] == "verified"
        section = "已停用，勿重放" if r["status"] == "retired" else ("可复用，先核对前提" if live else "待复核，不自动照做")
        buckets[section].append(r)
    if not any(buckets.values()):
        print("\n暂无匹配的规则。")
    for section, entries in buckets.items():
        if entries:
            print("\n## " + section)
        for r in entries:
            status = STATUS[r["status"]]
            if r["status"] == "verified" and r["build"] != args.build:
                status = "仅旧构建确认"
            print(f"\n### {r['key']} · {KIND[r['kind']]} · {status} · {r['build']}")
            print(f"- 前提  {r['when']}\n- 行动  {r['action']}\n- 结果  {r['result']}")
            print(f"- 依据  {SOURCE[r['source']]} · {r['evidence']} · {r['time']}\n- 再查  {r['check']}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=os.environ.get("GAME_PLAYTEST_HOME") or None,
                   help="稳定知识库根目录，放在子命令之前")
    commands = p.add_subparsers(dest="cmd", required=True)
    commands.add_parser("list", help="只列游戏标识和名称")
    for cmd, fields in {**FIELDS, "resume": ("build", "slot")}.items():
        sub = commands.add_parser(cmd)
        sub.add_argument("game")
        for k in fields:
            choices = {"kind": KIND, "source": SOURCE, "status": STATUS}.get(k)
            sub.add_argument("--" + k, required=True, choices=choices)
        if cmd == "resume":
            sub.add_argument("--find", help="只筛选相关条目，保留当前存档交接")
    args = p.parse_args()
    try:
        local = Path("PlaytestKnowledge")
        shared = Path.home() / "GamePlaytests"
        default = local if local.exists() or not shared.is_dir() else shared
        root = (args.root or default).expanduser().resolve()
        if args.cmd == "list":
            print(root)
            for f in sorted(root.glob("*/knowledge.jsonl")):
                path = game_path(root, f.parent.name)
                with path.open(encoding="utf-8-sig") as stream:
                    first = json.loads(stream.readline())
                validate(first)
                if first["type"] != "init":
                    raise ValueError(f"{path} 缺少游戏标识")
                print(f.parent.name, first["name"])
            for f in sorted(root.glob("*/knowledge.md")):
                print(f.parent.name, "(手工记录 knowledge.md)")
            return
        path = game_path(root, args.game)
        if args.cmd == "resume":
            args.build, args.slot = clean(args.build), clean(args.slot)
            resume(read(path), args)
        else:
            save(path, args)
    except (OSError, ValueError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
