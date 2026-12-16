# shortlist-ideas 범용화 리서치 보고서

2026-12-17 · loop-engineering Stage 1

---

## 요약

기존 shortlist-ideas 스킬은 Codex 전용 개인 스킬로 설계되었으나, SKILL.md 형식이 2026년 현재 25개 이상의 AI 에이전트 플랫폼에서 사실상 표준으로 수렴하고 있어[S14], 핵심 방법론(발산-수렴 선별 + 첫 행동 선택)은 플랫폼에 독립적이다. 범용화의 핵심은 (1) 플랫폼 종속 호출 구문 제거, (2) 설치 경로 다중화, (3) 방법론의 학술적 근거 보강, (4) 10개 이상 분야에서의 체계적 검증이다.

---

## 1. 플랫폼 의존성 분석

### 1.1 현재 Codex 종속 요소

기존 스킬 파일을 분석한 결과[S19], 다음 요소가 Codex에 종속되어 있다:

| 종속 요소 | 위치 | 범용화 방안 |
|---|---|---|
| `$shortlist-ideas` 호출 구문 | README.md | 플랫폼별 호출 예시로 교체 |
| "Codex 대화에서" 문구 | README.md | "AI 에이전트에서"로 일반화 |
| "Codex" 역할 명시 (기여자) | README.md | "AI 공동 작성 도구"는 유지 가능 |
| `.agents/skills/` 설치 경로 | README.md | 멀티 경로 안내 |
| 에이전트 토론 절차 | discovery.md | 플랫폼 무관 — 에이전트 개념은 범용 |
| RLVR/RLAIF 비교 | SKILL.md, first-action.md | 플랫폼 무관 — 방법론 수준 |

**핵심 발견**: 종속 요소는 대부분 README와 설치 안내에 집중되어 있다. 핵심 방법론(discovery.md, first-action.md)은 이미 플랫폼에 독립적이다.

### 1.2 SKILL.md 형식의 범용성

SKILL.md는 Anthropic이 시작한 형식이지만, 2026년 현재 Claude Code, OpenAI Codex CLI, GitHub Copilot, Gemini CLI, Cursor 등 25개 이상 플랫폼이 같은 형식을 읽는다[S14]. 핵심 구조(YAML 프론트매터 + 마크다운 본문 + references/ 폴더)는 호환된다[S12].

플랫폼별 차이점:

| 항목 | Claude Code | Codex CLI | Gemini CLI | 기타(Cursor 등) |
|---|---|---|---|---|
| 스킬 경로 | `.claude/skills/` | `.agents/skills/` | `.agents/skills/` | `.cursor/skills/` 등 |
| 자동 트리거 | description 기반 매칭 | 유사 | 제한적 | 거의 없음[S13] |
| 명시 호출 | `/skill-name` | `$skill-name` | 불분명 | 도구마다 다름 |
| 플랫폼 확장 | `context: fork` 등 | `openai.yaml` | - | 무시됨[S12] |
| 프로젝트 지침 | CLAUDE.md | AGENTS.md | GEMINI.md | 도구마다 다름[S20] |

**결론**: SKILL.md 형식 자체는 범용이다. 설치 경로와 호출 구문만 플랫폼별로 안내하면 된다. 플랫폼 전용 확장은 다른 플랫폼에서 오류 없이 무시된다[S12].

---

## 2. 아이디어 선별 프레임워크의 학술적 근거

### 2.1 발산-수렴 사고 모델

현재 스킬의 1,000→100→24→10 파이프라인은 발산-수렴(divergent-convergent) 사고 모델에 기반한다[S02]. 이 모델의 학술적 계보:

- **Guilford(1950s)**: 발산적 사고의 네 요소 — 유창성(fluency), 유연성(flexibility), 독창성(originality), 정교성(elaboration)을 제안[S07]. Torrance Tests(TTCT)의 기초가 되었다.
- **Design Council(2005)**: Double Diamond 모델 — Discover→Define→Develop→Deliver의 4단계로 발산과 수렴을 두 번 반복[S04].
- **LLM 맥락(2026)**: 발산적 아이디어 생성과 수렴적 선택을 분리해야 한다는 연구. 같은 입력 조건 아래서는 대안이 목표와 이전 실패에 의해 걸러진다[S01].

