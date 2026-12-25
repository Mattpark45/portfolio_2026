# Intelligence 운영 (CMS · SEO/GEO/AIO · 뉴스레터)

원본은 `content/insights.py` 하나입니다. 화면·목록·피드는 모두 `python3 scripts/build.py` 가 만듭니다.

## 글 하나 발행하는 순서
1. `npm run new -- <slug> <category> "<제목>"` → `status: 'draft'` 로 추가 (공개 안 됨). 내부 메타데이터 뼈대도 `content/sales_meta.py` 에 생김
2. 내용 작성: 요약 3~4줄, 섹션, 사실/해석 구분(`fi`), 출처(원문 URL), 자료 기준일(`basis`), 적용 한계(`limits`)
3. 검토: `npm run qa -- <slug>` (아래 "세일즈 품질검수"). 숫자·법령은 원문 대조. 세무·법률·노무 주제는 `reviewer` 에 실제 검토자 상태를 사실대로 적음
4. 금융상품·가입·수익·절세 표현이 들어가면 **게시 보류** (`ad_review` 기록, 심의 후에만)
5. `status: 'published'` → `npm test` (빌드 + 정적 검사 + 브라우저 E2E)
6. 커밋·푸시 → `npm run deploy` (토큰은 환경변수로만)
7. 배포 후 확인: 글 URL, `/intelligence`, `/rss.xml`, `/sitemap.xml`

| status | 의미 |
|---|---|
| `draft` | 작성 중. 공개 폴더에서 자동 제거 |
| `review` | 전문가·심의 대기. 공개 안 됨 |
| `published` (기본) | 공개. 필수 항목이 비면 빌드 실패 |

카테고리(7): personal 개인·가족 재무 · business 기업 경영 · policy 정책·규제 · capital 자본·거래 · global 성장·해외진출 · ax AI·AX · journal Human MCP Journal

## 빌드가 자동으로 하는 일
- 글 상세 `site/intelligence/<slug>.html` (Article·Breadcrumb JSON-LD, 작성·검토·자료 기준일, 출처, 관련 글)
- 허브 `/intelligence` 목록·카테고리 수, 홈 Intelligence 블록, 기업 페이지 관련 글
- `sitemap.xml`, `rss.xml`, `llms.txt`(AI 검색용 요약), 모든 페이지 canonical·og:url·절대 og:image
- 채널 파생 초안 `exports/channels/<slug>.md` (블로그·Threads·LinkedIn·뉴스레터, UTM 포함) — **사이트에 올라가지 않고, 사람이 검토 후 직접 게시**

## 갱신 주기 (권장)
- 정책·법령 글: 국회 의결·고시·시행일마다 `reviewed` 갱신, 본문의 '정부안' 표기 정리
- 모든 글: 분기 1회 출처 링크 점검
- 주 1편 발행 → 채널 초안 3종 수동 게시 → 월 1회 브리핑 메일

## 뉴스레터 (현재 단계)
- 사이트 구독 폼은 **서버 저장 없이** 신청 메일을 작성하게 합니다(동의 체크 필수). 서버 전송·수집 없음.
- 정식 발송 서비스(예: 스티비·메일리)를 정하면 폼 action 만 교체하고 처리방침에 수탁자를 추가합니다.
- RSS(`/rss.xml`)는 지금 바로 구독 가능.

## 자동 게시 (2026-12-14 사용자 승인, `.github/workflows/auto-publish.yml`)
하루 3회(KST 09:17·10:17·18:17) 관문을 돌려, **예약 글 중 관문을 모두 통과한 글만** 사이트에 게시합니다. 외부 채널(블로그·SNS) 자동 게시는 여전히 하지 않습니다.

1. 초안 작성(사람 또는 예약 작업): `status: 'scheduled'`, `scheduled_at`, `publish_at`(최소 24시간 뒤, KST `YYYY-MM-DD HH:MM`)
2. 워크플로가 글마다 GitHub 이슈 `[예약 게시] <slug>` 를 엽니다 → 휴대폰 GitHub 앱으로 알림
3. 게시하려면 이슈에 **approved** 라벨(사용자만, AI 세션은 붙이지 않음). 원고가 바뀌면 라벨이 떨어짐. 막으려면 **hold** 라벨 (또는 `'hold': True`). 고칠 점이 있으면 원본 수정 후 푸시
4. 예약 시각 이후 관문 통과 → `published` + `auto_published` 기록 → `npm test` → 커밋 → 배포 → 운영 URL 200 확인 → 이슈 닫힘

