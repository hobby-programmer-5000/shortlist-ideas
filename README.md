# shortlist-ideas

아이디어를 넓게 발굴해 10개로 좁히거나, 이미 있는 후보 중 오늘 무엇을 먼저 확인할지 정하는 AI 에이전트 스킬이다. 특정 플랫폼에 의존하지 않으며 SKILL.md를 읽을 수 있는 모든 AI 에이전트와 독립 프롬프트 형태로 사용할 수 있다.

| 기여자 | 담당한 일 |
|---|---|
| <a href="https://github.com/hobby-programmer-5000"><img src="https://avatars.githubusercontent.com/u/350819703?v=4&s=64" width="32" height="32" alt="hobby-programmer-5000"></a> [hobby-programmer-5000](https://github.com/hobby-programmer-5000) | 프로젝트 소유자. 1,000개에서 10개를 추리는 목표를 제안했고, 여러 분야에서 시험하고 첫 행동을 따로 검증하도록 방향과 우선순위를 정했다. |
| <a href="https://github.com/codex"><img src="https://avatars.githubusercontent.com/u/267193182?v=4&s=64" width="32" height="32" alt="Codex"></a> [Codex](https://github.com/codex) | AI 공동 작성 도구. 프롬프트와 스킬을 작성하고, 에이전트 토론·비교 실험을 수행하고, 결과와 한계를 문서화했다. |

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

그림책·수학 수업·주민 합창에서 서로 다른 판본으로 전체 선발을 여섯 번 실행했다. 이후 첫 행동만 떼어 비교한 포장 실험에서는 같은 문구를 직접 입력했을 때와 스킬로 읽었을 때 모두 78개 모의 상황에서 허용된 결정을 골랐다. 이 수치는 첫 행동에 관한 것이며 실제 사용자 만족도는 별도의 관찰이 필요하다. [단계별 개발 기록](docs/development-phases.md) · [검증 수치와 자료 지문](docs/evidence.json)

범용화 과정에서 12개 분야(창작, 교육, 커뮤니티, 소프트웨어, 소규모 사업, 과학, 건강, 요리, 환경, 여행, 미디어, 개인 의사결정)에서 구조적 검증을 수행했다. [검증 시나리오](tests/scenarios.json)

이 프로젝트는 [MIT 라이선스](LICENSE.md)로 배포된다.