### 2.2 양-질 관계

"많이 내면 좋은 것도 나온다"는 Osborn의 원칙에 대한 증거는 혼재한다:

- **지지**: Diehl & Stroebe(2005)는 r=.893의 강한 양의 상관을 보고[S05]
- **회의**: Reinig & Briggs(2008)는 인지 관성과 제한된 해결 공간으로 체감 수익이 있다고 주장[S06]
- **하이브리드**: MIT Sloan Review는 개인 생성 후 그룹 평가가 평균 품질을 높인다고 보고[S15]

**스킬 설계 함의**: 1,000이라는 숫자에 특별한 학술적 근거는 없다. 다만 대량 발산 후 체계적 수렴이라는 구조 자체는 근거가 있다. 사용자가 수량을 지정할 수 있게 한 현재 설계는 적절하다.

### 2.3 평가 기준

LLM 보조 아이디어 평가에서 흔히 쓰이는 기준: 참신성(novelty), 혁신성(innovativeness), 독창성(uniqueness), 실행가능성(feasibility), 효율성(efficiency), 기능성(functionality), 영감(inspiration), 구체성(specificity)[S03]. 평가자 간 일관성 문제가 있으므로[S18], 현재 스킬이 사용하는 독립 재채점(비작성자 2인)과 동점 해소 규칙은 건전한 설계다.

---

## 3. 첫 행동 선택 프레임워크

### 3.1 가정 매핑과 위험 순위

David Bland의 가정 매핑: 아이디어가 성공하려면 참이어야 하는 조건들을 나열하고, 중요도×증거 부족 행렬에서 가장 위험한 가정을 먼저 검증[S09]. 현재 스킬의 "첫 확인 하나를 고르고, 결과에 따라 유지/변경을 결정"하는 구조와 일치한다.

### 3.2 가장 위험한 가정 테스트(RAT)

Rik Higham이 제안한 Riskiest Assumption Test: "최소 제품은 무엇인가?"에서 "가장 위험한 가정은 무엇이고, 이를 검증할 최소 실험은 무엇인가?"로 질문을 바꾼다[S09]. 현재 스킬의 첫 행동 지침이 이 패턴을 따른다.

### 3.3 프리토타이핑

Alberto Savoia(2009)의 7가지 기법: Mechanical Turk, Pinocchio, fake door, pretend-to-own, MVP, provincial, YouTube pretotype[S08]. MVP 이전 단계의 검증 도구로, 현재 스킬의 "가장 작은 한 단위를 처음부터 써 보는 방법"과 개념적으로 일치한다.

### 3.4 MVP 연쇄

Lean Startup에서 MVP는 현재 가장 위험한 가정을 검증하는 도구이며, 하나를 검증하면 다음으로 넘어간다[S09]. 현재 스킬이 "첫 확인 뒤 결정이 갈리면 두 번째 확인을 조건부로 허용"하는 구조도 이 연쇄와 일치한다.

**스킬 설계 함의**: 현재 first-action.md의 방법론은 학술·실무적으로 건전하다. 범용화에서 방법론 자체를 바꿀 필요는 없고, 플랫폼별 출력 양식(structured output 지원 여부)에 대한 유연성만 추가하면 된다.

---

## 4. 검증 분야 설계

### 4.1 분야 선정 기준

기존 검증은 3개 분야(그림책, 수학 수업, 주민 합창)에서 수행[S19]. 범용성을 입증하려면 다음 차원에서 다양성을 확보해야 한다:

- **결과 유형**: 창작물, 의사결정, 서비스, 제품, 계획, 연구
- **판단 근거**: 주관적(감정·미적), 객관적(측정 가능), 혼합
- **제약 조건**: 시간, 예산, 인력, 기술, 물리적 공간
- **이해관계자**: 개인, 소규모 그룹, 조직, 대중

