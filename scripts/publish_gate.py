"""자동 게시 관문 (Auto-publish gate). 사용: python3 scripts/publish_gate.py [--check-links] [--dry-run]

예약 글(status='scheduled')을 아래 관문을 '모두' 통과한 경우에만 'published' 로 바꿉니다.
하나라도 막히면 그대로 두고 사유를 보고합니다(사람이 고치거나 보류).

  G1 시각     publish_at(KST, 'YYYY-MM-DD HH:MM') 이 지났다 — 예약 후 최소 거부 유예 24시간
  G2 보류     hold 표시·HOLD_SLUGS 환경변수(GitHub 이슈 'hold' 라벨)에 없다
  G3 분야     자동 게시 허용 카테고리다 (개인·가족 재무, 자본·거래는 항상 사람 승인)
  G4 표현     금융상품 권유·수익/절세 약속·연락처 유도 표현이 없다
  G5 광고심의  ad_review 가 '해당 없음'으로 시작하고 '미판단'이 아니며, 새 글 틀의 기본 문구 그대로가 아니다
  G6 출처     URL 있는 출처 3개 이상, 그중 공공·공식 원문 1개 이상
  G7 최신성   자료 기준일(basis)이 게시일 기준 14일 이내
  G8 깊이     요약 3줄 이상, 본문(태그 제외) 1,200자 이상, dek 40~160자
  G9 중복     공개·예약 글과 제목 유사도 0.6 미만, 콘텐츠 ID(ed) 중복 없음
  G10 속도    자동 게시는 하루 1편, 최근 7일 3편까지 (대량 생산 콘텐츠 정책 대응)
  G11 링크    (--check-links) 출처 URL 응답 확인. 공공·공식 원문(PRIMARY)이 응답하지 않으면 차단 대신 경고
              (2026-12-16 사용자 지시: GitHub 해외 러너에서 go.kr·korea.kr 접속이 막히는 문제). 그 밖의 출처는 그대로 차단
  G12 품질검수 내부 메타데이터가 채워졌고 85점 이상, 필수 조건 HOLD 없음 (scripts/content_qa.py)
              2026-12-26 이후 예약한 글부터 차단, 그 전에 예약한 글은 경고만
  G13 승인     예약 이슈에 'approved' 라벨이 있고, 승인한 원고 버전이 지금 원고와 같다 (고치면 승인 무효)

빌드·정적 검사·E2E 는 이 스크립트 뒤에 npm test 로 다시 확인합니다(실패 시 워크플로가 되돌림).
"""
import datetime
import difflib
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys
import types
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'content' / 'insights.py'
KST = datetime.timezone(datetime.timedelta(hours=9))

AUTO_CATEGORIES = {'policy', 'business', 'ax', 'global', 'journal'}
PRIMARY = re.compile(r'https?://([a-z0-9-]+\.)*(go\.kr|korea\.kr|re\.kr|or\.kr|ac\.kr|assembly\.go\.kr|law\.go\.kr|gov|europa\.eu|oecd\.org)(/|$)', re.I)
BANNED = [
    r'보험\s*가입', r'가입\s*(하세요|권유|추천)', r'(종신|변액|저축|연금)보험', r'상품\s*추천',
    r'수익률?\s*(보장|확정)', r'원금\s*보장', r'확정\s*수익', r'절세\s*효과', r'비과세\s*혜택',
    r'(선정|승인)\s*(을|이)?\s*보장(합니다|해)', r'100\s*%\s*(승인|선정|보장)', r'무조건',
    r'카카오톡|오픈채팅|카톡', r'01[016789][-\s]?\d{3,4}[-\s]?\d{4}',
]
AD_TEMPLATE = '금융상품 언급 시 게시 보류'  # 예전 새 글 틀의 기본 문구. 판단한 기록이 아님
STATE_KEYS = {'status', 'auto_published', 'scheduled_at', 'publish_at', 'hold', 'priority'}  # 원고 버전에서 빼는 운영 칸
DAILY_MAX, WEEKLY_MAX, MIN_TEXT, BASIS_DAYS = 1, 3, 1200, 14


