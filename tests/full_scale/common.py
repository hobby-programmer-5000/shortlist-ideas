"""run_full.py와 verify_run.py가 함께 쓰는 상수와 계산."""
import json
from pathlib import Path

# 심사표 다섯 항목 (references/discovery.md 3단계의 기본 배점)
ITEMS = ["contribution", "evidence", "discriminate", "feasible", "added"]
ITEM_KO = {
    "contribution": "내가 원하는 결과에 기여",
    "evidence": "현재 상황·의도에 맞는 근거",
    "discriminate": "차이를 판별할 방법",
    "feasible": "제약 안에서 실행 가능",
    "added": "기존 방식에 더하는 가치",
}
DEFAULT_WEIGHTS = {"contribution": 30, "evidence": 25, "discriminate": 20, "feasible": 15, "added": 10}

# full = 절차의 기본 규모, reduced = 기존 축소 실행(50→20→10→5)과 같은 규모
SCALES = {
    "full": dict(batches=40, per_batch=25, ledger=1000, top=80, rescue=20, finals=24, final=10,
                 score_chunk=40, judge_chunk=25),
    "reduced": dict(batches=5, per_batch=10, ledger=50, top=16, rescue=4, finals=10, final=5,
                    score_chunk=25, judge_chunk=10),
}


def total(items: dict, weights: dict) -> float:
    """항목 점수(0~5) ÷ 5 × 배점의 합."""
    return round(sum(items[k] / 5 * weights[k] for k in ITEMS), 2)


def rank_key(cid: str, s: dict):
    """총점 → 목표 기여 → 판별 가능성 → 실행 가능(첫 시도 비용의 대용) → ID 순."""
    return (-s["total"], -s["contribution"], -s["discriminate"], -s["feasible"], cid)


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