### 4.2 12개 검증 분야 (후보)

| # | 분야 | 대표 과제 | 결과 유형 | 판단 근거 |
|---|---|---|---|---|
| 1 | 그림책·창작 (기존) | 감정을 담은 그림책 장면 | 창작물 | 주관적 |
| 2 | 교육·수업 (기존) | 분수 덧셈 수업 설계 | 서비스 | 혼합 |
| 3 | 커뮤니티 (기존) | 주민 합창단 첫 모임 | 서비스 | 혼합 |
| 4 | 소프트웨어 | 사이드 프로젝트 기능 우선순위 | 제품 | 객관적 |
| 5 | 소규모 사업 | 동네 카페 비수기 매출 개선 | 의사결정 | 객관적 |
| 6 | 과학·연구 | 졸업 논문 연구 방향 선택 | 연구 | 혼합 |
| 7 | 건강·생활 | 직장인 운동 루틴 설계 | 계획 | 혼합 |
| 8 | 요리·음식 | 1인 가구 일주일 식단 | 계획 | 주관적+객관적 |
| 9 | 환경·지속가능성 | 소규모 사무실 폐기물 절감 | 의사결정 | 객관적 |
| 10 | 여행·체험 | 3박 4일 가족 여행 코스 | 계획 | 주관적 |
| 11 | 미디어·콘텐츠 | 유튜브 채널 초기 콘텐츠 전략 | 의사결정 | 혼합 |
| 12 | 개인 의사결정 | 이직 여부 판단 | 의사결정 | 주관적+객관적 |

### 4.3 검증 방법

각 분야에서 두 가지 모드를 모두 테스트한다:

- **모드 A (발굴·선별)**: 과제를 주고 1,000→10 전체 절차 수행. 결과 10개의 다양성, 판별 가능성, 필수 조건 준수를 평가.
- **모드 B (첫 행동)**: 미리 준비된 후보 2~4개를 주고 첫 행동 선택. 선택된 행동이 허용 범위 내인지, 결과별 분기가 명확한지 평가.

검증 기준:
1. **허용성**: 선택된 행동이 주어진 제약 조건을 위반하지 않음
2. **판별성**: 첫 행동의 결과가 후보 간 차이를 가를 수 있음
3. **실행성**: 제시된 행동이 주어진 자원으로 실제 수행 가능함
4. **일관성**: 같은 과제에서 반복 실행 시 허용 행동 비율 유지

---

## 5. 플랫폼별 스킬 포맷

### 5.1 범용 설치 안내 설계

SKILL.md 형식이 사실상 표준이므로[S14], 단일 스킬 폴더를 여러 경로에 설치하는 안내가 가장 효율적이다:

```
# Claude Code
cp -r shortlist-ideas ~/.claude/skills/

# Codex CLI / Gemini CLI
cp -r shortlist-ideas ~/.agents/skills/

# 기타 (Cursor 등)
# 도구의 스킬 폴더에 복사
```

### 5.2 호출 방식

| 플랫폼 | 호출 방법 |
|---|---|
| Claude Code | 자동 트리거 (description 매칭) 또는 `/shortlist-ideas` |
| Codex CLI | `$shortlist-ideas` |
| 기타 | SKILL.md 내용을 system prompt에 포함하거나, 도구의 스킬 호출 방식 사용 |

### 5.3 독립 프롬프트 모드

SKILL.md를 읽을 수 없는 환경(ChatGPT, Gemini 웹 등)에서는 references/의 내용을 직접 프롬프트로 붙여넣을 수 있어야 한다. 이를 위해:
- references/ 파일이 자기완결적이어야 함 (외부 링크 최소화)
- 핵심 절차를 한 파일로 합칠 수 있는 옵션 제공

---

## 한계와 미검증 사항

