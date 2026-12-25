"""품질검수 시험: 점수·상한·필수 조건 분리·포트폴리오·화면 누출. 사용: python3 tests/content_qa_test.py (빌드 뒤)"""
import copy
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def module(name):
    s = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


Q, G = module('content_qa'), module('publish_gate')
ART = {
    'slug': 's', 'category': 'business', 'ad_review': '해당 없음 판단', 'title': '제목', 'dek': '설명', 'summary': ['하나', '둘', '셋'],
    'sections': [{'h': 'x', 'html': '<p>본문</p>'}], 'counter': ['반론'], 'unknowns': ['미확인'],
    'options': [{'name': 'A'}, {'name': 'B'}, {'name': 'C', 'no_action': True}],
    'sources': [{'url': 'https://www.mss.go.kr/a'}, {'url': 'https://b.com'}, {'url': 'https://c.com'}],
    'experience': {'text': '경험', 'consent': True},
}
META = {
    'purpose': 'compare', 'stage': 'consider', 'method': ['Value'], 'intent': '질문', 'goal': '목표', 'gap': '차이', 'impact': '3 × 4 = 12',
    'residual': '남는 것', 'objections': [{'type': 'price', 'text': '비싸다', 'source': 'field'}], 'next_action': '계산해 보기', 'kpi': '참고한 글 표시 요청 수',
    'qa': {'by': '검수자', 'date': '2026-12-26', 'scores': {k: [v[0], '근거'] for k, v in Q.RUBRIC.items()}},
}
fail = 0


def t(name, ok, info=''):
    global fail
    fail += not ok
    print('PASS' if ok else 'FAIL', name, info)


def ev(art=None, meta=None, scores=None):
    m = copy.deepcopy(META)
    m.update(meta or {})
    for k, v in (scores or {}).items():
        m['qa']['scores'][k] = [v, '근거']
    return Q.evaluate({**copy.deepcopy(ART), **(art or {})}, m, G)


t('배점 합계 100', sum(v[0] for v in Q.RUBRIC.values()) == 100)
t('포트폴리오 목표 합계 100', sum(v[1] for v in Q.PURPOSES.values()) == 100)
t('만점 글', ev()['score'] == 100 and not ev()['hold'])
for total, grade in [(85, '발행 후보'), (84, '보완'), (70, '보완'), (69, '재작성')]:
    left, sc = 100 - total, {}
    for k, (full, _) in Q.RUBRIC.items():
        cut = min(left, full)
        sc[k], left = full - cut, left - cut
    r = ev(scores=sc)
    t(f'{total}점은 {grade}', (r['score'], r['grade']) == (total, grade), (r['score'], r['grade']))
# 상한: 검수자가 만점을 줘도 글에서 확인되는 사실이 우선
t('경험 없으면 6점', ev({'experience': {'text': ''}})['items']['experience']['score'] == 6)
t('경험 허락 없으면 6점 + HOLD', ev({'experience': {'text': 'x', 'consent': False}})['hold'] and ev({'experience': {'text': 'x', 'consent': False}})['items']['experience']['score'] == 6)
t('무조치 비교 없으면 7점', ev({'options': [{'name': 'A'}, {'name': 'B'}, {'name': 'C'}]})['items']['economics']['score'] == 7)
t('영향 UNKNOWN 이면 11점', ev(meta={'impact': 'UNKNOWN — 자료 없음'})['items']['economics']['score'] == 11)
t('공식 출처 없으면 8점', ev({'sources': [{'url': 'https://b.com'}] * 3})['items']['evidence']['score'] == 8)
t('망설임이 추정뿐이면 8점', ev(meta={'objections': [{'type': 'need', 'text': 'x', 'source': 'hypothesis'}]})['items']['objection']['score'] == 8)
# 점수와 필수 조건은 별개
r = ev({'dek': '무조건 됩니다'})
t('금지 표현은 만점이어도 HOLD', r['score'] == 100 and r['hold'], r['hold'])
t('금융 분야는 만점이어도 사람 승인', ev({'category': 'personal'})['hold'] and Q.gate_reasons({**ART, 'category': 'personal'}, META, G))
# 형식
for name, bad in [('목적 오타', {'purpose': 'sales'}), ('방법론 3개', {'method': ['SPIN', 'Gap', 'JOLT']}), ('빈 격차', {'gap': ''}), ('망설임 없음', {'objections': []}),
                  ('전화번호', {'gap': '010-1234-5678'}), ('회사명', {'gap': '㈜가나다 사례'}), ('배점 초과', {'qa': {'by': 'x', 'date': 'x', 'scores': {**META['qa']['scores'], 'next': [11, 'x']}}}),
                  ('점수 근거 없음', {'qa': {'by': 'x', 'date': 'x', 'scores': {**META['qa']['scores'], 'next': [9, '']}}})]:
    r = ev(meta=bad)
    t(f'형식 오류: {name}', r['problems'] and r['score'] is None, r['problems'])
t('통과 글은 G12 사유 없음', Q.gate_reasons(ART, META, G) == [])
t('적용일 경계', Q.applies({'scheduled_at': '2026-12-26 00:00'}) and not Q.applies({'scheduled_at': '2026-12-25 23:59'}) and Q.applies({}))
p = Q.portfolio([{'slug': 'a'}, {'slug': 'b'}, {'slug': 'c', 'status': 'draft'}], {'a': {'purpose': 'proof'}, 'c': {'purpose': 'proof'}})
t('포트폴리오는 공개 글만, 미분류는 분모에서 제외', (p['published'], p['classified'], p['rows'][4]['share']) == (2, 1, 100), p['rows'][4])
t('분류 0편이면 비중은 0이 아니라 없음', Q.portfolio([], {})['rows'][0]['share'] is None)

# 실제 자료: 글 원본에 있는 slug 만, 역할 분류는 유효한 값, 화면·채널 초안에 내부 메타데이터 없음
arts, meta = G.load(), Q.load_meta()
t('메타데이터 slug 가 글 원본에 있음', set(meta) <= {a['slug'] for a in arts}, set(meta) - {a['slug'] for a in arts})
t('역할 분류 값', all(m.get('purpose') in Q.PURPOSES or not m.get('purpose') for m in meta.values()))
t('build.py 는 메타데이터를 읽지 않음', 'sales_meta' not in (ROOT / 'scripts' / 'build.py').read_text(encoding='utf-8'))
out = '\n'.join(f.read_text(encoding='utf-8') for d in ('site', 'exports') for f in (ROOT / d).rglob('*') if f.suffix in ('.html', '.xml', '.txt', '.md', '.js', '.json'))
leak = [(s, k) for s, m in meta.items() for k in ('gap', 'impact', 'residual', 'kpi') if len(m.get(k) or '') > 15 and m[k] in out]
t('공개 화면에 내부 메타데이터 문구 없음', not leak and 'sales_meta' not in out, leak)
sys.exit(1 if fail else 0)
