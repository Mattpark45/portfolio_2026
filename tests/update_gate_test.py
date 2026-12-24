"""수정분 배포 관문 시험. 사용: python3 tests/update_gate_test.py"""
import copy
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
s = importlib.util.spec_from_file_location('u', ROOT / 'scripts' / 'update_gate.py')
U = importlib.util.module_from_spec(s)
s.loader.exec_module(U)

A = {'slug': 'a', 'title': '제목', 'dek': '설명', 'summary': ['x'], 'sections': [{'html': '<p>본문</p>'}],
     'ad_review': '해당 없음 판단', 'sources': [{'url': 'https://a'}, {'url': 'https://b'}, {'url': 'https://c'}]}
F = ['content/insights.py', 'site/intelligence/a.html', 'site/index.html', 'site/rss.xml', 'site/sitemap.xml', 'site/llms.txt']


def v(**kw):
    return {**copy.deepcopy(A), **kw}


CASES = [
    ('변경 없음', [A], [A], F, 'none'),
    ('공개 글 수정', [A], [v(dek='새 설명')], F, 'deploy'),
    ('예약 글만 수정', [A], [A, v(slug='b', status='scheduled')], F, 'none'),
    ('관문 통과 새 글 포함', [A], [A, v(slug='b', status='published', auto_published='2026-12-28')], F, 'deploy'),
    ('U1 디자인·코드 변경', [A], [v(dek='새')], F + ['site/static/css/article.css'], 'hold'),
    ('U1 배포 설정 변경', [A], [v(dek='새')], F + ['.github/workflows/deploy.yml'], 'hold'),
    ('U2 승인 안 된 새 글', [A], [A, v(slug='b')], F, 'hold'),
    ('U2 공개 글 비공개 전환', [A], [v(status='draft')], F, 'hold'),
    ('U3 금지 표현', [A], [v(dek='원금 보장')], F, 'hold'),
    ('U4 광고심의 미판단', [A], [v(ad_review='미판단')], F, 'hold'),
    ('U5 출처 감소', [A], [v(sources=[{'url': 'https://a'}])], F, 'hold'),
    ('U6 보류 표시', [A], [v(dek='새', hold=True)], F, 'hold'),
]
bad = 0
for name, o, n, f, want in CASES:
    r = U.judge(o, n, f)
    ok = r['decision'] == want
    bad += not ok
    print('PASS' if ok else 'FAIL', name, r['decision'], r['reasons'])
sys.exit(1 if bad else 0)