| 관문 | 기준 |
|---|---|
| G1 시각 | 예약 시각 경과, 거부 유예 24시간 이상 |
| G2 보류 | hold 라벨·표시 없음 |
| G3 분야 | policy·business·ax·global·journal 만. **personal·capital 은 항상 사람 승인** |
| G4 표현 | 보험 가입 권유, 수익·원금 보장, 절세 효과, 선정 보장, 카카오톡·전화번호 없음 |
| G5 광고심의 | ad_review 가 '해당 없음'으로 시작 |
| G6 출처 | URL 출처 3개 이상, 공공·공식 원문(go.kr·korea.kr·law.go.kr 등) 1개 이상 |
| G7 최신성 | 자료 기준일 14일 이내 |
| G8 깊이 | 요약 3줄, 본문 1,200자 이상, dek 40~160자 |
| G9 중복 | 기존 글과 제목 유사도 0.6 미만 |
| G10 속도 | 자동 게시 하루 1편·7일 3편 (Google 대량 생산 콘텐츠 정책 대응) |
| G13 승인 | `approved` 라벨이 있고 승인한 원고 버전 = 현재 원고 |
| G11 링크 | 출처 URL 응답. 공공·공식 원문(go.kr·korea.kr 등)이 응답하지 않으면 차단하지 않고 경고로 기록 (2026-12-16 사용자 지시 — GitHub 해외 러너의 정부 사이트 접속 제한). 그 밖의 출처 무응답은 차단 |
| G12 품질검수 | 내부 메타데이터 완성, 85점 이상, 필수 조건 HOLD 없음. **2026-12-26 이후 예약한 글부터 차단**, 그 전에 예약한 글은 경고만 |

