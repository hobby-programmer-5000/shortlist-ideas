# shortlist-ideas

아이디어를 넓게 발굴해 10개로 좁히거나, 이미 있는 후보 중 오늘 무엇을 먼저 확인할지 정하는 AI 에이전트 스킬이다. 특정 플랫폼에 의존하지 않으며 SKILL.md를 읽을 수 있는 모든 AI 에이전트와 독립 프롬프트 형태로 사용할 수 있다.

| 기여자 | 담당한 일 |
|---|---|
| <a href="https://github.com/hobby-programmer-5000"><img src="https://avatars.githubusercontent.com/u/350819703?v=4&s=64" width="32" height="32" alt="hobby-programmer-5000"></a> [hobby-programmer-5000](https://github.com/hobby-programmer-5000) | 프로젝트 소유자. 1,000개에서 10개를 추리는 목표를 제안했고, 여러 분야에서 시험하고 첫 행동을 따로 검증하도록 방향과 우선순위를 정했다. 범용화 방향, 라이선스 결정(MIT), 테스트 범위 지시, 산출물 품질 검증을 주도했다. |
| <a href="https://github.com/codex"><img src="https://avatars.githubusercontent.com/u/267193182?v=4&s=64" width="32" height="32" alt="Codex"></a> [Codex](https://github.com/codex) | AI 공동 작성 도구 (초기 개발). 프롬프트와 스킬을 작성하고, 그림책·수학 수업·주민 합창에서 에이전트 토론·비교 실험 6회를 수행하고, 78개 모의 상황 허용성 테스트를 실행했다. |
| Claude Opus 4.6 | AI 공동 작성 도구 (범용화). 리서치(21개 출처 검증)→빌드(32개 구조 검증+12개 분야 시나리오 설계)→실행 테스트(모드 A 축소 실행, 모드 B 3개 분야, 독립 프롬프트)를 수행했다. DOI 오류(S1138741600006119→S1138741600005096)와 Pretotyping 연도(2009→2011)를 잡아 수정하고, r=.893의 저자(Muñoz Adánez)를 Cambridge Core에서 확인했다. |

## 두 가지 사용법

**새 후보가 필요할 때**

> 동네 책방의 한산한 평일 오후를 활용할 아이디어를 1,000개에서 10개로 추려줘. 무엇부터 시험하면 좋을지도 알려줘.

전체 절차는 유효 후보 1,000개를 모아 100개로 좁힌 뒤, 24개에 대한 반론과 재평가를 거쳐 최종 10개와 첫 시도를 제시한다. 요청에 수량이 있으면 그 수량을 우선한다. [발굴과 선별](references/discovery.md)

**이미 후보가 있을 때**

> 후보는 예약제와 현장 접수야. 오늘 20분 안에 무엇을 확인하면 둘 중 하나를 고를 수 있을까?

첫 확인 하나와 결과에 따라 취할 행동을 고른다. 첫 결과만으로 결정하기 어려울 때에는 남은 시간 안에서 다음 확인을 한 번 더 할 수 있다. [첫 행동 지침](references/first-action.md)

## 설치

### SKILL.md 기반 AI 에이전트 (Claude Code, Codex, Cline 등)

에이전트의 스킬 폴더에 복제한다. 경로는 에이전트마다 다르다.

```sh
# Claude Code
gh repo clone hobby-programmer-5000/shortlist-ideas "$HOME/.claude/skills/shortlist-ideas"

# Codex
gh repo clone hobby-programmer-5000/shortlist-ideas "$HOME/.agents/skills/shortlist-ideas"

# 그 밖의 에이전트 — 에이전트가 스킬을 읽는 폴더에 복제
gh repo clone hobby-programmer-5000/shortlist-ideas "<에이전트 스킬 경로>/shortlist-ideas"
```

설치 후 에이전트에 위 예시처럼 요청하면 SKILL.md를 읽어 실행한다.

### 독립 프롬프트로 사용하기

SKILL.md를 읽을 수 없는 환경(GPT, Gemini, 일반 채팅 등)에서는 `references/discovery.md`와 `references/first-action.md`의 내용을 시스템 프롬프트나 대화 앞부분에 직접 붙여넣어 사용한다. 두 파일은 외부 파일을 참조하지 않으므로 단독으로 동작한다.

1. `references/discovery.md` 전체를 복사해 시스템 프롬프트에 붙인다.
2. 첫 행동 선택도 원하면 `references/first-action.md`도 같이 붙인다.
3. 평소처럼 아이디어 발굴을 요청한다.

### 프로젝트별 스킬로 사용하기

특정 프로젝트에서만 사용하려면 프로젝트의 `.claude/skills/` 또는 에이전트가 프로젝트 스킬을 읽는 위치에 복제한다.

## 방법론 근거

이 스킬의 발굴-선별 과정은 발산-수렴(divergent-convergent) 사고 모델에 기반한다.

- **발산 단계** — Guilford(1950s)의 발산적 사고(유창성, 유연성, 독창성, 정교성). 양적 생성이 질적 아이디어와 양의 상관을 보인다는 연구 결과(Muñoz Adánez, 2005, r=.893)에 근거해 대규모 초안을 먼저 모은다.
- **수렴 단계** — Design Council(2005)의 Double Diamond(Discover→Define→Develop→Deliver). 독립 재채점, 반론-옹호 토론, 블라인드 비교로 편향을 줄인다.
- **첫 행동 선택** — Assumption Mapping(David Bland), RAT(Rik Higham), 프리토타이핑(Alberto Savoia, 2011)에 근거해 가장 위험한 가정을 가장 작은 비용으로 먼저 검증한다.

## 개발과 검증

### 초기 개발 (Codex)

그림책·수학 수업·주민 합창에서 서로 다른 판본으로 전체 선발을 여섯 번 실행했다. 이후 첫 행동만 떼어 비교한 포장 실험에서는 같은 문구를 직접 입력했을 때와 스킬로 읽었을 때 모두 78개 모의 상황에서 허용된 결정을 골랐다. 이 수치는 첫 행동에 관한 것이며 실제 사용자 만족도는 별도의 관찰이 필요하다. [단계별 개발 기록](docs/development-phases.md) · [검증 수치와 자료 지문](docs/evidence.json)

### 범용화 (Claude Code)

Codex 전용이던 스킬을 모든 AI 에이전트에서 사용할 수 있도록 고도화했다. 리서치와 빌드 단계를 거쳤다.

**리서치 단계** — 5개 연구 질문(플랫폼 의존성, 아이디어 선별 프레임워크, 첫 행동 프레임워크, 검증 분야 설계, 플랫폼별 스킬 포맷)에 대해 21개 출처를 수집·검증하고, 12개 수용 기준(AC-1~AC-12)을 도출했다. [출처 레저](loop/01-research/evidence_ledger.json) · [리서치 보고서](loop/01-research/brief.md) · [수용 기준](loop/01-research/spec.md)

**빌드 단계** — 수용 기준을 하나씩 구현하고 32개 구조적 검증 항목을 모두 통과시켰다. 12개 분야(창작, 교육, 커뮤니티, 소프트웨어, 소규모 사업, 과학, 건강, 요리, 환경, 여행, 미디어, 개인 의사결정)에서 모드 A 12개 + 모드 B 12개 = 24개 검증 시나리오를 설계했다. [검증 시나리오](tests/scenarios.json) · [빌드 검증 보고서](loop/02-build/verification.md)

**실행 테스트** — 구조적 검증만으로는 "실제로 돌아가는지" 증명이 안 되므로 LLM을 붙여 실제로 실행했다.

| 테스트 | 시나리오 | 결과 | 상세 |
|---|---|---|---|
| 모드 A 축소 실행 (50→5) | D02-A 교육·수업 (분수 덧셈) | PASS — 5단계 파이프라인 전체 완수 | [결과](tests/mode_a_test_result.md) |
| 모드 B 실제 실행 (3개 분야) | D01-B 창작, D05-B 사업, D12-B 개인 | PASS 3/3 — 6개 판정 기준 전부 충족 | [결과](tests/mode_b_test_result.md) |
| 독립 프롬프트 실행 | D08-A 요리·식단 | PASS — 외부 파일 참조 0건, 단독 완수 | [결과](tests/standalone_prompt_test_result.md) |
| 모드 A 전체 규모 실행 (1,000→10, Claude API) | D02-A 교육·수업 (분수 덧셈) | 완주 — 원장 1,000개, 검산 32항목 전부 통과. 초안 2,325개를 쓰고 보충을 2회 돌림 | [결과](tests/full_scale_test_result.md) |
| 규모 간 블라인드 비교 (50→5 대 1,000→10) | D02-A 교육·수업 (분수 덧셈) | 상위 5개 평균 63.9 대 69.7, 심사자 3명 모두 같은 방향. 표본 1회 | [결과](tests/full_scale_test_result.md) |

**품질 검증** — 모든 산출물에 사실 확인·출처 대조·개인정보 점검을 적용했다. 이 과정에서 다음 오류를 잡아 수정했다.

- r=.893 양-질 상관의 DOI가 다른 논문(면역화학)으로 연결되는 것을 발견. 올바른 DOI(`10.1017/S1138741600005096`)와 단독 저자(Alfredo Muñoz Adánez)를 Cambridge Core에서 확인
- 프리토타이핑(Pretotyping) 출판 연도 2009→2011로 수정

### 남은 한계

- Codex 환경 실행 테스트는 구독 없이 수행 불가. 기존 78/78 허용성이 프롬프트 변경 없이 유지되는 것이 근거
- 모드 A 전체 규모는 호출 하나를 에이전트 한 명으로 쓰고 원장을 파일에 두는 하네스(tests/full_scale/)에서만 확인. 한 대화 안에서 1,000개를 다루는 경우는 시험하지 않음
- 시험한 과제(D02-A)에서 원장 1,000개를 채우는 데 Fable 5.2로 초안 2,325개를 썼음(판정한 2,150개 중 1,003개 통과). Haiku 5.5는 초안 2,175개에서 582개. 중복 판정을 각 모델이 했으므로 두 수는 직접 비교할 수 없음
- 1,000→10이 50→5보다 나은지는 과제 하나, 실행 한 번씩의 블라인드 비교뿐. 전체 규모가 매긴 순위는 블라인드 채점과 어긋났음(1위로 뽑은 안이 15개 중 10번째)
- 원장을 733개에서 1,000개로 늘려 채점부터 다시 돌리자 최종 10개 중 4개만 그대로였음(2개는 다른 최종 후보에 합쳐짐). 더한 267개 중 결선에 든 것은 없음. 최종 목록이 실행마다 얼마나 흔들리는지는 따로 재지 않았고, 위 블라인드 비교는 733개 실행으로 한 것임

## 라이선스

이 프로젝트는 [MIT 라이선스](LICENSE.md)로 배포된다.
