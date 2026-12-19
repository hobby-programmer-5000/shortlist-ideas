"""두 실행의 최종 목록을 출처를 가린 채 비교한다.

같은 과제를 작은 규모와 큰 규모로 돌린 두 실행에서 최종 표의 글만 꺼내, 원장 ID·순위·점수를 지우고 섞어서
(1) 후보 하나하나를 독립 심사자 여러 명에게 채점시키고 (2) 상위 k개 목록끼리 어느 쪽이 나은지 두 번(순서 반대) 묻는다.
심사 기준은 두 실행이 각자 만든 기준이 아니라 과제 문장과 기본 배점이다.

    python tests/full_scale/compare_runs.py --small fable-reduced --large fable-full --run-id fable-compare \\
        --model claude-fable-5-2 --max-usd 4 --no-fallback
"""
import argparse
import re
import statistics
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

import run_full as rf
from common import DEFAULT_WEIGHTS, ITEMS, load_json, save_json, total

FIELDS = [("idea_and_scene", "아이디어와 사용 장면"), ("difference", "기존 방식과 달라지는 점"),
          ("strongest_objection", "가장 강한 반론"), ("first_trial_and_criteria", "첫 시도와 계속·중단 기준")]
LEAK = re.compile(r"I\d{4}|D\d{2}-\d{2}")


class ListPick(BaseModel):
    choice: Literal["A", "B", "tie"]
    reason: str


