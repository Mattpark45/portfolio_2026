"""자동 게시 관문 시험: 통과 예시 1건 + 관문별 차단 반례. 사용: python3 tests/publish_gate_test.py"""
import copy
import datetime
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('gate', ROOT / 'scripts' / 'publish_gate.py')
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

NOW = datetime.datetime(2026, 12, 20, 9, 0, tzinfo=G.KST)
BODY = '<p>' + ('중소기업 대표가 연초 공고 전에 확인할 요건과 일정, 자부담과 사후 의무를 정리합니다. ' * 40) + '</p>'
OK = {
    'slug': 'sample-ok', 'status': 'scheduled', 'category': 'policy',
    'title': '스마트공장 지원사업 2027 공고 전 점검할 다섯 가지',
    'dek': '2027년 스마트공장 지원사업 공고를 앞두고 자부담, 사후 의무, 중복 제한을 미리 확인하는 방법을 정리했습니다.',
    'scheduled_at': '2026-12-18 09:00', 'publish_at': '2026-12-19 09:00', 'basis': '2026-12-15',
    'ad_review': '해당 없음 판단 — 정부 지원제도 설명',
    'summary': ['하나', '둘', '셋'], 'sections': [{'h': 'x', 'html': BODY}],
    'sources': [{'url': 'https://www.mss.go.kr/a'}, {'url': 'https://www.etoday.co.kr/b'}, {'url': 'https://www.bizinfo.go.kr'}],
}
EXISTING = [{'slug': 'policy-fund-2027', 'status': 'published', 'title': '2027년 중기부 예산 18.3조 확정, 정책자금 신청 전에 비교할 자금 선택지'}]


def run(a, arts=None, holds=()):
    arts = (arts or EXISTING) + [a]
    return G.check(a, arts, NOW, set(holds), False)


def mod(**kw):
    a = copy.deepcopy(OK)
    a.update(kw)
    return a


cases = [
    ('통과 예시', OK, [], None),
    ('G1 예약 전', mod(publish_at='2026-12-21 09:00'), [], 'G1'),
    ('G1 유예 부족', mod(scheduled_at='2026-12-19 00:00'), [], 'G1'),
    ('G2 이슈 보류', OK, ['sample-ok'], 'G2'),
    ('G3 개인재무', mod(category='personal'), [], 'G3'),
    ('G4 보험 권유', mod(dek=OK['dek'] + ' 종신보험 가입하세요.'), [], 'G4'),
    ('G4 연락처', mod(summary=['하나', '둘', '010-1234-5678 로 연락']), [], 'G4'),
    ('G5 미판단', mod(ad_review='미판단'), [], 'G5'),
    ('G5 새 글 틀 기본 문구', mod(ad_review='해당 없음 — 일반 정보 (금융상품 언급 시 게시 보류)'), [], 'G5'),
    ('G6 공식출처 없음', mod(sources=[{'url': 'https://a.com'}, {'url': 'https://b.com'}, {'url': 'https://c.com'}]), [], 'G6'),
    ('G7 오래된 기준일', mod(basis='2026-11-01'), [], 'G7'),
    ('G8 얇은 본문', mod(sections=[{'h': 'x', 'html': '<p>짧음</p>'}]), [], 'G8'),
    ('G9 제목 중복', mod(title='2027년 중기부 예산 18.3조 확정, 정책자금 신청 전 비교할 선택지'), [], 'G9'),
]
fail = 0
for name, a, holds, expect in cases:
    why = run(a, holds=holds)
    ok = (not why) if expect is None else any(w.startswith(expect) for w in why)
    print(('PASS' if ok else 'FAIL'), name, why)
    fail += not ok

# G10 속도: 오늘 이미 1편 자동 게시 → 차단 / 7일 내 3편 → 차단
today = NOW.date().isoformat()
why = run(OK, EXISTING + [{'slug': 'x', 'title': '무관한 제목 하나', 'auto_published': today}])
fail += not any(w.startswith('G10') for w in why); print('G10 일 한도', why)
week = [{'slug': f'w{i}', 'title': f'무관 {i} 번째 다른 글', 'auto_published': (NOW.date() - datetime.timedelta(days=i + 1)).isoformat()} for i in range(3)]
why = run(OK, EXISTING + week)
fail += not any(w.startswith('G10') for w in why); print('G10 주 한도', why)