def load():
    spec = importlib.util.spec_from_file_location('insights', SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.ARTICLES


def text_of(a):
    raw = ' '.join(sec.get('html', '') for sec in a.get('sections', []))
    raw += ' '.join(a.get('summary', [])) + a.get('dek', '') + a.get('title', '')
    for o in a.get('options', []):
        raw += ' '.join(str(v) for v in o.values())
    return re.sub(r'\s+', '', re.sub(r'<[^>]+>', ' ', raw))


def version(a):
    """승인 대상 원고의 버전. 내용이 한 글자라도 바뀌면 달라진다."""
    body = {k: v for k, v in a.items() if k not in STATE_KEYS}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def link_ok(url):
    try:
        req = urllib.request.Request(url, method='GET', headers={'User-Agent': 'HumanMCP-PublishGate/1.0'})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status < 400
    except Exception:
        return False


def quality(a, meta=None):
    """G12: (차단 사유, 경고). meta 는 시험에서만 넘김."""
    spec = importlib.util.spec_from_file_location('content_qa', ROOT / 'scripts' / 'content_qa.py')
    qa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(qa)
    meta = qa.load_meta() if meta is None else meta
    why = qa.gate_reasons(a, meta.get(a['slug']), types.SimpleNamespace(**globals()))
    return (why, []) if qa.applies(a) else ([], [f'{w} (적용일 전 예약이라 경고만)' for w in why])


def check(a, arts, now, holds, check_links, warns=None, meta=None, approved=None):
    """approved: 승인된 {'<slug>@<버전>'}. None 은 G13 을 보지 않음(시험용). main 은 항상 집합을 넘긴다."""
    why = []
    warns = [] if warns is None else warns
    q_why, q_warns = quality(a, meta)
    warns += q_warns
    if approved is not None and f"{a['slug']}@{version(a)}" not in approved:
        old = any(x.startswith(a['slug'] + '@') for x in approved)
        q_why = q_why + ['G13 승인 뒤 원고가 바뀜 — 다시 승인 필요' if old else 'G13 사용자 승인 없음']
    at = a.get('publish_at')
    try:
        due = datetime.datetime.strptime(at, '%Y-%m-%d %H:%M').replace(tzinfo=KST)
    except Exception:
        return ['G1 publish_at 형식 오류(YYYY-MM-DD HH:MM, KST)']
    if due > now:
        return [f'G1 예약 시각 전 ({at} KST)'] + q_why  # 알림 이슈에서 유예 동안 고칠 수 있게 함께 표시
    sched = a.get('scheduled_at')
    if sched:
        s_at = datetime.datetime.strptime(sched, '%Y-%m-%d %H:%M').replace(tzinfo=KST)
        if due - s_at < datetime.timedelta(hours=24):
            why.append('G1 거부 유예 24시간 미만')
    if a.get('hold') or a['slug'] in holds:
        why.append('G2 보류 표시됨')
    if a['category'] not in AUTO_CATEGORIES:
        why.append(f"G3 '{a['category']}' 은(는) 사람 승인 필요 분야")
    body = text_of(a)
    hits = [p for p in BANNED if re.search(p, body)]
    if hits:
        why.append(f'G4 금지 표현 {hits}')
    ad = a.get('ad_review', '')
    if not ad.startswith('해당 없음') or '미판단' in ad or AD_TEMPLATE in ad:
        why.append('G5 광고심의 판단이 "해당 없음"이 아님')
    srcs = [s.get('url') for s in a.get('sources', []) if s.get('url')]
    if len(srcs) < 3:
        why.append(f'G6 URL 출처 {len(srcs)}개 (3개 필요)')
    if not any(PRIMARY.match(u) for u in srcs):
        why.append('G6 공공·공식 원문 출처 없음')
    try:
        basis = datetime.date.fromisoformat(a.get('basis', ''))
        if (due.date() - basis).days > BASIS_DAYS:
            why.append(f'G7 자료 기준일 {basis} 이 {BASIS_DAYS}일 초과')
    except ValueError:
        why.append('G7 basis 없음')
    if len([x for x in a.get('summary', []) if x.strip()]) < 3:
        why.append('G8 요약 3줄 미만')
    if len(body) < MIN_TEXT:
        why.append(f'G8 본문 {len(body)}자 (<{MIN_TEXT})')
    if not 40 <= len(a.get('dek', '')) <= 160:
        why.append('G8 dek 길이 40~160자 아님')
    for b in arts:
        if b is a:
            continue
        if a.get('ed') and a['ed'] == b.get('ed'):
            why.append(f"G9 콘텐츠 ID {a['ed']} 를 '{b['slug']}' 도 씀")
        if b.get('status', 'published') not in ('published', 'scheduled'):
            continue
        r = difflib.SequenceMatcher(None, a['title'], b['title']).ratio()
        if r >= 0.6:
            why.append(f"G9 '{b['slug']}' 와 제목 유사도 {r:.2f}")
    today = now.date()
    autos = [datetime.date.fromisoformat(b['auto_published']) for b in arts if b.get('auto_published')]
    if sum(d == today for d in autos) >= DAILY_MAX:
        why.append('G10 오늘 자동 게시 한도 도달')
    if sum((today - d).days < 7 for d in autos) >= WEEKLY_MAX:
        why.append('G10 최근 7일 자동 게시 한도 도달')
    why += q_why
    if check_links and not why:
        bad = [u for u in srcs if not link_ok(u)]
        official = [u for u in bad if PRIMARY.match(u)]
        other = [u for u in bad if not PRIMARY.match(u)]
        if other:
            why.append(f'G11 응답 없는 출처 {other}')
        if official:
            warns.append(f'G11 경고: 공공·공식 출처 응답 없음(해외 러너 접속 제한 추정, 차단 안 함) {official}')
    return why


def promote(slug, today):
    s = SRC.read_text(encoding='utf-8')
    i = s.index(f"'slug': '{slug}'")
    j = s.find("'status': 'scheduled'", i)
    nxt = s.find("'slug': '", i + 10)
    if j < 0 or (nxt > 0 and j > nxt):
        sys.exit(f'{slug}: status 표식을 찾지 못함')
    new = f"'status': 'published', 'auto_published': '{today}'"
    SRC.write_text(s[:j] + new + s[j + len("'status': 'scheduled'"):], encoding='utf-8')


def main():
    dry = '--dry-run' in sys.argv
    links = '--check-links' in sys.argv
    holds = {x.strip() for x in os.environ.get('HOLD_SLUGS', '').split(',') if x.strip()}
    approved = {x.strip() for x in os.environ.get('APPROVED', '').split(',') if x.strip()}
    now = datetime.datetime.now(KST)
    arts = load()
    report, done = [], []
    for a in arts:
        if a.get('status') != 'scheduled':
            continue
        warns = []
        why = check(a, arts, now, holds, links, warns, approved=approved)
        report.append({'slug': a['slug'], 'version': version(a), 'publish_at': a.get('publish_at'), 'pass': not why, 'reasons': why, 'warnings': warns})
        if not why and not dry:
            promote(a['slug'], now.date().isoformat())
            a['auto_published'] = now.date().isoformat()  # 같은 실행 안에서 속도 한도 반영
            a['status'] = 'published'
            done.append(a['slug'])
    print(json.dumps(report, ensure_ascii=False, indent=1))
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a') as f:
            f.write(f"published={','.join(done)}\n")
    summ = os.environ.get('GITHUB_STEP_SUMMARY')
    if summ:
        with open(summ, 'a') as f:
            f.write('## 자동 게시 관문\n| 글 | 예약 | 결과 | 사유 | 경고 |\n|---|---|---|---|---|\n')
            for r in report:
                f.write(f"| {r['slug']} | {r['publish_at']} | {'게시' if r['pass'] else '대기'} | {'; '.join(r['reasons'])} | {'; '.join(r['warnings'])} |\n")


if __name__ == '__main__':
    main()
