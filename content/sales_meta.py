"""글별 내부 메타데이터와 품질검수 기록 (화면에 쓰이지 않음). 점검: npm run qa

본문 원본은 content/insights.py 이고, 여기에는 거기 없는 것만 적습니다.
  이미 insights.py 에 있는 것: 고객(icp)·촉발사건(decision_event)·대안(options)·한계(unknowns)·근거(sources)·심의(ad_review)
주의: 이 저장소는 공개 저장소입니다. 고객·회사 이름, 상담 내용, 매출·문의 건수, 가격 전략은 적지 않습니다(성과는 Notion P04 [90]).

칸
  purpose     글의 역할 하나: discover 문제 발견 / criteria 판단기준 / compare 대안·경제성 / objection 반론·망설임 / proof 경험·사례 / service 서비스 안내
  stage       읽는 시점: aware 문제 인식 / consider 방법 비교 / decide 결정 직전
  intent      독자가 실제로 검색하거나 물을 말 (검색량이 아님. 검색량은 재지 않았으면 적지 않음)
  goal, gap   독자의 목표 / 지금과 목표의 차이
  impact      돈에 미치는 영향 (계산했으면 식, 못 했으면 'UNKNOWN — 이유')
  residual    지금 쓰는 해결책으로 풀리지 않고 남는 것
  objections  [{type, text, source}] 구매·실행을 망설이는 이유. type 은 OBJECTIONS, source 는 field(실제로 들은 말, 익명화) / hypothesis(추정)
  method      쓴 상담 방법론 0~2개 (METHODS). 억지로 채우지 않음
  next_action 독자가 다음에 할 행동 하나 (상담이 아니어도 됨)
  kpi         무엇을 셀지 (값은 적지 않음)
  qa          {'by': 검수자, 'date': 날짜, 'scores': {항목: [점수, 근거 한 줄]}}  항목과 배점은 scripts/content_qa.py 의 RUBRIC
"""

META = {
    # 2026-12-26 전에 쓴 글: 역할만 분류 (점수는 소급하지 않음. 크게 고칠 때 전체를 채움)
    'policy-fund-2027': {'purpose': 'compare'},
    'ai-basic-act-sme': {'purpose': 'criteria'},
    'family-business-succession-2026': {'purpose': 'compare'},
    'minimum-wage-2027': {'purpose': 'compare'},
    'company-vs-owner': {'purpose': 'compare'},
    'first-meeting': {'purpose': 'service'},
    'regional-growth-engine-2027': {'purpose': 'criteria'},
    'export-voucher-2027': {'purpose': 'compare'},
    'new-growth-innovation-2027': {'purpose': 'criteria'},
    'factory-automation-robot-2027': {'purpose': 'compare'},
    'profit-but-no-cash': {'purpose': 'discover'},
    'sme-rnd-2027': {'purpose': 'criteria'},
    'youth-job-incentive-2027': {'purpose': 'criteria'},
    'workout-law-2030': {'purpose': 'compare'},
}
