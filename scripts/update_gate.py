"""공개 글 수정분 배포 관문. 사용: python3 scripts/update_gate.py --base <운영 커밋> [--head HEAD]

운영에 올라간 커밋(base)과 현재 커밋(head)을 비교해 '이미 공개된 글의 수정'만 있을 때 배포를 허용합니다.
결과(decision): none 바뀐 공개 글 없음 / deploy 배포 가능 / hold 사람 확인 필요

  U1 범위   글 원본·생성 화면·문서 외 파일(디자인·코드·설정)이 바뀌면 보류
  U2 대상   자동 게시 관문을 거치지 않은 새 공개 글, 공개 글의 삭제·비공개 전환은 보류
  U3 표현   수정된 글에 금지 표현(G4)이 있으면 보류
  U4 심의   수정된 글의 ad_review 가 '해당 없음'으로 시작하지 않거나 '미판단'이면 보류
  U5 출처   URL 출처 3개 미만이 되면 보류 (수정 전보다 줄어든 경우만)
  U6 보류   hold 표시가 있으면 보류
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
_s = importlib.util.spec_from_file_location('gate', ROOT / 'scripts' / 'publish_gate.py')
G = importlib.util.module_from_spec(_s)
_s.loader.exec_module(G)

ALLOWED = re.compile(r'^(content/|docs/|site/intelligence/[a-z0-9-]+\.html$|site/(intelligence|index|corporate)\.html$|site/(llms\.txt|rss\.xml|sitemap\.xml)$)')


def public(arts):
    return {a['slug']: a for a in arts if a.get('status', 'published') == 'published'}


def urls(a):
    return [s for s in a.get('sources', []) if s.get('url')]


def judge(old_arts, new_arts, files):
    old, new = public(old_arts), public(new_arts)
    changed = sorted(s for s in new if s in old and new[s] != old[s])
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    why = []
    other = [f for f in files if not ALLOWED.match(f)]
    if not (changed or added or removed):
        return {'decision': 'none', 'changed': [], 'added': [], 'reasons': []}
    if other:
        why.append(f'U1 글 외 파일 변경 {other[:8]}')
    unapproved = [s for s in added if not new[s].get('auto_published')]
    if unapproved:
        why.append(f'U2 관문을 거치지 않은 새 공개 글 {unapproved}')
    if removed:
        why.append(f'U2 공개 글 삭제·비공개 {removed}')
    for s in changed + added:
        a = new[s]
        hits = [p for p in G.BANNED if re.search(p, G.text_of(a))]
        if hits:
            why.append(f'U3 {s} 금지 표현 {hits}')
        ad = a.get('ad_review', '')
        if not ad.startswith('해당 없음') or '미판단' in ad:
            why.append(f'U4 {s} 광고심의 판단 확인 필요')
        n = len(urls(a))
        if n < 3 and (s not in old or n < len(urls(old[s]))):
            why.append(f'U5 {s} URL 출처 {n}개')
        if a.get('hold'):
            why.append(f'U6 {s} hold 표시')
    return {'decision': 'hold' if why else 'deploy', 'changed': changed, 'added': added, 'reasons': why}


def git(*args):
    return subprocess.run(['git', '-c', 'core.quotePath=false', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def arts_at(rev):
    ns = {}
    exec(compile(git('show', f'{rev}:content/insights.py'), rev, 'exec'), ns)
    return ns['ARTICLES']


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--base', required=True)
    p.add_argument('--head', default='HEAD')
    o = p.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', o.base):
        r = {'decision': 'hold', 'changed': [], 'added': [], 'reasons': ['운영 커밋 번호를 읽지 못함 — deploy 워크플로를 한 번 수동 실행하세요']}
    elif subprocess.run(['git', 'merge-base', '--is-ancestor', o.base, o.head], cwd=ROOT, capture_output=True).returncode:
        r = {'decision': 'hold', 'changed': [], 'added': [], 'reasons': [f'운영 커밋 {o.base[:7]} 이 현재 브랜치 이력에 없음']}
    else:
        r = judge(arts_at(o.base), arts_at(o.head), git('diff', '--name-only', o.base, o.head).split('\n')[:-1])
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f"decision={r['decision']}\nslugs={' '.join(r['changed'] + r['added'])}\n")


if __name__ == '__main__':
    main()
