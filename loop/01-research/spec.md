# shortlist-ideas 범용화 수용 기준

loop-engineering Stage 2 빌드 사양 · 2026-12-17

---

## 범위

기존 shortlist-ideas 스킬(Codex 전용)을 모든 AI 에이전트 플랫폼에서 사용 가능한 범용 스킬로 고도화한다. 핵심 방법론(1,000→10 선별 + 첫 행동 선택)은 유지하되, 플랫폼 종속 요소를 제거하고, 12개 분야에서 검증한다.

---

## 수용 기준

### AC-1: SKILL.md 범용 호환성
**ENTAILED** (S11, S12, S14)

SKILL.md의 YAML 프론트매터(name, description)는 현행 형식을 유지한다. description에 Codex 전용 용어(`$shortlist-ideas`, "Codex 대화")를 포함하지 않는다. 플랫폼 전용 확장(openai.yaml, context: fork 등)을 추가하지 않는다.

**테스트**: SKILL.md를 파싱해 프론트매터에 "codex", "$shortlist" 문자열이 없음을 확인.

### AC-2: 핵심 방법론 보존
**ENTAILED** (S19)

references/discovery.md의 5단계 절차(목표 정의 → 1,000개 발산 → 100→24 수렴 → 결선 토론 → 최종 10개)와 references/first-action.md의 첫 행동 선택 로직을 의미적으로 보존한다. 기존 검증 수치(6,000개 후보, 1,200건 재심사, 78/78 허용 행동)의 근거가 되는 절차를 제거하거나 약화하지 않는다.

**테스트**: 기존 discovery.md와 새 버전의 diff에서 5단계 각각의 핵심 지시가 존재하는지 확인. first-action.md의 "첫 확인 하나 → 결과별 분기 → 조건부 두 번째 확인" 구조가 유지되는지 확인.

### AC-3: 플랫폼 종속 호출 구문 제거
**ENTAILED** (S11, S12, S13)

README.md, SKILL.md, references/ 파일에서 특정 플랫폼의 호출 구문(`$shortlist-ideas`, `/shortlist-ideas`)을 사용 예시 맥락 밖에서 하드코딩하지 않는다. 사용 예시에서는 여러 플랫폼의 호출 방법을 병렬로 보여준다.

**테스트**: `grep -rn '\$shortlist-ideas' --include='*.md'`로 사용 예시 블록 밖의 하드코딩 호출을 검출. README에 2개 이상 플랫폼의 호출 예시가 있는지 확인.

### AC-4: 멀티 플랫폼 설치 안내
**ENTAILED** (S11, S14)

README.md에 최소 3개 플랫폼(Claude Code, Codex CLI, 일반/기타)의 설치 경로와 방법을 안내한다. SKILL.md를 읽을 수 없는 환경을 위한 독립 프롬프트 사용법도 포함한다.

**테스트**: README.md에 `.claude/skills/`, `.agents/skills/`, 독립 프롬프트 사용법이 각각 존재하는지 확인.

### AC-5: 발산-수렴 근거 주석
**PARTIALLY_SUPPORTED** (S01, S02, S05, S06, S07)

discovery.md에 발산-수렴 사고 모델의 학술적 근거를 간결한 주석으로 추가한다. 양-질 관계에 대한 혼재된 증거(S05 지지, S06 회의)를 솔직히 언급한다. 주석은 사용자가 아닌 에이전트가 읽는 맥락 정보이므로 절차 본문과 분리한다.

**가정**: 양-질 관계의 최적 발산 규모는 미확정. 현재 스킬이 사용자 지정을 허용하므로 1,000이라는 기본값을 유지해도 무방하다.

**테스트**: discovery.md에 Guilford, Double Diamond, 양-질 관계 중 2개 이상을 언급하는 주석 블록이 있는지 확인.

### AC-6: 첫 행동 근거 주석
**ENTAILED** (S08, S09, S10)

first-action.md에 가정 매핑, RAT(Riskiest Assumption Test), 프리토타이핑과의 관계를 간결한 주석으로 추가한다.

**테스트**: first-action.md에 "가정 매핑" 또는 "assumption mapping", "RAT" 또는 "Riskiest Assumption" 중 1개 이상을 언급하는 주석이 있는지 확인.

