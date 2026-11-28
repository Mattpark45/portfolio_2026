# 제품 Gap 분석 — Engineering Instruction v2.0 · vNext Delta 기준 (2026-11-28)

기준: Notion LLM START HERE(2026-11-28 갱신), P01·P08 Project Guide, 2026-11-27 제품 코드·보안 감사.
상태 표기: PASS / FAIL / BLOCKED(원본·권한 없음) / NOT RUN / HOLD(Release Gate 미통과).

## 0. P0 — 다른 일보다 먼저

| 항목 | 상태 | 증거 (2026-11-28) | 조치 주체 |
|---|---|---|---|
| 재무X레이 Scout `/api/*` 무인증 공개 | **FAIL (지속)** | `/api/companies` 200 · 157KB, `/api/diagnosis-leads` 200 (내용 미열람, 상태코드만 확인) | 사용자: Cloudflare Access 적용. 원본 소스 확보 전까지 고객 데이터 입력 금지 |
| ai-cardnews-maker 공개 저장소 API 키 | FAIL (11-27 기준, 재확인 안 함) | `.streamlit/secrets.toml` | 사용자: 키 폐기·재발급 |

## 1. 제품별 Gap

| 제품 | 업무요구 (v2.0) | 현재 구현 | Gap | 상태 |
|---|---|---|---|---|
| 사업자주치의AI | ICM 18대 진단, 산업별 심화, Risk·Benefit·Growth, 대안 비교, 전문가 Routing, 유료진단 전환 | Genspark 배포 단일 HTML, 샘플 데이터, 기능 API 404 | 원본 소스 없음. **18대 진단 항목 정의가 Notion에서 확인되지 않음**(P01은 명칭만 언급) | BLOCKED |
| 재무X레이 (법인 Scout) | 법인 재무·운전자본·위험·복지·퇴직연금·대표재무, 가정/실제 구분 | Cloudflare Pages + D1 추정, 170개 기업 데이터 | API 무인증(P0), 원본 소스 미확보, 계산식 근거 대조 불가 | HOLD |
| 개인 재무X레이 | 개인 현금흐름·위험·투자·은퇴·부동산·세금·상속·부채 | Novita 샌드박스 502 | 소스 유실 위험 | BLOCKED |
| Corporate Signal Engine | Evidence→Signal→…→Mandate→Outcome, 신호를 확정수요로 처리 금지 | Notion DB·예약작업, 코드 없음 | 코드 제품 아님. Build Freeze 원칙상 신규 구축 보류가 맞음 | 해당 없음 |
| Digital Branch | 유입→SHIP→적격문의→예약→동의→승인된 경로→서비스→소개, **세 사업 경로 구분** | human-mcp.pages.dev, CMS·예약·테스트 | 아래 2장 | 일부 해소 |

## 2. Digital Branch 세부

| 단계 | 현재 | Gap → 이번 변경 |
|---|---|---|
| 채널 유입 | Intelligence CMS, RSS, sitemap, llms.txt, 채널 초안(UTM) | 유입 측정 없음 (Cloudflare Web Analytics는 처리방침 개정 승인 필요) |
| 적격문의 | 3분 점검, 4단계 요청 | 트랙 구분 없음 → **트랙 태그(기업자문/개인·법인 재무/인재 채용/협업)를 요청 메일 제목에 부착** |
| 상담예약 | Google 캘린더 iframe | 트랙별 캘린더 없음 (단일 "커피챗") |
| 동의 | 연락처 이용 동의 체크 | 이용 목적이 트랙별로 다름 → 트랙별 진행 안내 문구 추가 |
| 승인된 계약 경로 | 금융: "소속 회사 승인 업무환경" 문구 | 인재 채용 경로 없음 → **`/talent` 페이지 신설, "별도 채용 의뢰 계약", 후보자 정보 사이트 수집 금지 명시** |
| 서비스·소개 | 없음 (사이트 범위 밖, CRM·ATS·금융전산이 원본) | 범위 밖 유지 |

### 이번 변경의 제외 범위
- 사이트에 고객·후보자 개인정보를 저장하는 서버·DB를 만들지 않음 (메일 앱 전달만)
- 서치펌·GA 회사명 공개 표기는 하지 않음 (공개 동의·계약 확인 전)
- 18대 진단 항목을 추정해 만들지 않음