# G9 콘텐츠 ID·예약 글끼리 중복
B = mod(slug='other', title='전혀 다른 주제의 예약 글입니다', ed='ED-20261225-01')
A = mod(ed='ED-20261225-01')
why = G.check(A, EXISTING + [B, A], NOW, set(), False)
ok = any(w.startswith('G9 콘텐츠 ID') for w in why); fail += not ok; print(('PASS' if ok else 'FAIL'), 'G9 같은 콘텐츠 ID', why)
why = G.check(OK, EXISTING + [mod(slug='twin'), OK], NOW, set(), False)
ok = any(w.startswith("G9 'twin'") for w in why); fail += not ok; print(('PASS' if ok else 'FAIL'), 'G9 예약 글끼리 제목 중복', why)

# G13 승인: 승인한 버전만 게시, 고치면 무효, 일정 변경은 유지
V = 'sample-ok@' + G.version(OK)
def g13(a, ap):
    return G.check(a, EXISTING + [a], NOW, set(), False, approved=ap)
for name, a, ap, expect in [
    ('G13 승인된 버전', OK, {V}, None), ('G13 승인 없음', OK, set(), 'G13 사용자'),
    ('G13 승인 뒤 숫자 수정', mod(summary=['하나', '둘', '넷']), {V}, 'G13 승인 뒤'),
    ('G13 승인 뒤 심의 문구 수정', mod(ad_review='해당 없음 판단 — 다른 설명'), {V}, 'G13 승인 뒤'),
    ('G13 예약 시각만 변경은 승인 유지', mod(publish_at='2026-12-19 10:00'), {V}, None),
    ('G13 다른 글의 승인은 무관', OK, {'zzz@' + G.version(OK)}, 'G13 사용자'),
]:
    why = g13(a, ap); ok = (not why) if expect is None else any(w.startswith(expect) for w in why)
    fail += not ok; print(('PASS' if ok else 'FAIL'), name, why)

# G12 품질검수: 적용일 이후 예약 글은 메타데이터·85점 필요, 그 전 예약 글은 경고만
def g12(a, meta, warns=None):
    return G.check(a, EXISTING + [a], NOW, set(), False, warns, meta)


late = datetime.datetime(2026, 12, 30, 9, 0, tzinfo=G.KST)
NEW = mod(scheduled_at='2026-12-27 09:00', publish_at='2026-12-28 10:00', basis='2026-12-26')
why = G.check(NEW, EXISTING + [NEW], late, set(), False, [], {})
ok = why and all(w.startswith('G12') for w in why)
fail += not ok; print(('PASS' if ok else 'FAIL'), 'G12 메타데이터 없음은 차단', why)
early = G.check(NEW, EXISTING + [NEW], NOW, set(), False, [], {})
ok = early[0].startswith('G1 예약') and any(w.startswith('G12') for w in early)
fail += not ok; print(('PASS' if ok else 'FAIL'), 'G12 유예 중에도 사유 표시', early)
warns = []
why = g12(OK, {}, warns)
ok = not why and any(w.startswith('G12') for w in warns)
fail += not ok; print(('PASS' if ok else 'FAIL'), 'G12 적용일 전 예약은 경고만', why, warns)

# G11 링크: 공공·공식 출처 무응답 → 경고만(통과) / 언론 등 일반 출처 무응답 → 차단
G.link_ok = lambda u: not G.PRIMARY.match(u)
warns = []
why = G.check(OK, EXISTING + [OK], NOW, set(), True, warns)
ok = not why and any(w.startswith('G11 경고') for w in warns)
fail += not ok; print(('PASS' if ok else 'FAIL'), 'G11 공식 출처 무응답은 경고', why, warns)
G.link_ok = lambda u: G.PRIMARY.match(u) is not None
why = G.check(OK, EXISTING + [OK], NOW, set(), True, [])
ok = any(w.startswith('G11 응답 없는 출처') for w in why)
fail += not ok; print(('PASS' if ok else 'FAIL'), 'G11 일반 출처 무응답은 차단', why)

sys.exit(1 if fail else 0)