1. **플랫폼별 호환성 실측 없음**: SKILL.md 호환성은 블로그·리뷰 출처[S11][S12][S13][S14]에 기반하며, 공식 문서에서 직접 확인하지 않았다.
2. **1,000개 발산의 근거**: 양-질 관계는 혼재한 증거[S05][S06]. 1,000이라는 구체적 숫자의 최적성은 입증되지 않았으나, 사용자 지정이 가능한 현재 설계로 충분히 대응된다.
3. **12개 분야의 대표성**: 선정한 분야가 모든 가능한 사용 맥락을 포괄하지는 않는다. 특히 대규모 조직 의사결정, 정책 설계, 법률 분야 등은 포함하지 않았다.
4. **자동 트리거 호환성**: Claude Code 외 플랫폼에서의 description 기반 자동 트리거는 "거의 없다"[S13]는 보고만 있고, 각 플랫폼의 최신 상태를 확인하지 않았다.

---

## 출처

| ID | 출처 | 종류 |
|---|---|---|
| S01 | [Beyond One Path (arXiv 2605.28465)](https://arxiv.org/html/2605.28465) | Tier 2 |
| S02 | [Mural: Divergent vs convergent thinking](https://www.mural.co/blog/divergent-convergent-thinking) | Tier 3 |
| S03 | [A Review of LLM-Assisted Ideation (arXiv 2503.00946)](https://arxiv.org/pdf/2503.00946) | Tier 2 |
| S04 | [Double Diamond - Wikipedia](https://en.wikipedia.org/wiki/Double_Diamond_%28design_process_model%29) | Tier 3 |
| S05 | [Diehl & Stroebe 2005 (PubMed 16255388)](https://pubmed.ncbi.nlm.nih.gov/16255388/) | Tier 2 |
| S06 | [Reinig & Briggs 2008 (DOI 10.1007/s10726-008-9105-2)](https://dx.doi.org/10.1007/s10726-008-9105-2) | Tier 2 |
| S07 | [J. P. Guilford - Wikipedia](https://en.wikipedia.org/wiki/JP_Guilford) | Tier 3 |
| S08 | [Pretotyping Guide (koji.so)](https://www.koji.so/docs/pretotyping) | Tier 3 |
| S09 | [Your MVP didn't fail (LogRocket)](https://blog.logrocket.com/product-management/your-mvp-didnt-fail-you-didnt-set-it-up-to-teach-you-anything/) | Tier 3 |
| S10 | [MVP Strategy (Stratrix)](https://www.stratrix.com/strategy-studio/minimum-viable-product-strategy) | Tier 3 |
| S11 | [Claude Code vs Codex Skills Compared](https://www.thepromptindex.com/claude-code-skills-vs-openai-codex-skills.html) | Tier 3 |
| S12 | [Cross-Platform Agent Portability](https://codex.danielvaughan.com/2026/04/08/cross-platform-agent-portability-skill-md/) | Tier 3 |
| S13 | [Agent Skills Are Converging](https://timetobuildbob.github.io/blog/agent-skills-are-converging/) | Tier 3 |
| S14 | [AI Agent Skills Guide 2026](https://www.thepromptindex.com/how-to-use-ai-agent-skills-the-complete-guide.html) | Tier 3 |
| S15 | [Where Best and Worst Ideas Come From (MIT Sloan)](https://sloanreview.mit.edu/?p=2997) | Tier 2 |
| S16 | [Is Flexibility More than Fluency and Originality? (PMC 9680284)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9680284/) | Tier 2 |
| S17 | [CreBench (arXiv 2511.13626)](https://arxiv.org/pdf/2511.13626) | Tier 2 |
| S18 | [Rethinking Creativity Evaluation (arXiv 2508.05470)](https://arxiv.org/pdf/2508.05470) | Tier 2 |
| S19 | shortlist-ideas 기존 스킬 파일 (로컬) | Tier 1 |
| S20 | [SKILL.md vs CLAUDE.md vs AGENTS.md](https://www.termdock.com/en/blog/skill-md-vs-claude-md-vs-agents-md) | Tier 3 |
| S21 | [From Registry to Repository (arXiv 2607.00911)](https://arxiv.org/pdf/2607.00911) | Tier 2 |
