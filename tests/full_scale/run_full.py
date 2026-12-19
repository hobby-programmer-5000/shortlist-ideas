"""모드 A(발굴·선별) 전체 규모 실행 하네스.

references/discovery.md의 절차를 Claude API 호출 여러 개로 나눠 실행한다.
호출 하나가 에이전트 한 명이고, 원장과 판정은 실행 폴더에 파일로 남는다.
단계별 파일이 이미 있으면 건너뛰므로 멈춘 실행은 같은 명령으로 이어 간다.

    python tests/full_scale/run_full.py --run-id r1 --model claude-haiku-5-5 --max-usd 2
    python tests/full_scale/run_full.py --run-id dry --fake      # 요청 없이 흐름만 시험

키는 리포 밖의 파일에서만 읽는다(--key-file). 환경 변수는 읽지 않는다.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import math
import random
import re
import sys
import threading
import time
from pathlib import Path
from typing import List, Literal

from pydantic import BaseModel, ValidationError

from common import DEFAULT_WEIGHTS, ITEM_KO, ITEMS, SCALES, load_json, rank_key, save_json, total

REPO = Path(__file__).resolve().parents[2]
DISCOVERY = REPO / "references" / "discovery.md"
FIRST_ACTION = REPO / "references" / "first-action.md"
SCENARIOS = REPO / "tests" / "scenarios.json"
DEFAULT_KEY_FILE = Path.home() / ".secrets" / "shortlist-ideas.key"

# USD / 100만 토큰: (입력, 출력, 캐시 읽기, 5분 캐시 쓰기).
# 2026-12-19에 platform.claude.com/docs/en/about-claude/pricing 에서 확인한 값.
PRICES = {
    "claude-fable-5-2": (8.0, 40.0, 0.20, 10.0),
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.5),
    "claude-opus-4-6": (5.0, 25.0, 0.50, 6.25),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}
HAIKU_LONG = (0.50, 2.50, 0.05, 0.625)  # Haiku 5.5, 프롬프트 10만 토큰 초과

HARNESS_NOTE = (
    "\n\n---\n[하네스 안내] 이 호출은 위 절차 가운데 한 단계를, 에이전트 한 명의 몫만 맡는다. "
    "사용자 메시지가 지정한 역할과 출력만 수행하라. 다른 단계를 대신 수행하지 마라. 한국어로 쓴다."
)


class CallFailed(RuntimeError):
    pass


class TokenLimit(CallFailed):
    pass


class BudgetExceeded(RuntimeError):
    pass


class LedgerShort(RuntimeError):
    """보충을 멈추기로 한 조건에 닿았다. 받은 답은 calls/에 남아 있어 --continue-from으로 이어 갈 수 있다."""


# ---------- 출력 형식 ----------

class Criteria(BaseModel):
    definition: str
    current_practice: str
    must_conditions: List[str]
    tradeoffs: List[str]
    unverified_assumptions: List[str]
    w_contribution: int
    w_evidence: int
    w_discriminate: int
    w_feasible: int
    w_added: int
    weight_reason: str


class Lens(BaseModel):
    user: str
    stage: str
    constraint: str
    question: str


class Lenses(BaseModel):
    lenses: List[Lens]


class Draft(BaseModel):
    situation: str
    mechanism: str
    observation: str


class Drafts(BaseModel):
    drafts: List[Draft]


class DupGroup(BaseModel):
    representative: str
    members: List[str]
    reason: str


class Exclusion(BaseModel):
    id: str
    reason: str


class MergeResult(BaseModel):
    groups: List[DupGroup]
    exclusions: List[Exclusion]


class NewCheck(BaseModel):
    id: str
    verdict: Literal["keep", "duplicate", "exclude"]
    duplicate_of: str
    reason: str


class NewChecks(BaseModel):
    checks: List[NewCheck]


class ItemScore(BaseModel):
    id: str
    contribution: int
    evidence: int
    discriminate: int
    feasible: int
    added: int
    note: str


class ScoreSheet(BaseModel):
    scores: List[ItemScore]


class RescuePick(BaseModel):
    id: str
    reason: str


class RescueList(BaseModel):
    picks: List[RescuePick]


class Advocate(BaseModel):
    reason: str
    first_trial: str


class Opponent(BaseModel):
    kind: Literal["반례", "더 단순한 대안", "손해 보는 사람"]
    objection: str
    better_when: str


class Rebuttal(BaseModel):
    reply: str
    narrowed_claim: str
    revised_first_trial: str


class FinalJudge(BaseModel):
    contribution: int
    evidence: int
    discriminate: int
    feasible: int
    added: int
    meets_must_conditions: bool
    changed_reason: str


class ConvergeGroup(BaseModel):
    ids: List[str]
    reason: str


class Converge(BaseModel):
    groups: List[ConvergeGroup]


class CardPick(BaseModel):
    choice: Literal["A", "B"]
    reason: str


class FinalRow(BaseModel):
    id: str
    idea_and_scene: str
    difference: str
    strongest_objection: str
    first_trial_and_criteria: str


class FinalReport(BaseModel):
    first_sentence: str
    rows: List[FinalRow]
    first_unit: str
    people_materials: str
    duration: str
    observe: str
    value_vs_today: str
    why_last_beat_next: str
    biggest_change: str


# ---------- 실행 상태와 호출 ----------

class Run:
    def __init__(self, args):
        self.args = args
        self.cfg = SCALES[args.scale]
        self.model = args.model
        self.fake = args.fake
        self.dir = Path(args.runs_dir) / args.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.system = DISCOVERY.read_text(encoding="utf-8") + HARNESS_NOTE
        self.spent = 0.0
        self.calls = 0
        usage = self.dir / "usage.jsonl"
        if usage.exists():
            for line in usage.read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                self.spent += rec["usd"]
                self.calls += 1
        self.client = None
        if not self.fake:
            if self.model not in PRICES:
                sys.exit(f"가격표에 없는 모델: {self.model}. PRICES에 확인한 가격을 먼저 넣어야 한다.")
            import anthropic

            self.anthropic = anthropic
            self.client = anthropic.Anthropic(api_key=read_key(Path(args.key_file)), max_retries=4)

    # 파일
    def p(self, name: str) -> Path:
        return self.dir / name

    def has(self, name: str) -> bool:
        return self.p(name).exists()

    def rng(self, tag: str) -> random.Random:
        return random.Random(f"{self.args.seed}:{tag}")

    # 호출
    def ask(self, stage: str, label: str, instruction: str, schema, fake, max_tokens: int = 16000, prefix: str = ""):
        """prefix는 여러 호출이 똑같이 공유하는 긴 앞부분이다. 따로 캐시 지점을 둬서 다시 읽는 값을 줄인다."""
        rec_path = self.dir / "calls" / f"{stage}__{label}.json"
        full_prompt = f"{prefix}\n\n{instruction}" if prefix else instruction
        if rec_path.exists():  # 멈췄다 이어 갈 때 같은 질문에 이미 받은 답은 다시 사지 않는다
            old = load_json(rec_path)
            if old["prompt"] == full_prompt:
                return schema.model_validate(old["response"])
        with self.lock:
            if not self.fake and self.spent >= self.args.max_usd:
                raise BudgetExceeded(f"누적 ${self.spent:.2f} ≥ 상한 ${self.args.max_usd:.2f}")
        t0 = time.time()
        if self.fake:
            out = fake()
            meta = dict(served="fake", stop="end_turn", input=0, output=0, cache_read=0, cache_write=0)
        else:
            try:
                out, meta = self._call(instruction, schema, max_tokens, f"{stage}/{label}", prefix)
            except TokenLimit:  # 출력이 한도에서 잘렸으면 한도를 두 배로 올려 한 번 더 묻는다
                out, meta = self._call(instruction, schema, min(64000, max_tokens * 2), f"{stage}/{label}", prefix)
        usd = 0.0 if self.fake else cost(self.model, meta)
        rec = dict(stage=stage, label=label, model=self.model, seconds=round(time.time() - t0, 1), usd=usd, **meta)
        with self.lock:
            self.spent += usd
            self.calls += 1
            with (self.dir / "usage.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        save_json(rec_path, dict(meta=rec, prompt=full_prompt, response=out.model_dump()))
        return out

    def _call(self, instruction, schema, max_tokens, where, prefix=""):
        a = self.anthropic
        content = instruction
        if prefix:
            content = [{"type": "text", "text": prefix, "cache_control": {"type": "ephemeral"}},
                       {"type": "text", "text": instruction}]
        kwargs = dict(
            model=self.model,
            max_tokens=max_tokens,
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": content}],
            # 응답은 아래에서 직접 파싱한다. SDK의 output_format에 맡기면 잘린 응답에서 stop_reason을 보기 전에 예외가 난다.
            output_config={"effort": self.args.effort,
                           "format": {"type": "json_schema", "schema": a.transform_schema(schema)}},
            thinking={"type": "adaptive"},
        )
        try:
            if self.model.startswith("claude-fable") and not self.args.no_fallback:
                # 안전 분류기가 거절하면 서버가 다른 모델로 다시 돌린다. 그 호출은 served 값으로 드러난다.
                # 이 경로는 실제 호출로 시험하지 않았다(기록된 실행은 모두 --no-fallback). 다른 모델이 답해도
                # 비용은 요청한 모델의 가격으로 계산하므로, served가 다른 호출의 usd는 맞지 않을 수 있다.
                stream = self.client.beta.messages.stream(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
            else:
                stream = self.client.messages.stream(**kwargs)
            with stream as s:
                msg = s.get_final_message()
        except a.RateLimitError as e:
            raise CallFailed(f"{where}: 재시도 뒤에도 속도 제한 ({e.message})") from e
        except a.APIStatusError as e:
            raise CallFailed(f"{where}: API 오류 {e.status_code} ({e.message})") from e
        except a.APIConnectionError as e:
            raise CallFailed(f"{where}: 연결 오류 ({e})") from e
        u = msg.usage
        meta = dict(served=msg.model, stop=msg.stop_reason, input=u.input_tokens, output=u.output_tokens,
                    cache_read=u.cache_read_input_tokens or 0, cache_write=u.cache_creation_input_tokens or 0)
        if msg.stop_reason != "end_turn":
            self._log_failed(where, meta)
            raise (TokenLimit if msg.stop_reason == "max_tokens" else CallFailed)(
                f"{where}: stop_reason={msg.stop_reason} (max_tokens={max_tokens})")
        text = next((b.text for b in msg.content if b.type == "text"), "")
        try:
            out = schema.model_validate_json(text)
        except ValidationError as e:
            self._log_failed(where, meta)
            raise CallFailed(f"{where}: 구조화 출력을 읽지 못함 ({e.error_count()}건)") from e
        return out, meta

    def _log_failed(self, where, meta):
        """실패한 호출도 과금되므로 사용량에 남긴다."""
        usd = cost(self.model, meta)
        with self.lock:
            self.spent += usd
            with (self.dir / "usage.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(dict(stage="failed", label=where, model=self.model, seconds=0, usd=usd, **meta),
                                   ensure_ascii=False) + "\n")

    def pool(self, fn, items):
        """items를 동시에 처리한다. 하나가 실패하면 나머지 결과를 받은 뒤 그 오류를 올린다."""
        with cf.ThreadPoolExecutor(max_workers=self.args.workers) as ex:
            futures = [ex.submit(fn, it) for it in items]
            results, first_error = [], None
            for fu in futures:
                try:
                    results.append(fu.result())
                except (CallFailed, BudgetExceeded) as e:
                    first_error = first_error or e
            if first_error:
                raise first_error
            return results


def read_key(path: Path) -> str:
    path = path.expanduser().resolve()
    if REPO in path.parents:
        sys.exit("키 파일이 리포 안에 있다. 공개 리포 밖으로 옮겨야 한다.")
    if not path.exists():
        sys.exit(f"키 파일이 없다: {path}")
    key = path.read_text(encoding="utf-8-sig").strip()
    if not key:
        sys.exit("키 파일이 비어 있다.")
    return key


def cost(model: str, m: dict) -> float:
    pin, pout, pread, pwrite = PRICES[model]
    if model == "claude-haiku-5-5" and m["input"] + m["cache_read"] + m["cache_write"] > 100_000:
        pin, pout, pread, pwrite = HAIKU_LONG
    return (m["input"] * pin + m["output"] * pout + m["cache_read"] * pread + m["cache_write"] * pwrite) / 1e6


def row(e: dict, cid: str = None) -> str:
    return f"{cid or e['id']} | {e['situation']} | {e['mechanism']} | {e['observation']}"


def context(task: str, c: dict) -> str:
    return (
        f"작업: {task}\n\n[1단계에서 고정한 기준]\n{c['definition']}\n"
        f"기존 방식: {c['current_practice']}\n"
        f"꼭 지킬 조건: {'; '.join(c['must_conditions'])}\n"
        f"절충 가능한 선호: {'; '.join(c['tradeoffs'])}\n"
        f"확인하지 못한 가정: {'; '.join(c['unverified_assumptions'])}\n"
    )


def rubric_text(w: dict) -> str:
    lines = [f"- {k} = {ITEM_KO[k]} (배점 {w[k]})" for k in ITEMS]
    return ("[심사표] 각 항목을 0~5 정수로 매긴다. 0은 기준을 충족할 이유를 제시하지 못함, "
            "3은 구체적인 근거나 확인 절차가 있음, 5는 해당 항목에서 경쟁안보다 우선할 구체적인 이유가 있음.\n"
            + "\n".join(lines))


def chunks(seq, n):
    return [seq[i:i + n] for i in range(0, len(seq), n)]


def valid_items(s) -> bool:
    return all(isinstance(getattr(s, k), int) and 0 <= getattr(s, k) <= 5 for k in ITEMS)


# ---------- 단계 ----------

def stage_criteria(run: Run, task: str) -> dict:
    name = "00_criteria.json"
    if run.has(name):
        return load_json(run.p(name))
    inst = (
        "[역할] 절차 1단계 담당. 후보를 보기 전에 이 작업에서 '좋다'의 뜻과 심사표를 고정한다.\n"
        f"작업: {task}\n\n"
        "definition에는 누가 무엇을 만들거나 결정하는지, 현재 방식, 무엇을 보면 나아졌다고 판단할지를 3~5문장으로 쓴다. "
        "current_practice에는 기존 방식을 한두 문장으로 쓴다. 꼭 지킬 조건, 절충할 수 있는 선호, 확인하지 못한 가정을 구별한다. "
        "배점 다섯 항목(w_contribution 기여, w_evidence 근거, w_discriminate 판별, w_feasible 실행, w_added 더하는 가치)은 "
        "합계 100이어야 한다. 기본은 30/25/20/15/10이고, 작업에 명시된 우선순위가 다를 때만 바꾸며 weight_reason에 이유를 쓴다."
    )
    out = run.ask("criteria", "main", inst, Criteria, lambda: Criteria(
        definition="[가짜] 정의", current_practice="[가짜] 기존 방식", must_conditions=["[가짜] 조건"],
        tradeoffs=["[가짜] 선호"], unverified_assumptions=["[가짜] 가정"], w_contribution=30, w_evidence=25,
        w_discriminate=20, w_feasible=15, w_added=10, weight_reason="기본 배점"))
    c = out.model_dump()
    w = {k: c[f"w_{k}"] for k in ITEMS}
    c["weights_as_returned"] = w
    c["weights_valid"] = sum(w.values()) == 100 and all(v > 0 for v in w.values())
    c["weights"] = w if c["weights_valid"] else dict(DEFAULT_WEIGHTS)  # 합계가 100이 아니면 기본 배점을 쓰고 그 사실을 남긴다
    save_json(run.p(name), c)
    return c


def ask_lenses(run: Run, label: str, ctx: str, n: int, extra: str = "") -> list:
    inst = (
        f"[역할] 절차 2단계의 묶음 설계 담당. 초안을 쓸 에이전트 {n}명에게 나눠 줄 관점 {n}개를 정한다.\n{ctx}\n{extra}\n"
        f"관점마다 user(어떤 사용자), stage(작업의 어느 단계), constraint(어떤 제약), question(발상 질문)을 다르게 한다. "
        f"발상 질문은 절차 2단계에 나온 종류(순서 바꾸기, 한 단계 없애기, 다른 감각이나 매체, 가장 불리한 사람에게서 시작, "
        f"실패에서 거꾸로, 기존 도구만 쓰기, 타 분야에서 빌리기 등)를 고루 쓰고, 실현 가능한 개선과 관점을 바꾸는 제안이 모두 나오게 한다. "
        f"정확히 {n}개."
    )
    out = run.ask("lenses", label, inst, Lenses, lambda: Lenses(lenses=[
        Lens(user=f"[가짜] 사용자{i}", stage="단계", constraint="제약", question="질문") for i in range(n)]))
    lenses = [x.model_dump() for x in out.lenses][:n]
    if len(lenses) < n:
        raise CallFailed(f"lenses/{label}: {n}개를 요청했는데 {len(lenses)}개")
    return lenses


def write_batch(run: Run, ctx: str, b: int, lens: dict) -> dict:
    name = f"02_drafts/batch_{b:02d}.json"
    if run.has(name):
        return load_json(run.p(name))
    n = run.cfg["per_batch"]
    inst = (
        f"[역할] 절차 2단계의 묶음 {b} 담당 에이전트 한 명. 다른 작성자의 후보와 순위는 볼 수 없다.\n{ctx}\n"
        f"[이 묶음의 관점] 사용자: {lens['user']} / 작업 단계: {lens['stage']} / 제약: {lens['constraint']} / "
        f"발상 질문: {lens['question']}\n\n"
        f"이 관점에서 서로 다른 초안을 정확히 {n}개 쓴다. 초안마다 situation(누구의 어떤 상황 또는 표현 의도), "
        f"mechanism(제안하는 선택·작동 원리), observation(차이를 판별할 관찰)을 각각 한두 문장으로 쓴다. "
        f"이름이나 대상만 바꾼 문장 치환, 꼭 지킬 조건 위반, 기존 방식의 단순 반복은 쓰지 않는다. ID는 프로그램이 붙인다."
    )
    r = run.rng(f"draft{b}")
    def fake_drafts(m, tag=""):
        return Drafts(drafts=[Draft(situation=f"[가짜] 묶음{b} 상황{tag}{k}", mechanism=f"원리 {r.randrange(10**6)}",
                                    observation="관찰") for k in range(m)])

    # 가짜 응답에서는 묶음 3만 하나 덜 내게 해서 아래의 추가 요청 경로를 시험한다
    out = run.ask("drafts", f"batch_{b:02d}", inst, Drafts, lambda: fake_drafts(n - 1 if b == 3 else n))
    got, topup = list(out.drafts[:n]), 0
    if len(got) < n:
        miss = n - len(got)
        mine = "\n".join(f"- {d.situation} / {d.mechanism}" for d in got)
        more = run.ask("drafts", f"batch_{b:02d}_topup",
                       f"{inst}\n\n[이어서] 방금 네가 쓴 초안은 {len(got)}개였다. 아래 초안과 겹치지 않는 초안을 정확히 {miss}개 더 쓴다.\n{mine}",
                       Drafts, lambda: fake_drafts(miss, "추가"))
        extra = list(more.drafts[:miss])
        topup, got = len(extra), got + extra
    drafts = [dict(id=f"D{b:02d}-{k + 1:02d}", batch=b, **d.model_dump()) for k, d in enumerate(got)]
    rec = dict(batch=b, lens=lens, requested=n, returned=len(out.drafts), topup=topup, drafts=drafts)
    save_json(run.p(name), rec)
    return rec


def stage_drafts(run: Run, ctx: str) -> list:
    name = "01_lenses.json"
    if run.has(name):
        lenses = load_json(run.p(name))
    else:
        lenses = ask_lenses(run, "main", ctx, run.cfg["batches"])
        save_json(run.p(name), lenses)
    recs = run.pool(lambda it: write_batch(run, ctx, it[0], it[1]), list(enumerate(lenses, 1)))
    return [d for rec in recs for d in rec["drafts"]]


def absorb(run: Run, ctx: str, entries: list, surplus: list, excluded: dict, new: list, label: str, size: int,
           chunk: int) -> dict:
    """new 초안을 chunk개씩 차례로, 지금까지 남은 후보 전부와 대조해 entries에 더한다.

    앞 조각에서 통과한 초안을 다음 조각이 보므로 묶음 사이의 중복도 잡힌다. 먼저 들어온 쪽이 대표로 남는다.
    """
    new_by_id = {d["id"]: d for d in new}
    kept_new = {}
    log = dict(label=label, written=len(new), kept=0, duplicate=0, duplicate_unresolved=0, excluded=0,
               unjudged=[], unprocessed=0, steps=[])
    line = lambda i: f"E{i:04d} | {entries[i]['situation']} | {entries[i]['mechanism']}"
    start, prefix = 0, ""
    for ci, part in enumerate(chunks(new, chunk), 1):
        if len(entries) >= size:
            log["unprocessed"] += len(part)
            continue
        if ci % 5 == 1:  # 다섯 조각마다 캐시되는 앞부분을 새로 잡는다
            start = len(entries)
            prefix = "[기존 후보: ID | 상황 | 원리]\n" + "\n".join(line(i) for i in range(start)) if start else ""
        before = len(entries)
        added = "\n".join(line(i) for i in range(start, before)) or "(없음)"
        inst = (
            f"[그 뒤에 통과한 후보: ID | 상황 | 원리]\n{added}\n\n"
            "[역할] 절차 2단계의 병합·제외 담당. 새 초안마다 keep(유효), duplicate(위 후보나 다른 새 초안과 상황·원리·결과가 같음), "
            "exclude(꼭 지킬 조건 위반·기존 방식의 단순 반복·행 수를 채우는 문장 치환) 중 하나로 판정한다. 이름이나 원리가 비슷해도 "
            "사용자의 다음 행동이나 검증할 예측이 실질적으로 다르면 keep이다. duplicate이면 duplicate_of에 같은 후보의 ID(E로 시작하거나, "
            "새 초안이면 D로 시작)를 적고, 아니면 빈 문자열로 둔다. 새 초안끼리 같으면 먼저 나온 것을 keep으로 둔다. "
            f"새 초안 모두 한 번씩 판정한다.\n{ctx}\n[새 초안: ID | 상황 | 원리 | 판별 관찰]\n" + "\n".join(row(d) for d in part)
        )
        rr = run.rng(f"absorb{label}-{ci}")
        chk = run.ask("merge", f"{label}_{ci:02d}", inst, NewChecks, lambda: NewChecks(checks=[
            NewCheck(id=d["id"], verdict="duplicate" if before and rr.random() < run.args.fake_dup_rate else "keep",
                     duplicate_of="E0000" if before else "", reason="[가짜]") for d in part]),
            max_tokens=32000, prefix=prefix)
        verdicts = {c.id: c for c in chk.checks if c.id in new_by_id}
        step = dict(chunk=ci, existing=before, kept=0, duplicate=0, excluded=0)
        for d in part:
            c = verdicts.get(d["id"])
            if c is None:
                log["unjudged"].append(d["id"])  # 판정이 없는 초안은 원장에 넣지 않는다
            elif c.verdict == "keep":
                e = dict(sources=[d["id"]], batch=d["batch"], situation=d["situation"],
                         mechanism=d["mechanism"], observation=d["observation"])
                kept_new[d["id"]] = e
                (entries if len(entries) < size else surplus).append(e)
                step["kept"] += 1
            elif c.verdict == "duplicate":
                m = re.fullmatch(r"E(\d{4})", c.duplicate_of)
                target = entries[int(m.group(1))] if m and int(m.group(1)) < len(entries) else kept_new.get(c.duplicate_of)
                if target is not None:
                    target["sources"].append(d["id"])
                else:
                    log["duplicate_unresolved"] += 1  # 중복이라 했지만 가리킨 ID가 없다. 원장에는 넣지 않는다
                step["duplicate"] += 1
            else:
                excluded[d["id"]] = c.reason
                step["excluded"] += 1
        for k in ("kept", "duplicate", "excluded"):
            log[k] += step[k]
        log["steps"].append(step)
    return log


def merge_single(run: Run, ctx: str, drafts: list, excluded: dict):
    """초안 전체를 한 호출이 보고 병합·제외한다. 1,000개 규모에서는 묶음 사이의 중복을 거의 잡지 못했다(haiku-full 실행)."""
    by_id = {d["id"]: d for d in drafts}
    inst = (
        f"[역할] 절차 2단계의 병합·제외 담당. 아래는 모든 묶음의 초안 {len(drafts)}개다.\n{ctx}\n"
        "(a) 상황·원리·결과가 같은 초안은 groups로 묶고 대표 하나를 정한다. 이름이 비슷해도 사용자의 다음 행동이나 "
        "검증할 예측이 실질적으로 다르면 묶지 않는다. 구성원이 2개 이상인 묶음만 적고, 한 ID는 한 묶음에만 넣는다.\n"
        "(b) 꼭 지킬 조건 위반, 기존 방식의 단순 반복, 행 수를 채우는 문장 치환은 exclusions에 사유와 함께 적는다.\n"
        "해당 없는 초안은 적지 않는다.\n\n[초안: ID | 상황 | 원리 | 판별 관찰]\n" + "\n".join(row(d) for d in drafts)
    )
    r = run.rng("merge")

    def fake_merge():
        ids = list(by_id)
        r.shuffle(ids)
        k = max(1, len(ids) // 40)
        groups = [DupGroup(representative=ids[2 * i], members=[ids[2 * i], ids[2 * i + 1]], reason="[가짜] 같은 원리")
                  for i in range(k)]
        return MergeResult(groups=groups, exclusions=[Exclusion(id=x, reason="[가짜] 조건 위반")
                                                      for x in ids[2 * k:2 * k + max(1, k // 2)]])

    res = run.ask("merge", "main", inst, MergeResult, fake_merge, max_tokens=64000)
    ignored, merged_into, rep_members = [], {}, {}
    for g in res.groups:
        members = [m for m in dict.fromkeys([g.representative] + g.members)]
        bad = [m for m in members if m not in by_id or m in merged_into or m in rep_members]
        members = [m for m in members if m not in bad]
        if bad:
            ignored.append(dict(kind="group_member", ids=bad, reason="없는 ID이거나 이미 다른 묶음에 있음"))
        if g.representative not in members or len(members) < 2:
            continue
        rep_members[g.representative] = dict(members=members, reason=g.reason)
        for m in members[1:]:
            merged_into[m] = g.representative
    for x in res.exclusions:
        if x.id not in by_id:
            ignored.append(dict(kind="exclusion", ids=[x.id], reason="없는 ID"))
        elif x.id not in merged_into:  # 대표가 제외되면 그 묶음 전체가 빠진다
            excluded[x.id] = x.reason
    entries = []
    for d in drafts:
        if d["id"] in merged_into or d["id"] in excluded:
            continue
        sources = list(rep_members[d["id"]]["members"]) if d["id"] in rep_members else [d["id"]]
        entries.append(dict(sources=sources, batch=d["batch"], situation=d["situation"],
                            mechanism=d["mechanism"], observation=d["observation"]))
    return entries, dict(single_groups=rep_members, ignored=ignored)


def stage_ledger(run: Run, ctx: str, drafts: list) -> list:
    name = "04_ledger.json"
    if run.has(name):
        return load_json(run.p(name))["entries"]
    size = run.cfg["ledger"]
    excluded, surplus = {}, []
    merge_log = dict(mode=run.args.merge, drafts=len(drafts))

    # (a) 병합·제외
    if run.args.merge == "single":
        entries, extra = merge_single(run, ctx, drafts, excluded)
        merge_log.update(extra)
    else:
        entries = []
        merge_log["initial"] = absorb(run, ctx, entries, surplus, excluded, drafts, "initial", size, run.cfg["per_batch"])
    merge_log["valid_after_merge"] = len(entries)
    merge_log["supplements"] = []

    # (b) 모자라면 덜 탐색한 영역에서 보충한다 (--supplement-rounds 회까지)
    lenses = load_json(run.p("01_lenses.json"))
    next_batch = run.cfg["batches"] + 1
    factors = [float(x) for x in run.args.supplement_oversample.split(",")]
    for rnd in range(1, run.args.supplement_rounds + 1):
        need = size - len(entries)
        if need <= 0:
            break
        factor = factors[min(rnd, len(factors)) - 1]  # 회차별 초과 작성 배수. 마지막 값을 이후 회차에 계속 쓴다
        n_l = max(1, math.ceil(need * factor / run.cfg["per_batch"]))
        used = "\n".join(f"- {x['user']} / {x['stage']} / {x['constraint']} / {x['question']}" for x in lenses)
        new_lenses = ask_lenses(run, f"supplement_{rnd}", ctx, n_l,
                                f"유효 후보가 {need}개 모자라 보충한다. 아래는 이미 쓴 관점이다. 여기서 덜 탐색한 영역만 고른다.\n{used}")
        lenses += new_lenses
        recs = run.pool(lambda it: write_batch(run, ctx, it[0], it[1]),
                        [(next_batch + i, x) for i, x in enumerate(new_lenses)])
        next_batch += len(new_lenses)
        new = [d for rec in recs for d in rec["drafts"]]
        log = absorb(run, ctx, entries, surplus, excluded, new, f"supplement_{rnd}", size, 50)
        judged = log["kept"] + log["duplicate"] + log["excluded"]
        log.update(round=rnd, need=need, oversample=factor, judged=judged,
                   keep_rate=round(log["kept"] / judged, 3) if judged else None)
        merge_log["supplements"].append(log)
        if judged and log["kept"] / judged < run.args.supplement_min_rate and len(entries) < size:
            save_json(run.p("03_merge_partial.json"), dict(merge_log, valid_so_far=len(entries)))
            raise LedgerShort(f"보충 {rnd}회차 통과율 {log['kept']}/{judged}이 기준 {run.args.supplement_min_rate} 미만. "
                              f"원장 후보 {len(entries)}개에서 멈춤")
    if run.args.require_full_ledger and len(entries) < size:
        save_json(run.p("03_merge_partial.json"), dict(merge_log, valid_so_far=len(entries)))
        raise LedgerShort(f"보충 {run.args.supplement_rounds}회 뒤에도 원장 후보 {len(entries)}개 (목표 {size}개)")
    merge_log["groups"] = {e["sources"][0]: dict(members=e["sources"]) for e in entries if len(e["sources"]) > 1}
    merge_log["excluded"] = excluded
    merge_log["surplus_not_in_ledger"] = [e["sources"][0] for e in surplus]
    save_json(run.p("03_merge.json"), merge_log)
    for i, e in enumerate(entries, 1):
        e["id"] = f"I{i:04d}"
    save_json(run.p(name), dict(target=size, size=len(entries), entries=entries))
    return entries


def score_sheet(run: Run, stage: str, label: str, head: str, rows: dict, w: dict) -> dict:
    """rows(코드→행 텍스트)를 채점시켜 코드→항목 점수를 돌려준다. 빠지거나 범위를 벗어난 것은 한 번 다시 묻는다."""
    done = {}
    for attempt in (1, 2):
        todo = {c: t for c, t in rows.items() if c not in done}
        if not todo:
            break
        inst = (f"{head}\n{rubric_text(w)}\n\n아래 {len(todo)}개를 모두, ID마다 한 번씩 채점한다. "
                f"note에는 판단 근거를 한 줄로 쓴다.\n\n[후보: ID | 상황 | 원리 | 판별 관찰]\n" + "\n".join(todo.values()))
        r = run.rng(f"{stage}{label}{attempt}")
        out = run.ask(stage, label if attempt == 1 else f"{label}_retry", inst, ScoreSheet, lambda: ScoreSheet(scores=[
            ItemScore(id=c, note="[가짜]", **{k: r.randint(0, 5) for k in ITEMS}) for c in todo]))
        for s in out.scores:
            if s.id in todo and s.id not in done and valid_items(s):
                done[s.id] = dict({k: getattr(s, k) for k in ITEMS}, note=s.note)
    missing = [c for c in rows if c not in done]
    if missing:
        raise CallFailed(f"{stage}/{label}: 다시 물어도 채점이 빠진 후보 {len(missing)}개")
    return done


def stage_scores(run: Run, ctx: str, entries: list, w: dict) -> dict:
    name = "05_scores.json"
    if run.has(name):
        return load_json(run.p(name))["scores"]
    order = [e["id"] for e in entries]
    run.rng("score").shuffle(order)  # 묶음이 한 채점자에게 몰리지 않게 섞는다
    by_id = {e["id"]: e for e in entries}
    head = f"[역할] 절차 3단계의 1차 채점 담당. 후보를 보기 전에 고정한 심사표로 채점한다.\n{ctx}"

    def one(it):
        i, ids = it
        part = f"05_scores/chunk_{i:02d}.json"
        if run.has(part):
            return load_json(run.p(part))
        got = score_sheet(run, "score", f"chunk_{i:02d}", head, {c: row(by_id[c]) for c in ids}, w)
        for c in got:
            got[c]["chunk"] = i
        save_json(run.p(part), got)
        return got

    scores = {}
    for part in run.pool(one, list(enumerate(chunks(order, run.cfg["score_chunk"]), 1))):
        scores.update(part)
    for c, s in scores.items():
        s["total"] = total(s, w)
    save_json(run.p(name), dict(weights=w, order=order, scores=scores))
    return scores


def stage_prelim(run: Run, ctx: str, entries: list, scores: dict) -> dict:
    name = "06_prelim.json"
    if run.has(name):
        return load_json(run.p(name))
    n_top, n_res = run.cfg["top"], run.cfg["rescue"]
    ranked = sorted(scores, key=lambda c: rank_key(c, scores[c]))
    top, rest = ranked[:n_top], ranked[n_top:]
    by_id = {e["id"]: e for e in entries}
    pool_ids = [c for c in rest if scores[c]["discriminate"] >= 3]  # '확인 방법이 뚜렷한' 후보로 먼저 좁힌다
    filtered = len(pool_ids) >= 2 * n_res
    if not filtered:
        pool_ids = rest
    picks = {}
    for attempt in (1, 2):
        need = n_res - len(picks)
        if need <= 0:
            break
        cand = [c for c in pool_ids if c not in picks]
        inst = (
            f"[역할] 절차 3단계의 구제 선발 담당. 총점 상위 {n_top}개에 들지 못한 후보 가운데, 심사표가 놓치기 쉬운 관점이면서 "
            f"확인 방법이 뚜렷한 후보를 정확히 {need}개 고르고 각각 구제 이유를 쓴다. 과소대표된 필요와 판별 가능성으로 정한다.\n{ctx}\n"
            "[후보: ID | 상황 | 원리 | 판별 관찰]\n" + "\n".join(row(by_id[c]) for c in cand)
        )
        r = run.rng(f"rescue{attempt}")
        out = run.ask("rescue", f"try_{attempt}", inst, RescueList, lambda: RescueList(picks=[
            RescuePick(id=c, reason="[가짜] 구제") for c in r.sample(cand, need)]), max_tokens=32000)
        for pk in out.picks:
            if pk.id in cand and pk.id not in picks and len(picks) < n_res:
                picks[pk.id] = pk.reason
    if len(picks) < n_res:
        raise CallFailed(f"rescue: 다시 물어도 구제 {n_res}개를 채우지 못함 ({len(picks)}개)")
    rec = dict(top=top, rescue=[dict(id=c, reason=t) for c, t in picks.items()],
               rescue_pool=len(pool_ids), rescue_pool_filtered_by_discriminate=filtered)
    save_json(run.p(name), rec)
    return rec


def stage_rejudge(run: Run, ctx: str, entries: list, prelim: dict, w: dict) -> dict:
    name = "07_rejudge.json"
    if run.has(name):
        return load_json(run.p(name))
    by_id = {e["id"]: e for e in entries}
    ids = prelim["top"] + [x["id"] for x in prelim["rescue"]]
    head = ("[역할] 절차 3단계의 독립 재채점 담당. 어느 후보도 작성하지 않았고, 작성자와 이전 점수는 가려져 있다. "
            f"다른 심사자의 판정은 볼 수 없다.\n{ctx}")
    judges = {}
    for j in ("A", "B"):
        order = list(ids)
        run.rng(f"judge{j}").shuffle(order)
        codes = {f"K{n:03d}": c for n, c in enumerate(order, 1)}  # 원장 ID는 묶음 순서를 드러내므로 익명 코드를 쓴다

        def one(it, j=j, codes=codes):
            i, part_codes = it
            part = f"07_rejudge/judge_{j}_chunk_{i:02d}.json"
            if run.has(part):
                return load_json(run.p(part))
            got = score_sheet(run, "rejudge", f"judge_{j}_chunk_{i:02d}", head,
                              {k: row(by_id[codes[k]], k) for k in part_codes}, w)
            save_json(run.p(part), got)
            return got

        got = {}
        for part in run.pool(one, list(enumerate(chunks(list(codes), run.cfg["judge_chunk"]), 1))):
            got.update(part)
        judges[j] = dict(codes=codes, scores={codes[k]: dict(s, total=total(s, w)) for k, s in got.items()})
    avg = {}
    for c in ids:
        a, b = judges["A"]["scores"][c], judges["B"]["scores"][c]
        avg[c] = dict({k: (a[k] + b[k]) / 2 for k in ITEMS}, total=round((a["total"] + b["total"]) / 2, 2))
    finals = sorted(avg, key=lambda c: rank_key(c, avg[c]))[:run.cfg["finals"]]
    rec = dict(judges=judges, avg=avg, finals=finals)
    save_json(run.p(name), rec)
    return rec


def debate(run: Run, ctx: str, e: dict, others: list, w: dict) -> dict:
    name = f"08_finals/{e['id']}.json"
    if run.has(name):
        return load_json(run.p(name))
    cid = e["id"]
    card = f"[후보]\n상황: {e['situation']}\n원리: {e['mechanism']}\n판별 관찰: {e['observation']}"
    adv = run.ask("finals", f"{cid}_1_advocate",
                  f"[역할] 절차 4단계의 옹호자. 이 후보를 지금 택할 구체적인 이유(reason)와, 바로 해볼 수 있는 첫 시도(first_trial)를 쓴다.\n{ctx}\n{card}",
                  Advocate, lambda: Advocate(reason="[가짜] 이유", first_trial="[가짜] 첫 시도"))
    opp = run.ask("finals", f"{cid}_2_opponent",
                  "[역할] 절차 4단계의 반대자. 가장 강한 반례, 더 단순한 대안, 손해를 보는 사람 가운데 하나를 골라(kind) 반론(objection)을 쓴다. "
                  "'이걸 처음 해보는 순간 무엇이 달라지고, 어떤 조건이면 다른 안이 더 나은가?'에 대한 답을 better_when에 쓴다.\n"
                  f"{ctx}\n{card}\n\n[옹호자의 주장]\n이유: {adv.reason}\n첫 시도: {adv.first_trial}\n\n"
                  "[결선의 다른 후보들]\n" + "\n".join(f"- {o}" for o in others),
                  Opponent, lambda: Opponent(kind="반례", objection="[가짜] 반론", better_when="[가짜] 조건"))
    reb = run.ask("finals", f"{cid}_3_rebuttal",
                  "[역할] 절차 4단계의 옹호자(재답변). 반대자의 실제 반론을 읽고 근거로 답하거나(reply) 주장의 범위를 줄인다(narrowed_claim: "
                  "줄이지 않으면 원래 주장을 그대로 적는다). 실제로 첫 시도를 막는 조건이 있으면 그 조건 안에서 가능한 행동으로 고친다(revised_first_trial).\n"
                  f"{ctx}\n{card}\n\n[내 처음 주장]\n이유: {adv.reason}\n첫 시도: {adv.first_trial}\n\n"
                  f"[반대자의 반론: {opp.kind}]\n{opp.objection}\n다른 안이 더 나은 조건: {opp.better_when}",
                  Rebuttal, lambda: Rebuttal(reply="[가짜] 답", narrowed_claim="[가짜] 주장", revised_first_trial="[가짜] 첫 시도"))
    r = run.rng(f"final{cid}")
    jud = run.ask("finals", f"{cid}_4_judge",
                  "[역할] 절차 4단계의 비작성자 심사자. 이 후보를 쓰지 않았고 토론에도 참여하지 않았다. 처음의 심사표로 다시 채점하고, "
                  "토론으로 바뀐 근거를 한 줄(changed_reason)로 남긴다. 꼭 지킬 조건을 모두 충족하는지(meets_must_conditions)도 판정한다.\n"
                  f"{ctx}\n{rubric_text(w)}\n\n{card}\n\n[옹호]\n{adv.reason}\n첫 시도: {adv.first_trial}\n\n"
                  f"[반론: {opp.kind}]\n{opp.objection}\n다른 안이 더 나은 조건: {opp.better_when}\n\n"
                  f"[재답변]\n{reb.reply}\n줄인 주장: {reb.narrowed_claim}\n고친 첫 시도: {reb.revised_first_trial}",
                  FinalJudge, lambda: FinalJudge(meets_must_conditions=r.random() > 0.05, changed_reason="[가짜]",
                                                 **{k: r.randint(3, 5) for k in ITEMS}))
    if not valid_items(jud):
        raise CallFailed(f"finals/{cid}: 심사 점수가 0~5 범위를 벗어남")
    items = {k: getattr(jud, k) for k in ITEMS}
    rec = dict(id=cid, advocate=adv.model_dump(), opponent=opp.model_dump(), rebuttal=reb.model_dump(),
               judge=dict(items, total=total(items, w), meets_must_conditions=jud.meets_must_conditions,
                          changed_reason=jud.changed_reason))
    rec["eligible"] = items["evidence"] >= 3 and items["discriminate"] >= 3 and jud.meets_must_conditions
    save_json(run.p(name), rec)
    return rec


def card_text(d: dict, e: dict) -> str:
    # 칸을 자르지 않는다. 300자에서 잘랐을 때 fable-full 실행의 평가자가 잘린 카드로 판단했다.
    return (f"아이디어: {e['mechanism']}\n사용 장면: {e['situation']}\n첫 시도: {d['rebuttal']['revised_first_trial']}\n"
            f"가장 강한 반론: {d['opponent']['objection']}\n반론에 대한 답: {d['rebuttal']['reply']}")


def stage_selection(run: Run, ctx: str, entries: list, rejudge: dict, w: dict) -> dict:
    name = "09_selection.json"
    if run.has(name):
        return load_json(run.p(name))
    by_id = {e["id"]: e for e in entries}
    finals = rejudge["finals"]
    debates = {d["id"]: d for d in run.pool(
        lambda c: debate(run, ctx, by_id[c], [by_id[o]["mechanism"] for o in finals if o != c], w), finals)}

    # 토론 뒤 같은 결정으로 수렴한 제안을 합친다
    lines = "\n".join(f"{c} | {by_id[c]['mechanism']} | 줄인 주장: {debates[c]['rebuttal']['narrowed_claim']} | "
                      f"첫 시도: {debates[c]['rebuttal']['revised_first_trial']}" for c in finals)
    r = run.rng("converge")
    out = run.ask("select", "converge",
                  "[역할] 절차 4단계의 수렴 점검 담당. 토론 뒤 사용자가 내릴 결정과 첫 시도가 사실상 같아진 후보끼리 groups로 묶는다. "
                  f"실질적으로 다른 결정이면 묶지 않는다. 묶을 것이 없으면 빈 목록을 낸다.\n{ctx}\n[결선 후보]\n{lines}",
                  Converge, lambda: Converge(groups=[ConvergeGroup(ids=r.sample(finals, 2), reason="[가짜] 같은 결정")]))
    merged_into, groups, seen = {}, [], set()
    for g in out.groups:
        ids = [c for c in dict.fromkeys(g.ids) if c in debates and c not in seen]
        if len(ids) < 2:
            continue
        seen.update(ids)
        keep = sorted(ids, key=lambda c: (not debates[c]["eligible"],) + rank_key(c, debates[c]["judge"]))[0]
        groups.append(dict(ids=ids, kept=keep, reason=g.reason))
        for c in ids:
            if c != keep:
                merged_into[c] = keep
    ranked = sorted([c for c in finals if debates[c]["eligible"] and c not in merged_into],
                    key=lambda c: rank_key(c, debates[c]["judge"]))
    n = run.cfg["final"]
    final, last_seat = ranked[:n], None
    if len(ranked) > n:
        a, b = ranked[n - 1], ranked[n]
        votes = []
        for who, (x, y) in (("E1", (a, b)), ("E2", (b, a))):  # 두 평가자에게 순서를 반대로 보여 준다
            rr = run.rng(f"seat{who}")
            pick = run.ask("select", f"last_seat_{who}",
                           "[역할] 절차 4단계의 마지막 자리 평가자. 이전 판정과 점수는 가려져 있다. 같은 형식의 익명 카드 두 장 가운데, "
                           f"이 작업에서 먼저 해볼 가치가 더 큰 쪽을 고르고 이유를 쓴다.\n{ctx}\n[카드 A]\n{card_text(debates[x], by_id[x])}\n\n"
                           f"[카드 B]\n{card_text(debates[y], by_id[y])}",
                           CardPick, lambda: CardPick(choice=rr.choice(["A", "B"]), reason="[가짜]"))
            votes.append(dict(evaluator=who, shown_a=x, shown_b=y, picked=x if pick.choice == "A" else y, reason=pick.reason))
        agreed = votes[0]["picked"] == votes[1]["picked"]
        winner = votes[0]["picked"] if agreed else a  # 갈리면 결선 점수 순서(동점 규칙)를 유지한다
        loser = b if winner == a else a
        final = ranked[:n - 1] + [winner]
        last_seat = dict(by_score=a, challenger=b, votes=votes, agreed=agreed, winner=winner, next=loser)
    rec = dict(converge_groups=groups, merged_into=merged_into, ranked=ranked, final=final, last_seat=last_seat,
               eligible=sum(d["eligible"] for d in debates.values()))
    save_json(run.p(name), rec)
    return rec


def stage_report(run: Run, ctx: str, entries: list, rejudge: dict, sel: dict) -> None:
    name = "10_final.json"
    if run.has(name):
        return
    by_id = {e["id"]: e for e in entries}
    final = sel["final"]
    deb = {c: load_json(run.p(f"08_finals/{c}.json")) for c in rejudge["finals"]}

    def block(c):
        d = deb[c]
        return (f"{c} | 재채점 평균 {rejudge['avg'][c]['total']} → 결선 {d['judge']['total']}\n"
                f"상황: {by_id[c]['situation']}\n원리: {by_id[c]['mechanism']}\n판별 관찰: {by_id[c]['observation']}\n"
                f"반론({d['opponent']['kind']}): {d['opponent']['objection']}\n답: {d['rebuttal']['reply']}\n"
                f"고친 첫 시도: {d['rebuttal']['revised_first_trial']}\n심사자가 남긴 변화: {d['judge']['changed_reason']}")

    nxt = sel["last_seat"]["next"] if sel["last_seat"] else None
    inst = (
        f"[역할] 절차 5단계의 보고 담당. 이번 실행의 최종 자리는 {run.cfg['final']}개이고 아래 순위와 점수는 확정이다. 바꾸지 말고 글만 쓴다. "
        "점수와 순위 숫자, ID는 표에 따로 들어가므로 글 안에 되풀이하지 않는다.\n"
        f"{ctx}\n[첫 행동 지침]\n{FIRST_ACTION.read_text(encoding='utf-8')}\n\n"
        "first_sentence에는 '가장 먼저 해볼 일'과 '무엇을 보면 계속하거나 바꿀지'를 한 문장으로 쓴다. rows에는 아래 최종 후보를 "
        "ID마다 한 행씩 쓴다(아이디어와 사용 장면, 기존 방식과 달라지는 점, 가장 강한 반론, 첫 시도와 계속·중단 기준). "
        "1위의 첫 시도는 first_unit(바로 만들거나 해볼 최소 단위), people_materials, duration, observe로 나눠 쓴다. "
        "최종 가치가 가장 큰 안과 오늘 먼저 시험할 안이 다르면 value_vs_today에 구분해 이유를 쓰고, 같으면 같다고 쓴다. "
        "why_last_beat_next에는 마지막 순위가 바로 다음 안을 이긴 이유를, biggest_change에는 토론으로 가장 크게 바뀐 판단을 쓴다.\n"
        f"rows는 정확히 {len(final)}행이고 ID는 이 순서다: {', '.join(final)}. '바로 다음 안'은 rows에 넣지 않는다.\n\n"
        "[최종 후보, 순위 순]\n" + "\n\n".join(block(c) for c in final)
        + (f"\n\n[바로 다음 안]\n{block(nxt)}\n마지막 자리 비교: {json.dumps(sel['last_seat']['votes'], ensure_ascii=False)}" if nxt else
           "\n\n[바로 다음 안] 없음(적격 후보가 최종 자리 수 이하)")
    )
    fake = lambda: FinalReport(
        first_sentence="[가짜] 첫 문장", rows=[FinalRow(id=c, idea_and_scene="[가짜]", difference="[가짜]",
                                                   strongest_objection="[가짜]", first_trial_and_criteria="[가짜]") for c in final],
        first_unit="[가짜]", people_materials="[가짜]", duration="[가짜]", observe="[가짜]", value_vs_today="[가짜]",
        why_last_beat_next="[가짜]", biggest_change="[가짜]")
    out = run.ask("report", "main", inst, FinalReport, fake, max_tokens=32000)
    ok = lambda o: [r.id for r in o.rows] and set(r.id for r in o.rows) == set(final) and len(o.rows) == len(final)
    if not ok(out):  # 행이 빠지거나 다른 ID가 섞이면 무엇이 틀렸는지 알려 주고 한 번 더 받는다
        got = ", ".join(r.id for r in out.rows) or "(없음)"
        out = run.ask("report", "main_retry", f"{inst}\n\n[다시] 앞선 답의 rows는 {got}뿐이었다. 위에 적은 ID 전부를 한 행씩 쓴다.",
                      FinalReport, fake, max_tokens=32000)
    if not ok(out):
        raise CallFailed("report: 최종 표의 ID가 확정된 최종 후보와 다름 (재시도 포함)")
    rows = {r.id: r.model_dump() for r in out.rows}
    rep = out.model_dump()
    rep["rows"] = [dict(rows[c], rank=i, score=deb[c]["judge"]["total"]) for i, c in enumerate(final, 1)]
    save_json(run.p(name), rep)
    md = [rep["first_sentence"], "",
          "| 순위·원장 ID | 아이디어와 사용 장면 | 기존 방식과 달라지는 점 | 가장 강한 반론 | 첫 시도와 계속·중단 기준 | 점수/100 |",
          "|---|---|---|---|---|---|"]
    esc = lambda t: t.replace("|", "\\|").replace("\n", " ")
    for r in rep["rows"]:
        md.append(f"| {r['rank']}·{r['id']} | {esc(r['idea_and_scene'])} | {esc(r['difference'])} | "
                  f"{esc(r['strongest_objection'])} | {esc(r['first_trial_and_criteria'])} | {r['score']} |")
    md += ["", "## 1위의 첫 시도", f"- 최소 단위: {rep['first_unit']}", f"- 필요한 사람·자료: {rep['people_materials']}",
           f"- 예상 소요: {rep['duration']}", f"- 관찰할 결과: {rep['observe']}", "",
           f"**최종 가치와 오늘의 시험:** {rep['value_vs_today']}", "",
           f"**마지막 순위가 다음 안을 이긴 이유:** {rep['why_last_beat_next']}", "",
           f"**토론으로 가장 크게 바뀐 판단:** {rep['biggest_change']}", ""]
    run.p("10_final.md").write_text("\n".join(md), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--scenario", default="D02-A")
    ap.add_argument("--scale", choices=list(SCALES), default="full")
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--max-usd", type=float, default=2.0, help="누적 비용이 이 값에 닿으면 새 호출을 멈춘다")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=20261219)
    ap.add_argument("--supplement-rounds", type=int, default=4, help="원장이 모자랄 때 보충하는 최대 횟수")
    ap.add_argument("--merge", choices=["sequential", "single"], default="sequential",
                    help="sequential: 묶음을 차례로 기존 후보와 대조. single: 초안 전체를 한 호출이 병합")
    ap.add_argument("--reuse-drafts-from", default="", help="같은 runs-dir의 다른 실행에서 기준·관점·첫 초안 묶음을 복사해 쓴다")
    ap.add_argument("--continue-from", default="",
                    help="같은 runs-dir의 다른 실행에서 기준·관점·초안 전부와 그 단계의 호출 기록을 복사해, 병합과 보충을 이어 간다")
    ap.add_argument("--continue-stage", choices=["merge", "score"], default="merge",
                    help="--continue-from과 함께 쓴다. merge: 병합과 보충을 이어 간다. score: 확정된 원장까지 가져와 채점부터 새로 부른다 (같은 원장의 반복 실행)")
    ap.add_argument("--supplement-oversample", default="1",
                    help="보충 회차별로 모자란 수의 몇 배를 쓸지. 쉼표로 나열하고 마지막 값을 이후 회차에 쓴다 (예: 1,3)")
    ap.add_argument("--supplement-min-rate", type=float, default=0.0,
                    help="보충 한 회차의 통과율이 이 값보다 낮으면 원장을 확정하지 않고 멈춘다")
    ap.add_argument("--require-full-ledger", action="store_true", help="보충을 다 돌고도 원장이 목표 수량에 못 미치면 멈춘다")
    ap.add_argument("--fake-dup-rate", type=float, default=0.05, help="--fake에서 병합 판정이 중복으로 나오는 비율 (시험용)")
    ap.add_argument("--key-file", default=str(DEFAULT_KEY_FILE))
    ap.add_argument("--runs-dir", default=str(Path(__file__).resolve().parent / "runs"))
    ap.add_argument("--no-fallback", action="store_true", help="Fable에서 거절 시 서버 측 대체 모델을 쓰지 않는다")
    ap.add_argument("--fake", action="store_true", help="API를 부르지 않고 가짜 응답으로 흐름만 시험한다")
    args = ap.parse_args()

    sc = next((s for d in load_json(SCENARIOS)["domains"] for s in d["scenarios"] if s["id"] == args.scenario), None)
    if sc is None or sc["mode"] != "A":
        sys.exit(f"모드 A 시나리오가 아니거나 없음: {args.scenario}")
    task = f"{sc['task']} 꼭 지킬 조건: {', '.join(sc['constraints'])}."

    run = Run(args)
    manifest = dict(scenario=args.scenario, task=task, scale=args.scale, config=run.cfg, model=args.model,
                    effort=args.effort, seed=args.seed, fake=args.fake, supplement_rounds=args.supplement_rounds, merge=args.merge,
                    reused_from=args.reuse_drafts_from, continued_from=args.continue_from,
                    continue_stage=args.continue_stage if args.continue_from else "",
                    supplement_oversample=args.supplement_oversample, supplement_min_rate=args.supplement_min_rate,
                    require_full_ledger=args.require_full_ledger,
                    discovery_sha256=hashlib.sha256(DISCOVERY.read_bytes()).hexdigest())
    if run.has("run.json"):
        old = load_json(run.p("run.json"))
        diff = [k for k in manifest if old.get(k) != manifest[k]]
        if diff:
            sys.exit(f"같은 run-id의 이전 실행과 설정이 다름: {diff}. 다른 --run-id를 쓴다.")
    else:
        if args.reuse_drafts_from:
            src = Path(args.runs_dir) / args.reuse_drafts_from
            old = load_json(src / "run.json")
            same = [k for k in ("scenario", "task", "scale", "model", "effort", "discovery_sha256") if old.get(k) != manifest[k]]
            if same:
                sys.exit(f"초안을 가져올 실행과 설정이 다름: {same}")
            for rel in ["00_criteria.json", "01_lenses.json"] + [f"02_drafts/batch_{b:02d}.json" for b in range(1, run.cfg["batches"] + 1)]:
                save_json(run.p(rel), load_json(src / rel))
        if args.continue_from:
            src = Path(args.runs_dir) / args.continue_from
            old = load_json(src / "run.json")
            same = [k for k in ("scenario", "task", "scale", "model", "effort", "discovery_sha256", "seed") if old.get(k) != manifest[k]]
            if same:
                sys.exit(f"이어받을 실행과 설정이 다름: {same}")
            # 같은 질문에는 저장된 답을 다시 쓰므로, 앞 단계의 호출 기록을 함께 가져오면 그 몫은 다시 과금되지 않는다
            for f in [src / "00_criteria.json", src / "01_lenses.json", *sorted((src / "02_drafts").glob("batch_*.json")),
                      *[c for c in sorted((src / "calls").glob("*.json"))
                        if c.name.split("__")[0] in ("criteria", "lenses", "drafts", "merge")]]:
                save_json(run.p(str(f.relative_to(src))), load_json(f))
            if args.continue_stage == "score":
                # 원장이 같으면 섞는 순서와 질문도 같다. 채점 이후의 호출 기록은 가져오지 않으므로 모두 새로 부른다
                for rel in ("03_merge.json", "04_ledger.json"):
                    save_json(run.p(rel), load_json(src / rel))
        save_json(run.p("run.json"), dict(manifest, started=time.strftime("%Y-%m-%dT%H:%M:%S%z")))

    try:
        crit = stage_criteria(run, task)
        ctx, w = context(task, crit), crit["weights"]
        drafts = stage_drafts(run, ctx)
        print(f"초안 {len(drafts)}개", flush=True)
        entries = stage_ledger(run, ctx, drafts)
        print(f"원장 {len(entries)}개 (목표 {run.cfg['ledger']})", flush=True)
        scores = stage_scores(run, ctx, entries, w)
        prelim = stage_prelim(run, ctx, entries, scores)
        print(f"예선 {len(prelim['top'])}+{len(prelim['rescue'])}개", flush=True)
        rejudge = stage_rejudge(run, ctx, entries, prelim, w)
        print(f"결선 {len(rejudge['finals'])}개", flush=True)
        sel = stage_selection(run, ctx, entries, rejudge, w)
        stage_report(run, ctx, entries, rejudge, sel)
        print(f"최종 {len(sel['final'])}개 (적격 {sel['eligible']}개)", flush=True)
    except LedgerShort as e:
        print(f"멈춤: {e}\n누적 호출 {run.calls}회, ${run.spent:.2f}. 조건을 바꿔 이어 가려면 새 --run-id에 "
              f"--continue-from {args.run_id}를 준다.", file=sys.stderr)
        sys.exit(2)
    except (CallFailed, BudgetExceeded) as e:
        print(f"멈춤: {e}\n누적 호출 {run.calls}회, ${run.spent:.2f}. 같은 명령으로 이어서 실행할 수 있다.", file=sys.stderr)
        sys.exit(2)
    print(f"끝. 호출 {run.calls}회, ${run.spent:.2f}. 검산: python tests/full_scale/verify_run.py {run.dir}")


if __name__ == "__main__":
    main()
