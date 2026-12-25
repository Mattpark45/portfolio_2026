"""콘텐츠 세일즈 품질검수. 사용: python3 scripts/content_qa.py [<slug>] [--json]

글마다 내부 메타데이터(content/sales_meta.py)를 점검하고 100점 평가와 누적 포트폴리오를 보여 줍니다.
점수는 검수자(사람 또는 예약 작업)가 근거와 함께 매기고, 이 스크립트는 형식을 확인한 뒤 글에서 셀 수 있는 사실로 상한을 겁니다.
법규·개인정보·심의는 점수에 넣지 않고 따로 PASS/HOLD 로 봅니다. 점수가 높아도 HOLD 를 풀지 못합니다.

자동 게시 관문 G12 (publish_gate.py): 2026-12-26 이후 예약한 글은 85점 이상이고 HOLD 가 없어야 게시됩니다.
그 전에 예약된 글은 경고만 남깁니다.
"""
import datetime
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PASS, FIX = 85, 70
G12_FROM = '2026-12-26 00:00'  # 이 시각(KST) 이후 scheduled_at 인 글부터 G12 적용
RUBRIC = {'demand': (15, '고객·검색수요'), 'insight': (15, '문제·인사이트'), 'evidence': (15, '전문성·근거'),
          'economics': (15, '경제성·대안'), 'objection': (10, '반론·망설임'), 'experience': (10, '경험·차별성'),
          'readability': (10, '가독성'), 'next': (10, '다음 행동')}
PURPOSES = {'discover': ('문제 발견·검색수요', 25), 'criteria': ('전문지식·판단기준', 20), 'compare': ('솔루션·대안·경제성', 20),
            'objection': ('반론·구매 망설임', 15), 'proof': ('경험·사례·전문성', 15), 'service': ('서비스·프로그램 안내', 5)}
STAGES = {'aware', 'consider', 'decide'}
OBJECTIONS = {'price', 'need', 'trust', 'fit', 'timing', 'authority', 'switching', 'incumbent', 'information'}
METHODS = {'SPIN', 'Gap', 'Challenger', 'Value', 'TrustedAdvisor', 'JOLT', 'Sandler', 'MEDDPICC', 'Storyselling', 'Referral'}
TEXT = ['intent', 'goal', 'gap', 'impact', 'residual', 'next_action', 'kpi']
PRIVATE = re.compile(r'01[016789][-\s]?\d{3,4}[-\s]?\d{4}|[\w.+-]+@[\w-]+\.\w+|(주식회사|㈜|\(주\))\s*\w')


def module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def load_meta():
    return module('sales_meta', ROOT / 'content' / 'sales_meta.py').META


def problems(m):
    """메타데이터 형식 오류 목록."""
    if not m:
        return ['메타데이터 없음 (content/sales_meta.py)']
    out = [f'{k} 비어 있음' for k in TEXT if not str(m.get(k) or '').strip()]
    if m.get('purpose') not in PURPOSES:
        out.append(f'purpose 는 {list(PURPOSES)} 중 하나')
    if m.get('stage') not in STAGES:
        out.append(f'stage 는 {sorted(STAGES)} 중 하나')
    obs = m.get('objections') or []
    if not obs:
        out.append('objections 비어 있음')
    for o in obs:
        if o.get('type') not in OBJECTIONS or o.get('source') not in ('field', 'hypothesis') or not o.get('text'):
            out.append(f'objections 형식 오류 {o}')
    ms = m.get('method') or []
    if len(ms) > 2 or set(ms) - METHODS:
        out.append('method 는 목록에 있는 것으로 2개까지')
    if PRIVATE.search(json.dumps(m, ensure_ascii=False)):
        out.append('연락처·회사명으로 보이는 내용 (공개 저장소)')
    qa = m.get('qa') or {}
    if not qa.get('by') or not qa.get('date'):
        out.append('qa 검수자·날짜 없음')
    for k, (full, name) in RUBRIC.items():
        v = (qa.get('scores') or {}).get(k)
        if not (isinstance(v, (list, tuple)) and len(v) == 2 and type(v[0]) in (int, float) and 0 <= v[0] <= full and str(v[1]).strip()):
            out.append(f'qa.{k}({name}) 는 [0~{full}점, 근거] 형식')
    return out


def caps(a, m, primary):
    """글에서 셀 수 있는 사실로 정하는 항목별 상한: {항목: (상한, 이유)}."""
    c = {}
    urls = [s['url'] for s in a.get('sources', []) if s.get('url')]
    if len(urls) < 3 or not any(primary.match(u) for u in urls):
        c['evidence'] = (8, 'URL 출처 3개 또는 공공·공식 출처 부족')
    elif not a.get('unknowns'):
        c['evidence'] = (10, '확인하지 못한 것을 밝히지 않음')
    opts = a.get('options') or []
    if len(opts) < 3 or not any(o.get('no_action') for o in opts):
        c['economics'] = (7, '선택지 3개 미만이거나 무조치 비교 없음')
    elif str(m.get('impact', '')).startswith('UNKNOWN'):
        c['economics'] = (11, '돈에 미치는 영향을 계산하지 못함')
    if not a.get('counter'):
        c['objection'] = (4, '본문에 반론 없음')
    elif not any(o.get('source') == 'field' for o in m.get('objections') or []):
        c['objection'] = (8, '망설임이 모두 추정 (실제로 들은 말 없음)')
    e = a.get('experience') or {}
    if not (e.get('text') and e.get('consent') is True):
        c['experience'] = (6, '공개 허락된 실제 경험 없음')
    if len(a.get('summary', [])) > 4 or any(len(x) > 180 for x in a.get('summary', [])):
        c['readability'] = (7, '요약이 4줄을 넘거나 한 줄이 180자 초과')
    return c