관문 기준을 낮추는 변경은 사용자 지시로만 합니다. 시험: `python3 tests/publish_gate_test.py`, 대기열 확인: `npm run gate`.
배포 비밀값: GitHub 저장소 Secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` (없으면 커밋까지만 하고 배포는 건너뜀).

## 세일즈 품질검수 (`content/sales_meta.py`, `npm run qa`)
글 본문(`insights.py`)에 이미 있는 고객·촉발사건·대안·한계·근거·심의는 다시 적지 않고, 빠져 있던 것만 `sales_meta.py` 에 적습니다. 빌드가 읽지 않으므로 화면에 나오지 않습니다. 칸 설명은 파일 머리글에 있습니다.
**저장소가 공개 상태입니다.** 고객·회사 이름, 상담 내용, 매출·문의 건수, 가격 전략은 적지 않습니다.

1. 초안 전에 정하기: 글의 역할(`purpose`) 하나, 읽는 시점, 독자의 망설임. 방법론은 맞는 것만 0~2개
   - 문제 발견 → SPIN·Gap·Challenger / 대안 비교 → Value / 망설임 → JOLT·Sandler / 경험 → Storyselling / 신뢰 → TrustedAdvisor / 여러 결재자 → MEDDPICC / 소개 → Referral
   - 방법론 이름과 "반론·격차" 같은 내부 용어는 본문에 쓰지 않습니다
2. 돈에 미치는 영향을 계산합니다. 못 하면 `UNKNOWN — 이유`
3. 검수자가 8개 항목을 근거와 함께 채점 → 도구가 상한을 겁니다: 공식 출처 부족 8점, 무조치 비교 없음 7점, 영향 UNKNOWN 11점, 망설임이 추정뿐 8점, 공개 허락된 경험 없음 6점
4. 85점 이상 발행 후보 / 70~84 보완 / 70 미만 재작성. **점수를 맞추려고 숫자를 올리지 않습니다.** 원문을 대조하지 못했으면 근거 점수를 낮게 둡니다
5. 법규·개인정보·저작권·심의는 점수와 별개입니다. 도구는 금지 표현·심의 기록·승인 분야·경험 허락만 보며, 저작권과 익명화는 사람이 확인합니다. 만점이어도 사람 승인과 심의를 대신하지 않습니다

**현장 피드백**: 상담에서 들은 질문·망설임을 익명화하고 한 문장으로 줄여 `objections` 에 `source: 'field'` 로 적습니다. 들은 적이 없으면 `hypothesis` 입니다. 원본 메모는 Notion·CRM 에만 둡니다.
**누적 포트폴리오**: `npm run qa` 끝에 공개 글의 비중과 목표(25/20/20/15/15/5)가 나옵니다. 하루 할당량이 아니라 다음 주제를 고를 때 보는 기준이며, 실제 성과에 따라 사용자가 조정합니다.
**성과**: 이 저장소는 재지 않습니다. 적격 문의부터 수금까지는 Notion P04 [90]·P06 리드 대장에서 확인하고, 자료가 없으면 0이 아니라 UNKNOWN 입니다. "참고한 글" 표시는 그 글을 봤다는 뜻이지 계약의 원인이라는 증거가 아닙니다.

## 공개 글 수정분 자동 배포 (2026-12-25 사용자 승인, `.github/workflows/deploy-updates.yml`)
매일 KST 08:37, 운영 커밋(`/deployed-commit.txt`)과 이 브랜치를 비교해 **이미 공개된 글의 수정분**이 있으면 `npm test` 뒤 배포합니다. 바뀐 것이 없으면 배포하지 않습니다.
관문(`scripts/update_gate.py`): U1 글 외 파일 변경 · U2 관문을 거치지 않은 새 공개 글, 공개 글 비공개 전환 · U3 금지 표현 · U4 광고심의 미판단 · U5 출처 감소(3개 미만) · U6 hold 표시. 하나라도 걸리면 배포하지 않고 이슈 `[수정분 배포 보류] 확인 필요` 를 엽니다. 확인 후 `deploy` 워크플로를 직접 실행합니다.
관문은 사실·수치가 맞는지까지 판단하지 않습니다. 시험: `python3 tests/update_gate_test.py`. 끄기: Actions 화면에서 deploy-updates 를 Disable.

## 하지 않는 것
비공식 API·외부 채널 자동 게시·DM 자동화, 확인되지 않은 성과·조회수 표시("많이 읽은 글" 등), 승인 전 금융 표현.

## 글 형식 v2 (2026-11-30 시범: minimum-wage-2027)
P04 지침(Decision Event · Experience-led · 3모드 분리 · 사업별 Routing)과 구글 도움말(사람에게 도움이 되는 글, 직접 경험·전문 관점)을 반영한 형식입니다. 글자 수 목표는 두지 않고, 결정에 필요한 항목이 다 있는지로 판단합니다.

`'format': 'v2'` 인 공개 글은 아래가 비면 빌드가 실패합니다.

| 칸 | 내용 |
|---|---|
| `decision_event` | 독자가 결정해야 하는 순간 (예: 12월 인건비 예산 확정 전) |
| `icp` | 이 글이 맞는 사람·회사 |
| `track` | `corp` 기업자문 / `personal` 개인·법인 재무 / `talent` 인재 채용 → CTA와 요청 메일 분류 |
| `options` | 선택지 비교. **무조치(`no_action: True`) 필수** |
| `counter`, `unknowns` | 반론, 이 글이 확인하지 못한 것 |
| `first_questions` | 첫 상담에서 묻는 질문 (후속 상담 화법) |
| `ad_review` | 광고심의 해당 여부를 사람이 판단한 결과. "미판단"이면 공개 불가 |
| `experience` | `{text, kind: direct/case, consent}` — `consent: True` 일 때만 본문에 노출 |
| `internal_refs` | 근거로 쓴 Notion 페이지 (화면 미표시) |

### Notion 지식 사용 기준
- 공개 가능: 본인 경험(허락 시), 본인 진단 순서·질문·판단 기준
- 공개 불가: 고객사·대표 식별정보와 상담 내용, 파트너 계약·보수, 소속 회사 내부 자료, 보험 판매용 화법·자료
- 원문 확인 후: 학습 초안(Pack 등), 검증 안 된 수치
- 타인 자료·유료 콘텐츠는 옮기지 않고 출처와 관점만

### 유입 측정
글의 상담 버튼은 `/booking?type=<track>&topic=..&ref=<slug>` 로 연결되고, 요청 메일에 "참고한 글"이 찍힙니다. 분석 도구 없이도 어느 글이 적격문의를 만들었는지 셀 수 있습니다.

## 검색엔진 등록 (사용자 작업 → 코드 반영)
1. Google Search Console: URL 접두어 속성으로 `https://human-mcp.pages.dev/` 추가 → 'HTML 태그' 방식의 `content` 값 복사
2. 네이버 서치어드바이저: 사이트 등록 → 'HTML 태그' 방식의 `content` 값 복사
3. 두 값을 `scripts/build.py` 의 `VERIFY` 에 넣고 `npm test` → 배포 → 각 도구에서 소유 확인
4. 사이트맵 `/sitemap.xml`, RSS `/rss.xml` 제출 (네이버는 둘 다, 구글은 사이트맵)
커스텀 도메인으로 옮기면 `BASE`·robots·llms 의 도메인을 바꾸고, 기존 pages.dev 주소는 301로 넘깁니다(속성도 새로 등록).

## 연락처
메일 dhp.cfo@gmail.com · 휴대폰 010-3352-1104 (바닥글·예약·About·구조화 데이터). 글 본문에는 연락처를 넣지 않습니다(관문 G4).