## 3. 미해결 (사용자 확인 필요)
1. ICM 18영역 ↔ 기존 8영역 54항목 체크리스트 매핑 기준 (18영역 목록은 Master에서 확인됨)
2. 인재 채용 자문의 계약 주체·수수료 구조 공개 범위, 회사명 표기 여부
3. 트랙별 캘린더를 나눌지 (현재 단일)
4. Scout 원본 소스 연결 방식 (Cloudflare Pages → Settings)

## 4. vNext Delta 추가 감사 (2026-11-28)

### Corporate Signal Engine — Notion 30 Account Pilot 5개 DB (읽기 전용 조회)
| vNext 필수 항목 | 기존 필드 | 상태 |
|---|---|---|
| 기업 식별자 | `Company ID`(내부 자동번호), 회사명 | **사업자·법인등록번호 없음** → 동명 기업·잘못된 식별 방지 불가 |
| 출처 / 발생일 | Signals `Source URL`, `Signal Date` | 필드 있음. **실데이터 4건 모두 비어 있음** |
| Evidence / Signal / Hypothesis | `Evidence Level`, `Signal`, `Hypothesis`, `Interpretation` | 대응됨 |
| Alternative Explanation | 없음 (`Interpretation`에 섞임) | 누락 |
| Need Validation | `Validation Status`, `Validation Evidence`, Needs `Need Stage` | 대응됨 |
| Buyer·예산·시점·권한·Mandate 분리 | Needs `Person`, `Urgency`, `Permission`, `Need Stage=AUTHORIZED` | **예산(Budget)·결정권자(Buyer/Authority) 별도 필드 없음** |
| Routing / Action / Outcome | Needs `Route Type/Status`, Companies `Next Action`, Outcomes | 대응됨. Route Type에 `헤드헌팅`·`보험/대표재무`가 ICM 기업자문과 같은 표에 섞임 → 사업별 보수·권한 분리 필요 |
| 중복·오래된 정보 | — | 회사명 정규화 중복 0건 (6건 중). 오래된 Signal 판단은 날짜가 비어 불가 |

현장 수치 (2026-11-28 조회): Companies **6/30**, 접촉 기록 0건(Last Contact 전부 비어 있음), Signals 4건(출처·날짜 0건), Interactions 1건(Meaningful 0), Needs 0건.
→ 병목은 엔진 기능이 아니라 **접촉 실행**입니다. 신규 필드·DB 추가보다 기존 6개 기업 접촉과 Signal 출처 입력이 먼저입니다 (Build Freeze 원칙과 일치).
Outcomes 표 집계는 Notion 요금제 제한(다중 원본 SQL 불가)으로 조회하지 못했습니다.

### 사업자주치의AI
- ICM 18영역 정의 확인 (Master): 전략, BM, 재무, 현금흐름, 원가, 신용, 세무회계, 법률, 노무, 인재, 생산품질, 공급망, 고객마케팅, 기술R&D, 위험, 제도혜택, 기업가치, 승계.
- 기존 자산: Notion "법인 종합경영진단 체크리스트"(8영역 54항목, 2026-04), 배포본 단일 HTML(원본 없음).
- Gap: 18영역 ↔ 8영역 54항목 매핑 없음, 업종별 첫 질문·진단규칙·직접/위임 구분 미정의. 원본 소스 없이 코드 변경 불가 → BLOCKED.

### 재무X레이
- 계산기 등록부: `docs/CALCULATORS.md` (사이트 C-01 공개, Scout 파라미터 7개 재확인 필요).
- 배포 번들 모듈 24개(개인·법인 혼재: inctax, inherit, retirement, gajigup, succession, insurance 등). 개인/법인 분리·현상유지/보완/변경/무조치 대안 지원 여부는 원본 확보 후 감사.

### Digital Branch (SHIP → Referral 단계 대응)
| 단계 | 사이트 기능 | 상태 |
|---|---|---|
| SHIP | About·포트폴리오·Intelligence 글 | 있음 |
| Prospecting | RSS·채널 초안(UTM) | 측정 없음 (분석 도구 미도입) |
| TA | Google 캘린더 예약, 4단계 요청(트랙 태그) | 있음 |
| AP / Fact & Feeling Finding | 3분 점검, 상담 준비 안내 | 있음 (저장 없음) |
| Needs Analysis ~ Closing | 사이트 범위 밖 (상담·승인 전산) | 의도된 제외 |
| Delivery / Service / Referral | 없음 | CRM·승인 전산 영역. 사이트는 "소개하기" 경로만 후보 |