def card(row: dict) -> str:
    return "\n".join(f"{ko}: {row[k]}" for k, ko in FIELDS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--small", required=True, help="작은 규모 실행의 run-id")
    ap.add_argument("--large", required=True, help="큰 규모 실행의 run-id")
    ap.add_argument("--run-id", required=True, help="비교 기록을 둘 폴더 이름")
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--judges", type=int, default=3)
    ap.add_argument("--max-usd", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=20261219)
    ap.add_argument("--key-file", default=str(rf.DEFAULT_KEY_FILE))
    ap.add_argument("--runs-dir", default=str(Path(__file__).resolve().parent / "runs"))
    ap.add_argument("--no-fallback", action="store_true")
    ap.add_argument("--fake", action="store_true")
    args = ap.parse_args()
    args.scale, args.workers = "reduced", 1  # Run이 요구하는 값. 비교에서는 쓰지 않는다

    base = Path(args.runs_dir)
    src = {}
    for side in ("small", "large"):
        d = base / getattr(args, side)
        if not (d / "10_final.json").exists():
            sys.exit(f"최종 기록이 없는 실행: {d}")
        src[side] = dict(run=load_json(d / "run.json"), rows=load_json(d / "10_final.json")["rows"])
    if src["small"]["run"]["task"] != src["large"]["run"]["task"]:
        sys.exit("두 실행의 과제가 다르다.")
    task = src["small"]["run"]["task"]
    k = min(len(src["small"]["rows"]), len(src["large"]["rows"]))

    run = rf.Run(args)
    r = run.rng("compare")
    # 익명 코드: 두 실행의 최종 후보 전부를 섞어 P01…을 붙인다
    pool = [(side, row) for side in ("small", "large") for row in src[side]["rows"]]
    r.shuffle(pool)
    items, leaks = {}, []
    for i, (side, row) in enumerate(pool, 1):
        code = f"P{i:02d}"
        text = card(row)
        if LEAK.search(text):
            leaks.append(code)
            text = LEAK.sub("(다른 안)", text)
        items[code] = dict(source=side, id=row["id"], rank=row["rank"], text=text)
    save_json(run.p("key.json"), dict(small=args.small, large=args.large, k=k, leaks_scrubbed=leaks,
                                      items={c: {x: v[x] for x in ("source", "id", "rank")} for c, v in items.items()}))

    head = (f"[역할] 독립 심사자. 같은 과제에 대해 나온 최종 후보 {len(items)}개를 심사표대로 채점한다. 후보가 어디서 나왔는지, "
            f"다른 심사자가 몇 점을 줬는지는 알려 주지 않는다. 카드에 적힌 내용만으로 판단한다.\n작업: {task}\n{rf.rubric_text(DEFAULT_WEIGHTS)}\n\n"
            f"아래 {len(items)}개를 모두, ID마다 한 번씩 채점한다. note에는 판단 근거를 한 줄로 쓴다.")
    sheets = {}
    for j in range(1, args.judges + 1):
        order = list(items)
        run.rng(f"judge{j}").shuffle(order)
        inst = head + "\n\n" + "\n\n".join(f"[{c}]\n{items[c]['text']}" for c in order)
        rr = run.rng(f"fake{j}")
        out = run.ask("compare", f"judge_{j}", inst, rf.ScoreSheet, lambda: rf.ScoreSheet(scores=[
            rf.ItemScore(id=c, note="[가짜]", **{x: rr.randint(2, 5) for x in ITEMS}) for c in order]), max_tokens=32000)
        got = {s.id: s for s in out.scores if s.id in items and rf.valid_items(s)}
        if set(got) != set(items):
            raise rf.CallFailed(f"compare/judge_{j}: 채점이 빠졌거나 범위를 벗어난 후보 {sorted(set(items) - set(got))}")
        sheets[f"J{j}"] = {c: dict({x: getattr(s, x) for x in ITEMS}, total=total({x: getattr(s, x) for x in ITEMS}, DEFAULT_WEIGHTS),
                                   note=s.note) for c, s in got.items()}

    # 목록 대 목록: 각 실행의 상위 k개를 순위 순으로 보여 주고, 두 번째 심사자에게는 A와 B를 바꿔 보여 준다
    top = {side: [c for c, v in sorted(items.items(), key=lambda kv: kv[1]["rank"]) if v["source"] == side][:k]
           for side in ("small", "large")}
    lists = []
    for j, (a, b) in enumerate((("small", "large"), ("large", "small")), 1):
        show = lambda side: "\n\n".join(f"({n}) {items[c]['text']}" for n, c in enumerate(top[side], 1))
        inst = (f"[역할] 독립 심사자. 같은 과제에 대해 두 가지 방법으로 고른 최종 목록 A와 B가 있다. 각 목록은 그 방법이 매긴 순위 순이고 "
                f"{k}개씩이다. 사용자가 이 목록을 받아 실제로 하나를 골라 시도한다고 할 때, 어느 목록이 더 쓸모 있는지 고른다. "
                "판단 기준은 심사표의 다섯 항목과 목록 안 후보들이 서로 얼마나 다른 선택지인지다. 우열을 가릴 수 없으면 tie를 고른다. "
                f"reason에는 근거를 세 문장 안으로 쓴다.\n작업: {task}\n{rf.rubric_text(DEFAULT_WEIGHTS)}\n\n[목록 A]\n{show(a)}\n\n[목록 B]\n{show(b)}")
        rr = run.rng(f"fakelist{j}")
        out = run.ask("compare", f"list_{j}", inst, ListPick,
                      lambda: ListPick(choice=rr.choice(["A", "B", "tie"]), reason="[가짜]"), max_tokens=16000)
        lists.append(dict(evaluator=f"L{j}", shown_a=a, shown_b=b, choice=out.choice,
                          picked="tie" if out.choice == "tie" else (a if out.choice == "A" else b), reason=out.reason))

    mean = {c: round(statistics.mean(sheets[j][c]["total"] for j in sheets), 2) for c in items}
    pooled = sorted(items, key=lambda c: (-mean[c], c))
    per_judge = {j: {side: round(statistics.mean(sheets[j][c]["total"] for c in top[side]), 2) for side in top} for j in sheets}
    res = dict(
        small=args.small, large=args.large, model=args.model, judges=args.judges, k=k, weights=DEFAULT_WEIGHTS,
        item_mean=mean, sheets=sheets, top=top, pooled_order=pooled,
        topk_mean={side: round(statistics.mean(mean[c] for c in top[side]), 2) for side in top},
        topk_mean_per_judge=per_judge,
        top1_mean={side: mean[top[side][0]] for side in top},
        best_item_mean={side: max(mean[c] for c, v in items.items() if v["source"] == side) for side in top},
        all_mean={side: round(statistics.mean(mean[c] for c, v in items.items() if v["source"] == side), 2) for side in top},
        pooled_topk_sources={side: sum(items[c]["source"] == side for c in pooled[:k]) for side in top},
        list_votes=lists, calls=run.calls, usd=round(run.spent, 4), fake=args.fake)
    save_json(run.p("compare.json"), res)

    md = [f"# 블라인드 비교: {args.small} 대 {args.large}", "",
          f"심사 모델 {args.model}, 독립 심사자 {args.judges}명, 기본 배점. 각 실행 상위 {k}개를 비교했다.", "",
          "| | 작은 규모 | 큰 규모 |", "|---|---|---|",
          f"| 상위 {k}개 평균 | {res['topk_mean']['small']} | {res['topk_mean']['large']} |",
          f"| 1위 후보 | {res['top1_mean']['small']} | {res['top1_mean']['large']} |",
          f"| 가장 높게 채점된 후보 | {res['best_item_mean']['small']} | {res['best_item_mean']['large']} |",
          f"| 최종 후보 전체 평균 | {res['all_mean']['small']} | {res['all_mean']['large']} |",
          f"| 섞은 순위 상위 {k}개에 든 수 | {res['pooled_topk_sources']['small']} | {res['pooled_topk_sources']['large']} |", "",
          "심사자별 상위 평균: " + "; ".join(f"{j} 작은 {v['small']} / 큰 {v['large']}" for j, v in per_judge.items()), "",
          "목록 대 목록: " + "; ".join(f"{v['evaluator']}(A={v['shown_a']}) → {v['picked']}" for v in lists), "",
          "| 코드 | 출처 | 원래 순위 | 심사자 평균 | " + " | ".join(sheets) + " |", "|---|---|---|---|" + "---|" * len(sheets)]
    for c in pooled:
        md.append(f"| {c} | {items[c]['source']} | {items[c]['rank']} | {mean[c]} | " + " | ".join(str(sheets[j][c]['total']) for j in sheets) + " |")
    run.p("compare.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[2:13]))
    print(f"끝. 호출 {run.calls}회, ${run.spent:.2f}")


if __name__ == "__main__":
    try:
        main()
    except (rf.CallFailed, rf.BudgetExceeded) as e:
        print(f"멈춤: {e}", file=sys.stderr)
        sys.exit(2)
