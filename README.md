# shortlist-ideas

아이디어를 넓게 발굴해 10개로 좁히거나, 이미 있는 후보 중 오늘 무엇을 먼저 확인할지 정하는 개인용 Codex 스킬이다.

| 기여자 | 담당한 일 |
|---|---|
| <a href="https://github.com/hobby-programmer-5000"><img src="https://avatars.githubusercontent.com/u/350819703?v=4&s=64" width="32" height="32" alt="hobby-programmer-5000"></a> [hobby-programmer-5000](https://github.com/hobby-programmer-5000) | 프로젝트 소유자. 1,000개에서 10개를 추리는 목표를 제안했고, 여러 분야에서 시험하고 첫 행동을 따로 검증하도록 방향과 우선순위를 정했다. |
| <a href="https://github.com/codex"><img src="https://avatars.githubusercontent.com/u/267193182?v=4&s=64" width="32" height="32" alt="Codex"></a> [Codex](https://github.com/codex) | AI 공동 작성 도구. 프롬프트와 스킬을 작성하고, 에이전트 토론·비교 실험을 수행하고, 결과와 한계를 문서화했다. |

## 두 가지 사용법

**새 후보가 필요할 때**

> `$shortlist-ideas 동네 책방의 한산한 평일 오후를 활용할 아이디어를 1,000개에서 10개로 추려줘. 무엇부터 시험하면 좋을지도 알려줘.`

전체 절차는 유효 후보 1,000개를 모아 100개로 좁힌 뒤, 24개에 대한 반론과 재평가를 거쳐 최종 10개와 첫 시도를 제시한다. 요청에 수량이 있으면 그 수량을 우선한다. [발굴과 선별](references/discovery.md)

**이미 후보가 있을 때**

> `$shortlist-ideas 후보는 예약제와 현장 접수야. 오늘 20분 안에 무엇을 확인하면 둘 중 하나를 고를 수 있을까?`

첫 확인 하나와 결과에 따라 취할 행동을 고른다. 첫 결과만으로 결정하기 어려울 때에는 남은 시간 안에서 다음 확인을 한 번 더 할 수 있다. [첫 행동 지침](references/first-action.md)

## 설치

비공개 저장소에 접근할 수 있는 계정으로 GitHub CLI에 로그인한 뒤, 개인 스킬 폴더에 아래 명령으로 복제한다.

```sh
gh repo clone hobby-programmer-5000/shortlist-ideas "$HOME/.agents/skills/shortlist-ideas"
```

이미 같은 이름의 스킬을 설치했다면 기존 [SKILL.md](SKILL.md)와 `references/` 두 파일을 먼저 대조한다. 설치 후 새 Codex 대화에서 위 예시처럼 `$shortlist-ideas`로 호출할 수 있다.

## 개발과 검증

그림책·수학 수업·주민 합창에서 서로 다른 판본으로 전체 선발을 여섯 번 실행했다. 이후 첫 행동만 떼어 비교한 포장 실험에서는 같은 문구를 직접 입력했을 때와 스킬로 읽었을 때 모두 78개 모의 상황에서 허용된 결정을 골랐다. 이 수치는 첫 행동에 관한 것이며 실제 사용자 만족도는 별도의 관찰이 필요하다. [단계별 개발 기록](docs/development-phases.md) · [검증 수치와 자료 지문](docs/evidence.json)

개인용 비공개 저장소로 운영하며, 자료 이용에 관한 기준은 [권리 고지](LICENSE.md)에 적었다.
