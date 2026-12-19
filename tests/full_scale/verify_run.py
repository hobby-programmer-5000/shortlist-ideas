"""실행 폴더에 저장된 기록만으로 수량과 선발을 다시 계산해 검산한다. 모델을 부르지 않는다.

    python tests/full_scale/verify_run.py tests/full_scale/runs/<run-id>

FAIL이 하나라도 있으면 종료 코드 1. 결과는 verify_report.json에도 남긴다.
"""
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

from common import ITEMS, load_json, rank_key, save_json, total

checks = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append(dict(name=name, status="PASS" if ok else "FAIL", detail=detail))


def info(name: str, detail) -> None:
    checks.append(dict(name=name, status="INFO", detail=detail))


def items_ok(s: dict) -> bool:
    return all(isinstance(s.get(k), int) and 0 <= s[k] <= 5 for k in ITEMS)


def main(run_dir: Path) -> int:
    need = ["run.json", "00_criteria.json", "04_ledger.json", "05_scores.json", "06_prelim.json",
            "07_rejudge.json", "09_selection.json", "10_final.json", "10_final.md", "usage.jsonl"]
    missing = [n for n in need if not (run_dir / n).exists()]
    check("단계 파일이 모두 있음", not missing, f"없는 파일: {missing}" if missing else "")
    if missing:
        return report(run_dir)

    man = load_json(run_dir / "run.json")
    cfg = man["config"]
    w = load_json(run_dir / "00_criteria.json")["weights"]
    check("배점 합계 100", sum(w.values()) == 100, str(w))
    info("모델이 낸 배점을 그대로 썼는가", load_json(run_dir / "00_criteria.json")["weights_valid"])

    # 초안
    batches = [load_json(p) for p in sorted((run_dir / "02_drafts").glob("batch_*.json"))]
    drafts = {d["id"]: d for b in batches for d in b["drafts"]}
    n_drafts = sum(len(b["drafts"]) for b in batches)
    check("초안 ID가 모두 고유함", len(drafts) == n_drafts, f"{n_drafts}개 중 고유 {len(drafts)}개")
    first = [b for b in batches if b["batch"] <= cfg["batches"]]
    short = {b["batch"]: len(b["drafts"]) for b in first if len(b["drafts"]) != cfg["per_batch"]}
    check(f"첫 {cfg['batches']}묶음이 각 {cfg['per_batch']}개씩 냄", len(first) == cfg["batches"] and not short,
          f"묶음 {len(first)}개, 수량이 다른 묶음: {short}")

    # 원장
    led = load_json(run_dir / "04_ledger.json")
    entries = led["entries"]
    ids = [e["id"] for e in entries]
    check(f"원장이 정확히 {cfg['ledger']}개", len(entries) == cfg["ledger"], f"실제 {len(entries)}개")
    check("원장 ID가 I0001부터 빠짐없이 이어짐", ids == [f"I{i:04d}" for i in range(1, len(ids) + 1)])
    src = [s for e in entries for s in e["sources"]]
    check("원장의 출처 초안이 모두 실제 초안임", all(s in drafts for s in src), f"없는 초안: {[s for s in src if s not in drafts][:5]}")
    dup_src = [s for s, n in Counter(src).items() if n > 1]
    check("한 초안이 원장 두 곳에 들어가지 않음", not dup_src, f"{dup_src[:5]}")
    merge = load_json(run_dir / "03_merge.json")
    check("제외된 초안이 원장에 없음", not (set(merge["excluded"]) & set(src)))
    check("원장 행의 세 칸이 모두 채워짐", all(e[k].strip() for e in entries for k in ("situation", "mechanism", "observation")))
    norm = Counter(re.sub(r"\s+", "", e["situation"] + e["mechanism"]) for e in entries)
    same = sum(n - 1 for n in norm.values() if n > 1)
    check("글자까지 같은 중복 행 없음", same == 0, f"중복 {same}행")
    by_id = {e["id"]: e for e in entries}

    # 1차 채점
    sc = load_json(run_dir / "05_scores.json")["scores"]
    check("원장 전체가 한 번씩 채점됨", set(sc) == set(ids), f"채점 {len(sc)}개 / 원장 {len(ids)}개")
    check("1차 점수가 0~5 정수이고 총점이 재계산과 같음",
          all(items_ok(s) and s["total"] == total(s, w) for s in sc.values()))

    # 예선
    pre = load_json(run_dir / "06_prelim.json")
    ranked = sorted(sc, key=lambda c: rank_key(c, sc[c]))
    check(f"총점 상위 {cfg['top']}개가 재계산과 같음", pre["top"] == ranked[:cfg["top"]])
    res = [x["id"] for x in pre["rescue"]]
    check(f"구제 {cfg['rescue']}개: 상위와 겹치지 않고 원장 소속이며 이유가 있음",
          len(res) == cfg["rescue"] and len(set(res)) == len(res) and not (set(res) & set(pre["top"]))
          and all(c in by_id for c in res) and all(x["reason"].strip() for x in pre["rescue"]), f"실제 {len(res)}개")
    prelim = pre["top"] + res
    check(f"예선 통과가 고유 {cfg['top'] + cfg['rescue']}개", len(set(prelim)) == cfg["top"] + cfg["rescue"])

    # 독립 재채점
    rj = load_json(run_dir / "07_rejudge.json")
    n_judgments, blind_leaks = 0, []
    for j in ("A", "B"):
        js = rj["judges"][j]
        check(f"심사자 {j}가 예선 통과 전부를 한 번씩 채점", set(js["scores"]) == set(prelim)
              and sorted(js["codes"].values()) == sorted(prelim), f"{len(js['scores'])}건")
        check(f"심사자 {j} 점수가 0~5 정수이고 총점이 재계산과 같음",
              all(items_ok(s) and s["total"] == total(s, w) for s in js["scores"].values()))
        n_judgments += len(js["scores"])
    check(f"독립 심사 {2 * len(prelim)}건", n_judgments == 2 * len(prelim), f"실제 {n_judgments}건")
    check("두 심사자의 제시 순서가 다름", rj["judges"]["A"]["codes"] != rj["judges"]["B"]["codes"])
    rejudge_calls = sorted((run_dir / "calls").glob("rejudge__*.json"))
    for p in rejudge_calls:
        if re.search(r"\bI\d{4}\b|\bD\d{2}-\d{2}\b|총점|평균 점수", load_json(p)["prompt"]):
            blind_leaks.append(p.name)
    # 질문 기록이 없으면 확인한 것이 없으므로 통과로 치지 않는다
    check("재채점 질문에 원장·초안 ID와 이전 점수가 없음", bool(rejudge_calls) and not blind_leaks,
          f"{blind_leaks[:3]}" if rejudge_calls else "재채점 질문 기록(calls/rejudge__*.json)이 없음")
    avg = {}
    for c in prelim:
        a, b = rj["judges"]["A"]["scores"][c], rj["judges"]["B"]["scores"][c]
        avg[c] = dict({k: (a[k] + b[k]) / 2 for k in ITEMS}, total=round((a["total"] + b["total"]) / 2, 2))
    finals = sorted(avg, key=lambda c: rank_key(c, avg[c]))[:cfg["finals"]]
    check(f"평균 상위 {cfg['finals']}개 결선 명단이 재계산과 같음", rj["finals"] == finals)

    # 결선
    deb, exchange_ok, bad_files = {}, True, []
    for c in finals:
        p = run_dir / "08_finals" / f"{c}.json"
        if not p.exists():
            bad_files.append(c)
            continue
        d = deb[c] = load_json(p)
        texts = [d["advocate"]["reason"], d["opponent"]["objection"], d["rebuttal"]["reply"], d["judge"]["changed_reason"]]
        j = d["judge"]
        if not (all(t.strip() for t in texts) and items_ok(j) and j["total"] == total(j, w)
                and d["eligible"] == (j["evidence"] >= 3 and j["discriminate"] >= 3 and j["meets_must_conditions"])):
            bad_files.append(c)
        # 의견 교환이 실제로 이어졌는지: 재답변 질문에 반론이, 심사 질문에 재답변이 들어 있어야 한다
        reb = run_dir / "calls" / f"finals__{c}_3_rebuttal.json"
        jud = run_dir / "calls" / f"finals__{c}_4_judge.json"
        if not (reb.exists() and jud.exists() and d["opponent"]["objection"] in load_json(reb)["prompt"]
                and d["rebuttal"]["reply"] in load_json(jud)["prompt"]):
            exchange_ok = False
    check(f"결선 {cfg['finals']}건: 옹호·반론·재답변·심사가 모두 있고 점수와 적격 판정이 재계산과 같음",
          len(deb) == cfg["finals"] and not bad_files, f"문제 후보: {bad_files}")
    check("결선의 반론이 재답변에, 재답변이 심사에 실제로 전달됨", exchange_ok)

    # 최종 선발
    sel = load_json(run_dir / "09_selection.json")
    if len(deb) == len(finals):
        merged = sel["merged_into"]
        check("수렴 병합이 결선 후보 안에서만 일어남", all(a in deb and b in deb for a, b in merged.items()))
        rk = sorted([c for c in finals if deb[c]["eligible"] and c not in merged], key=lambda c: rank_key(c, deb[c]["judge"]))
        check("적격·병합 뒤 순위가 재계산과 같음", sel["ranked"] == rk)
        n = cfg["final"]
        expect = rk[:n]
        ls = sel["last_seat"]
        if len(rk) > n:
            ok_seat = (ls is not None and ls["by_score"] == rk[n - 1] and ls["challenger"] == rk[n]
                       and len(ls["votes"]) == 2 and ls["votes"][0]["shown_a"] == ls["votes"][1]["shown_b"]
                       and ls["votes"][0]["shown_b"] == ls["votes"][1]["shown_a"])
            if ok_seat:
                picks = [v["picked"] for v in ls["votes"]]
                winner = picks[0] if picks[0] == picks[1] else rk[n - 1]
                ok_seat = ls["winner"] == winner
                expect = rk[:n - 1] + [winner]
            check("마지막 자리 비교: 두 평가자, 순서 반대, 승자 규칙 일치", ok_seat)
        check(f"최종 {n}개가 재계산과 같음", sel["final"] == expect and len(expect) == n,
              f"실제 {len(sel['final'])}개 (적격 {len(rk)}개)")
        check("최종 후보가 모두 원장 → 예선 → 결선을 거침",
              all(c in by_id and c in prelim and c in finals for c in sel["final"]))

    # 보고
    rep = load_json(run_dir / "10_final.json")
    check("최종 표의 ID 순서와 점수가 선발 기록과 같음",
          [r["id"] for r in rep["rows"]] == sel["final"]
          and all(r["score"] == deb[r["id"]]["judge"]["total"] for r in rep["rows"] if r["id"] in deb))

    # 사용량
    usage = [json.loads(x) for x in (run_dir / "usage.jsonl").read_text(encoding="utf-8").splitlines()]
    other = [u["label"] for u in usage if u["served"] not in (man["model"], "fake")]
    info("호출 수", len(usage))
    info("실패로 기록된 호출", sum(u["stage"] == "failed" for u in usage))
    info("요청한 모델이 아닌 모델이 답한 호출", dict(count=len(other), labels=other[:10]))
    info("토큰(입력/출력/캐시 읽기/캐시 쓰기)", [sum(u[k] for u in usage) for k in ("input", "output", "cache_read", "cache_write")])
    info("비용 USD(하네스 가격표 기준 계산)", round(sum(u["usd"] for u in usage), 4))
    info("가짜 응답 실행인가", man["fake"])

    # 분석: 규모가 결과에 기여했는지 보는 숫자
    n_first = cfg["batches"]
    info("병합으로 빠진 초안 / 제외된 초안", [sum(len(g["members"]) - 1 for g in merge["groups"].values()), len(merge["excluded"])])
    info("병합 방식 / 재사용한 실행 / 이어받은 실행",
         [merge.get("mode", "single"), man.get("reused_from", ""),
          " ".join(x for x in (man.get("continued_from", ""), man.get("continue_stage", "")) if x)])
    if "initial" in merge:
        ini = merge["initial"]
        info("초기 병합: 통과/중복/제외/판정 없음", [ini["kept"], ini["duplicate"], ini["excluded"], len(ini["unjudged"])])
        info("초기 병합: 묶음 순서대로 통과한 수", [st["kept"] for st in ini["steps"]])
    info("보충 회차", [{k: x[k] for k in x if k != "steps"} for x in merge["supplements"]])

    def spread(cs):
        b = [by_id[c]["batch"] for c in cs]
        return dict(n=len(cs), 묶음_종류=len(set(b)), 보충_묶음에서=sum(x > n_first for x in b),
                    원장_뒤쪽_절반에서=sum(int(c[1:]) > len(ids) / 2 for c in cs))

    info("상위 선발의 출처 분포", spread(pre["top"]))
    info("구제 선발의 출처 분포", spread(res))
    info("결선의 출처 분포", spread(finals))
    info("최종의 출처 분포", spread(sel["final"]))
    info("구제로 올라와 결선/최종까지 간 수", [len(set(res) & set(finals)), len(set(res) & set(sel["final"]))])
    ta = [rj["judges"]["A"]["scores"][c]["total"] for c in prelim]
    tb = [rj["judges"]["B"]["scores"][c]["total"] for c in prelim]
    if len(set(ta)) > 1 and len(set(tb)) > 1:
        info("두 심사자 총점의 상관 / 평균 절대 차", [round(statistics.correlation(ta, tb), 3),
                                        round(statistics.mean(abs(x - y) for x, y in zip(ta, tb)), 2)])
    if deb:
        delta = {c: round(deb[c]["judge"]["total"] - avg[c]["total"], 2) for c in deb}
        info("토론 전후 총점 변화(최대 상승/최대 하락)", [max(delta.values()), min(delta.values())])
        info(f"재채점 순위 {cfg['final']}위 안이었다가 최종에서 빠진 수",
             len([c for c in finals[:cfg["final"]] if c not in sel["final"]]))
    return report(run_dir)


def report(run_dir: Path) -> int:
    fails = [c for c in checks if c["status"] == "FAIL"]
    for c in checks:
        print(f"[{c['status']}] {c['name']}" + (f" — {c['detail']}" if c["detail"] not in ("", None) else ""))
    passed = sum(c["status"] == "PASS" for c in checks)
    print(f"\nPASS {passed} / FAIL {len(fails)} / INFO {sum(c['status'] == 'INFO' for c in checks)}")
    save_json(run_dir / "verify_report.json", dict(passed=passed, failed=len(fails), checks=checks))
    return 1 if fails else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1])))