### AC-7: 12개 분야 검증 시나리오
**ENTAILED** (S03, S17, S18, S19)

12개 분야 각각에 대해 모드 A(발굴·선별)와 모드 B(첫 행동) 시나리오를 1개 이상 정의한다. 시나리오에는 과제 설명, 제약 조건, 기대하는 결과 유형, 검증 기준을 포함한다.

**테스트**: 테스트 시나리오 파일에 12개 이상 분야가 있고, 각 분야에 모드 A·B 시나리오가 있는지 확인. 총 시나리오 수 ≥ 24개.

### AC-8: 모드 B 허용성 검증
**ENTAILED** (S19)

12개 분야의 모드 B 시나리오에서 선택된 첫 행동이 허용 범위 내인지 검증한다. 기존 성과(78/78)와 비교할 수 있는 형식으로 결과를 기록한다.

**테스트**: 모드 B 검증 결과에서 허용 행동 비율이 ≥ 90%(12개 분야 × 2개 시나리오 = 24건 중 22건 이상).

### AC-9: 모드 A 다양성 검증
**PARTIALLY_SUPPORTED** (S03, S16)

4개 이상 분야에서 모드 A 전체 절차(최소 100→10 축소판)를 실행한다. 최종 10개의 다양성(서로 다른 접근 방식의 수)을 평가한다.

**가정**: 1,000개 전체 발산은 비용이 크므로 축소판(100→10)으로 절차적 건전성을 검증한다. 전체 규모 검증은 별도 작업으로 남긴다.

**테스트**: 4개 분야에서 100→10 축소 실행 결과가 있고, 최종 10개 중 "접근 방식이 실질적으로 다른" 항목이 5개 이상인지 평가.

### AC-10: 독립 프롬프트 모드 호환성
**ENTAILED** (S12, S14)

references/ 내용을 SKILL.md 없이 단독 프롬프트로 사용할 수 있다. 외부 파일 참조(`[링크](file.md)` 형태의 상대 경로)가 없거나, 있어도 같은 프롬프트 내에서 해결된다.

**테스트**: discovery.md와 first-action.md를 연결한 단일 텍스트가 자기완결적인지 확인. 미해결 상대 경로 링크가 0개.

### AC-11: 라이선스 검토
**ENTAILED** (S19)

범용화에 따른 라이선스 변경 여부를 사용자에게 질문한다. 현재는 "All rights reserved"이므로 범용 배포를 위해서는 라이선스 변경이 필요할 수 있다.

**테스트**: 라이선스 변경 여부를 사용자에게 확인한 기록이 있고, 결정에 따라 LICENSE.md가 갱신(또는 유지)되었음.

### AC-12: README 업데이트
**ENTAILED** (S11, S12, S14)

README.md가 범용 스킬로서의 소개, 멀티 플랫폼 설치, 사용 예시(2개 이상 플랫폼), 검증 결과 요약을 포함한다.

**테스트**: README에 "설치" 섹션(3개 플랫폼), "사용법" 섹션(2개 플랫폼 예시), "검증" 섹션이 있는지 확인.

---

## 성능 목표

이 스킬은 프롬프트 기반이므로 코드 성능 최적화 대상이 아니다. Stage 3(perf)는 건너뛴다.

---

## 근거 요약

| AC | 근거 출처 | 엔테일먼트 |
|---|---|---|
| AC-1 | S11, S12, S14 | ENTAILED |
| AC-2 | S19 | ENTAILED |
| AC-3 | S11, S12, S13 | ENTAILED |
| AC-4 | S11, S14 | ENTAILED |
| AC-5 | S01, S02, S05, S06, S07 | PARTIALLY_SUPPORTED |
| AC-6 | S08, S09, S10 | ENTAILED |
| AC-7 | S03, S17, S18, S19 | ENTAILED |
| AC-8 | S19 | ENTAILED |
| AC-9 | S03, S16 | PARTIALLY_SUPPORTED |
| AC-10 | S12, S14 | ENTAILED |
| AC-11 | S19 | ENTAILED |
| AC-12 | S11, S12, S14 | ENTAILED |