def compliance(a, gate):
    """점수와 별개인 필수 통과 조건. 비어 있으면 PASS."""
    why = []
    hits = [p for p in gate.BANNED if re.search(p, gate.text_of(a))]
    if hits:
        why.append(f'금지 표현 {hits}')
    ad = a.get('ad_review', '')
    if not ad.startswith('해당 없음') or '미판단' in ad or gate.AD_TEMPLATE in ad:
        why.append('광고심의 판단 필요')
    if a.get('category') not in gate.AUTO_CATEGORIES:
        why.append('사람 승인 필요 분야')
    e = a.get('experience') or {}
    if e.get('text') and e.get('consent') is not True:
        why.append('경험 문단 공개 허락 없음')
    return why


def evaluate(a, m, gate):
    bad = problems(m)
    hold = compliance(a, gate)
    r = {'slug': a['slug'], 'problems': bad, 'hold': hold, 'score': None, 'grade': '미검수', 'items': {}}
    if bad:
        return r
    lim = caps(a, m, gate.PRIMARY)
    total = 0
    for k, (full, _) in RUBRIC.items():
        given, reason = m['qa']['scores'][k]
        cap, why = lim.get(k, (full, ''))
        got = min(given, cap)
        total += got
        r['items'][k] = {'score': got, 'given': given, 'reason': reason, 'cap': why if given > cap else ''}
    r['score'] = total
    r['grade'] = '발행 후보' if total >= PASS else '보완' if total >= FIX else '재작성'
    return r


def gate_reasons(a, m, gate):
    """관문 G12 사유. 빈 목록이면 통과."""
    r = evaluate(a, m, gate)
    if r['problems']:
        return [f"G12 품질검수 미완료: {'; '.join(r['problems'][:4])}"]
    out = []
    if r['score'] < PASS:
        low = sorted(r['items'].items(), key=lambda x: x[1]['score'] / RUBRIC[x[0]][0])[:3]
        out.append(f"G12 품질 {r['score']:g}점 ({r['grade']}, 기준 {PASS}) — 낮은 항목 {[RUBRIC[k][1] for k, _ in low]}")
    if r['hold']:
        out.append(f"G12 필수 조건 미통과 {r['hold']}")
    return out


def applies(a):
    """G12 차단 대상 여부. 적용일 이후 예약했거나 예약 시각을 적지 않은 글."""
    try:
        at = datetime.datetime.strptime(a.get('scheduled_at', ''), '%Y-%m-%d %H:%M')
    except (ValueError, TypeError):
        return True
    return at >= datetime.datetime.strptime(G12_FROM, '%Y-%m-%d %H:%M')


def portfolio(arts, meta):
    pub = [a for a in arts if a.get('status', 'published') == 'published']
    known = [a for a in pub if (meta.get(a['slug']) or {}).get('purpose') in PURPOSES]
    n = len(known)
    rows = []
    for k, (name, target) in PURPOSES.items():
        c = sum(meta[a['slug']]['purpose'] == k for a in known)
        rows.append({'purpose': k, 'name': name, 'count': c, 'share': round(100 * c / n) if n else None, 'target': target})
    return {'published': len(pub), 'classified': n, 'rows': rows}


def main():
    gate = module('gate', ROOT / 'scripts' / 'publish_gate.py')
    arts, meta = gate.load(), load_meta()
    only = [x for x in sys.argv[1:] if not x.startswith('-')]
    stray = sorted(set(meta) - {a['slug'] for a in arts})
    miss = sorted(set(only) - {a['slug'] for a in arts})
    if stray or miss:
        sys.exit(f'글 원본에 없는 slug: {stray + miss}')
    # 분류(purpose)만 적은 지난 글은 검수 대상에서 빼고, 이름을 직접 주면 보여 줌
    pick = [a for a in arts if (a['slug'] in only if only else a.get('status', 'published') != 'published' or (meta.get(a['slug']) or {}).get('qa'))]
    res = [evaluate(a, meta.get(a['slug']), gate) for a in pick]
    port = portfolio(arts, meta)
    if '--json' in sys.argv:
        print(json.dumps({'articles': res, 'portfolio': port}, ensure_ascii=False, indent=1))
        return
    for r in res:
        print(f"\n{r['slug']}: {r['grade']}" + (f" {r['score']:g}점" if r['score'] is not None else '') + f" · 필수 조건 {'HOLD ' + '; '.join(r['hold']) if r['hold'] else 'PASS'}")
        if r['problems']:
            print('  채울 것:', '; '.join(r['problems']))
        for k, i in r['items'].items():
            print(f"  {RUBRIC[k][1]} {i['score']:g}/{RUBRIC[k][0]}" + (f" (검수자 {i['given']:g}점 → 상한: {i['cap']})" if i['cap'] else '') + f" — {i['reason']}")
    print(f"\n누적 포트폴리오: 공개 {port['published']}편 중 분류 {port['classified']}편 (목표는 초기 가설, 하루 할당량 아님)")
    for r in port['rows']:
        print(f"  {r['name']}: {r['count']}편 {'-' if r['share'] is None else r['share']}% / 목표 {r['target']}%")
    print('성과(문의·상담·계약·수금): UNKNOWN — 이 저장소에서는 재지 않음. Notion P04 [90]·P06 리드 대장에서 확인')


if __name__ == '__main__':
    main()
