"""本地分析 GuideAudit 日志、任务到达表和单资源流水。只读取输入文件。"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path


def read(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src, strict=True)
        header = reader.fieldnames or []
        missing = set(fields.split()) - set(header)
        if missing or not header or len(header) != len(set(header)):
            raise ValueError(f"{path.name} 缺列或表头重复 {sorted(missing)}")
        rows = []
        for row in reader:
            if None in row or any(x is None for x in row.values()):
                raise ValueError(f"{path.name} 第 {reader.line_num} 行列数异常")
            rows.append({key: val.strip() for key, val in row.items()})
        if not rows:
            raise ValueError(f"{path.name} 没有记录")
        return rows


def table(columns, records):
    def escape(value):
        return " ".join(str(value).split()).replace("|", "、").replace("<", "＜").replace(">", "＞").replace("[", "［").replace("]", "］")
    def line(row):
        return "| " + " | ".join(map(escape, row)) + " |"
    return [line(columns), line(["---"] * len(columns))] + [line(row) for row in records]


def group(result):
    return {
        "PASS": "达标", "RULE": "规则告警", "PROGRESS_MISMATCH": "进度异常",
        "TARGET_UNAVAILABLE": "目标不可用", "NO_HINT": "提示缺失",
        "HARNESS": "测试失效", "INPUT_UNCONFIRMED": "输入待核", "ABORTED": "中止",
        "LOAD_TIMEOUT": "加载超时", "ACTION_LIMIT": "动作超限",
        "TASK_TIMEOUT": "任务超时", "RUN_LIMIT": "整局超时"
    }.get(result, "未知结果")


def inspect(row, folder, goal, threshold):
    name = row["trace"]
    path = (folder / name).resolve()
    if not name or path.parent != folder.resolve() or path.suffix.lower() != ".csv" or path.name != name:
        raise ValueError("轨迹必须为汇总同目录内的 CSV 文件名")
    data = read(path, "step bot seed confirmed nextId page hint label clickable action event")
    taps, warned, steps = defaultdict(list), set(), []
    previous, previous_count = 0, 0
    for event in data:
        step, count = int(event["step"]), int(event["confirmed"])
        if (row["bot"], row["seed"]) != (event["bot"], event["seed"]):
            raise ValueError("策略或种子不一致")
        if step < 1 or step < previous or step > previous+1 or count < previous_count or count > goal:
            raise ValueError("步骤缺失、乱序或进度越界")
        if count != previous_count and event["event"] != "CONFIRMED":
            raise ValueError("进度变化缺少确认事件")
        previous, previous_count = step, count
        task = event["nextId"]
        if event["event"] == "TAP":
            taps[task, event["action"]].append(step)
            steps.append((task, event["action"], step))
        if event["event"].startswith("RISK "):
            warned.add(task)
    last = data[-1]
    result, done = row["result"], int(row["confirmed"])
    if (last["event"].split(" ", 1)[0] != result or previous_count != done
            or len(steps) != int(row["clicks"]) or goal <= 0
            or last["nextId"].removeprefix("'") != row["nextId"].removeprefix("'")
            or (result == "PASS" and done != goal)):
        raise ValueError("汇总与轨迹终点、目标、点击数或结果矛盾")
    flags = [f"{t} 原始预警" for t in sorted(warned)]
    for (task, key), events in taps.items():
        if len(events) >= threshold:
            flags.append(f"{task} {key}×{len(events)}（步 {events[0]}–{events[-1]}）")
    # 终点可能在帮助弹窗，回看同一任务最近一次有指引却找不到目标的采样。
    missing = next((e for e in reversed(data) if e["nextId"] == last["nextId"] and
                    e["hint"] and e["hint"] not in e["clickable"].split("|") and
                    e["event"] in {"TAP", "NO_ACTION"}), None)
    proof = []
    if result != "PASS":
        proof.append(f"步 {previous} {last['event']}")
        e = missing or last
        if e["hint"] or e["label"]:
            proof.append(f"步 {e['step']} {e['page']}，提示 {e['hint'] or '无'}，可点 {e['clickable'] or '无'}，{e['label']}")
        if steps:
            proof.append("末三次尝试 " + " → ".join(f"{t}/{k}" for t,k,_ in steps[-3:]))
    return flags, proof


def audit(args):
    source = args.file
    if source.is_dir():
        files = [p for p in (source/"汇总.csv", source/"summary.csv") if p.is_file()]
        if len(files) != 1:
            raise ValueError("请指定唯一的汇总 CSV")
        source = files[0]
    rows = read(source, "bot seed confirmed nextId result clicks trace")
    demo = "scenario" in rows[0]
    if not demo and not {"version", "mode", "goal"}.issubset(rows[0]):
        raise ValueError("请使用 GuideAudit 汇总或先映射为 funnel 格式")
    seen = Counter(r["trace"].casefold() for r in rows)
    counts, details, failures = Counter(), [], 0
    for row in rows:
        mode = row.get("scenario") if demo else row["mode"]
        version = "教学" if demo else row["version"]
        bot = row["bot"]
        status = group(row["result"])
        try:
            if seen[row["trace"].casefold()] > 1:
                raise ValueError("同一轨迹重复引用，需去重")
            goal = 200 if demo else int(row["goal"])
            if not mode or not bot or not row["seed"] or status == "未知结果":
                raise ValueError("缺少身份字段或结果码未知")
            flags, proof = inspect(row, source.parent, goal, args.repeat)
            position = f"{row['confirmed']}/{goal}"
            if row["result"] != "PASS":
                position += " → " + row["nextId"]
        except (ValueError, OSError, csv.Error) as exc:
            failures += 1
            proof, flags, position, status = [str(exc)], [], "未核验", "证据异常"
        counts[status] += 1
        details.append([f"{version} / {mode}", f"{bot} / {row['seed']}", position, status,
                        "。".join(proof + flags) or "未触发检查项", row["trace"]])
    lines = ["# 自动试玩记录复核", "", f"输入为 {source.name}，共 {len(rows)} 条汇总记录。"
             + "，".join(f"{k} {v}" for k,v in counts.items()) + "。"]
    if demo or any(r.get("mode") != "adapter" for r in rows):
        lines += ["", "含教学场景或非 adapter 模式。各场景与策略分开看，不能把合计当作产品通过率。"]
    lines += ["", f"同一任务同一动作累计 {args.repeat} 次即列线索，允许中间绕路。TAP 只代表尝试。"
              "进度箭头表示待确认项，超时、提示缺失、截图或输入失败仍需排查。", ""]
    lines += table(["版本与场景", "策略与种子", "确认进度", "终态", "证据或复核线索", "轨迹文件"], details)
    return lines, bool(failures)


def funnel(args):
    rows = read(args.file, "cohort bot run_id task_id status")
    seen, by_group = {}, defaultdict(Counter)
    roster = {}
    allowed = {"pass", "block", "pending", "invalid", "not_reached"}
    for r in rows:
        if not all(r[k] for k in ("cohort","bot","run_id","task_id")) or r["status"] not in allowed:
            raise ValueError("分组、策略、局号、任务不能为空，状态须符合数据约定")
        run = r["cohort"], r["run_id"]
        if roster.setdefault(run, r["bot"]) != r["bot"]:
            raise ValueError(f"同一局策略冲突 {run}")
        key = *run, r["task_id"]
        if key in seen:
            if seen[key] != (r["bot"], r["status"]):
                raise ValueError(f"同一局同一任务结果冲突 {key}，请先核实")
            continue
        seen[key] = r["bot"], r["status"]
        by_group[r["cohort"], r["bot"], r["task_id"]][r["status"]] += 1
    def pct(a, b):
        return f"{a/b:.2%}" if b else "未覆盖"
    sizes = Counter((cohort, bot) for (cohort, _), bot in roster.items())
    result = []
    for key, c in sorted(by_group.items()):
        total = sum(c.values())
        if total != sizes[key[:2]]:
            raise ValueError(f"{key} 的已知局号不全，核对运行清单，不能用缺行代表未到达")
        reached = total-c["not_reached"]
        valid = reached-c["invalid"]
        result.append([*key, total, reached, c["invalid"], valid, c["pending"], c["block"], c["pass"],
                       pct(reached,total), pct(c["block"],valid), pct(c["pass"],valid)])
    return ["# 任务覆盖与停滞", "", "按同组同局同任务去重。发起局按输入名单统计，须与独立运行清单核对。每个检查点需包含未到达记录。"
            "无效指已到达但证据不可用。待判计入有效到达，单独列示。阻断率和通过率均以有效到达为分母。", ""] + table(
            ["批次","策略","任务","发起","到达","无效","有效到达","待判","阻断","通过","到达率","阻断率","通过率"], result), False

def number(s):
    x = Decimal(s)
    if not x.is_finite():
        raise ValueError("数值必须有限")
    return x


def ledger(args):
    fields = "run_id step task_id action_id resource before delta after reason optional"
    records = read(args.file, fields)
    required = number(args.need)
    if required < 0:
        raise ValueError("需求量应为非负数")
    def read_run(run):
        events = [e for e in records if e["run_id"]==run and e["resource"]==args.resource]
        events.sort(key=lambda x:int(x["step"]))
        if not events:
            raise ValueError(f"{run} 缺少指定资源记录")
        segment = []
        prev = None
        for i, e in enumerate(events):
            if not all(e[k] for k in fields.split()) or e["optional"] not in ("0","1","?"):
                raise ValueError(f"{run} 流水字段缺失或可选标记无效")
            before, delta, after = (number(e[k]) for k in ("before","delta","after"))
            step = int(e["step"])
            if prev is not None and (step<=prev or segment[-1][2]!=before):
                raise ValueError(f"{run} 步 {step} 顺序重复或前后余额断链，不能可靠回溯")
            if before+delta!=after:
                raise ValueError(f"{run} 步 {step} 余额不平")
            segment.append((e,delta,after))
            prev=step
            if step==args.at:
                if i+1<len(events) and int(events[i+1]["step"])==step:
                    raise ValueError("检查点序号重复")
                return segment
        raise ValueError(f"{run} 缺少截至步 {args.at} 的检查点")
    seg = read_run(args.run)
    end, _, stock = seg[-1]
    gap = max(Decimal(0),required-stock)
    lines = ["# 资源回溯", "", f"局 {args.run}，截至任务 {end['task_id']} 的步 {args.at}。"
             f"{args.resource} 需要 {required}，持有 {stock}，缺口 {gap}。", ""]
    candidates, eligible = [], []
    grouped = defaultdict(list)
    for e,delta,_ in seg:
        grouped[e["action_id"]].append((e,delta))
    for action,entries in grouped.items():
        cost = -sum(amount for _,amount in entries)
        kinds = {entry["optional"] for entry,_ in entries}
        if not gap or cost<=0 or kinds=={"0"}:
            continue
        e = entries[0][0]
        candidates.append([e["step"],e["task_id"],action,e["reason"],
                           "可选" if kinds=={"1"} else "待核",cost,
                           stock+cost,max(Decimal(0),gap-cost)])
        if kinds=={"1"}:
            eligible.append((cost, action))
    if candidates:
        lines+=table(["首步","任务","操作","原因","性质","净支出","去掉该操作后的理论余额","仍缺"],candidates)
        if eligible and max(eligible)[0]<gap:
            # All costs are positive. Largest k savings bound any k-action choice.
            saved, combo = Decimal(0), []
            for cost, action in sorted(eligible, key=lambda v:-v[0]):
                saved += cost
                combo.append(action)
                if saved >= gap:
                    break
            if saved >= gap:
                lines += ["", f"假设各项独立、其余收支不变，一组操作数最少的候选为 {'、'.join(combo)}。"
                          f"共 {len(combo)} 项，合计可省 {saved}，理论余额 {stock+saved}。"
                          "逐项单独复跑，再验证组合。不能据此判定主线必然可达。"]
            else:
                lines += ["", f"已知可选操作全部省下仍缺 {gap-saved}。继续查初值、漏发、必需成本及补给。"]
    elif gap:
        lines+=["未发现可单独列出的可选支出。请核对必需成本、漏发奖励、初始余额和可用补给。"]
    else:
        lines+=["该检查点余额足够。继续查其他前置条件或显示错误。"]
    lines+=["","以下为按顺序核验过的该资源流水。",""]
    lines+=table(["步","任务","操作","变动前","变化","余额","原因"],
                 [[e["step"],e["task_id"],e["action_id"],e["before"],d,a,e["reason"]] for e,d,a in seg])
    lines+=["","这里只做余额推算，操作前的检查记录不能充当失败回执。若消费影响后续解锁、收益或冷却，推算可能不成立。"
            "应从可疑操作前的同一快照配对复跑，检查领取、等待、补给和实际操作结果。该表不能证明因果。"]
    return lines, False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="command", required=True)
    for fn in (audit,funnel,ledger):
        sub=subs.add_parser(fn.__name__)
        sub.set_defaults(handler=fn)
        sub.add_argument("file",type=Path)
        sub.add_argument("--out",type=Path, help="新建 Markdown，默认打印到终端")
        if fn==audit:
            sub.add_argument("--repeat",type=int,default=4)
        elif fn==ledger:
            for opt in ("run","resource","need"):
                sub.add_argument("--"+opt,required=True)
            sub.add_argument("--at",type=int,required=True,help="包含此步，必须有对应流水或零增量检查行")
    args=p.parse_args()
    if getattr(args,"repeat",4)<2:
        p.error("累计阈值至少为 2")
    try:
        lines, invalid = args.handler(args)
        output = "\n".join(lines)+"\n"
        if args.out:
            with args.out.open("x",encoding="utf-8") as dest:
                dest.write(output)
            print(args.out)
        else:
            print(output,end="")
        return 1 if invalid else 0
    except (OSError, ValueError, csv.Error, InvalidOperation) as exc:
        p.error(str(exc))


if __name__=="__main__":
    sys.exit(main())
