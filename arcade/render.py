"""Render the GitHub game graph and standalone browser version from recorded results."""
from pathlib import Path
import argparse
import csv
import hashlib
import json

from levels import LEVELS, MOVES, TOTAL, GOAL, fixtures, label, solutions, step
import art

BASE = Path(__file__).resolve().parent


def ledger():
    expected = list(fixtures())
    rows = (BASE/'moves.txt').read_text()
    if rows != ''.join(' '.join(map(str,(tag,*v)))+'\n' for tag,v in expected):
        raise ValueError('different game inputs, rerun arcade/levels.py and replay')
    with (BASE/'moves.tsv').open() as f:
        data = list(csv.DictReader(f,delimiter='\t'))
    output = {}
    for i, ((name, v), result) in enumerate(zip(expected, data, strict=True)):
        if (name != result['case'] or result['op'] != str(v[0]) or
                result['accepted'] != '1' or int(result['cu']) <= 0):
            raise ValueError(f'missing successful VM check for {name}')
        output[name] = dict(line=i+1, cu=int(result['cu']), args=v[:3], after=v[-4:])
    info = json.loads((BASE/'program.json').read_text())
    source = (BASE.parent/'backend/examples/arcade.rt').read_bytes()
    if info['source_sha256'] != hashlib.sha256(source).hexdigest():
        raise ValueError('Rattle source changed. Replay the program first.')
    return output


def page(score, results):
    at = '' if score == 7 else '../'
    root = at + '../'
    def route(n):
        return at + ('README.md' if n == 7 else f'boards/{n:02}.md')
    other = TOTAL-score
    nav = (f'[Lean × Rattle]({root}README.md)  /  [Arcade]({at}README.md)  ·  '
           f'[Challenges]({at}guide.md)  ·  [Compute quiz]({at}benchmarks.md)')
    h = [nav,'',f'![Byte has {score} points. Nibble has {other}.]({at}assets/{score:02}.svg)','']
    if score == GOAL:
        h += ['## Perfect split!', '', 'Six points each. All twelve accounted for.', '',
              'How many passes did it take? Here are three routes to try.', '']
        for title,start,n in LEVELS:
            seq, = solutions(start,n)
            answer = ' → '.join(map(str,seq))
            h += [f'<details><summary>{title} · Start at {start} and {TOTAL-start} · {n} passes</summary>',
                  '',f'**{answer}** · [Try this board]({route(start)})','','</details>','']
        h += [f'[Try the longest route]({route(12)}) · [See the Rattle code]({root}backend/examples/arcade.rt) · '
              f'[Guess the compute cost]({at}benchmarks.md)']
    else:
        src, dst = ('Byte','Nibble') if score > GOAL else ('Nibble','Byte')
        links = []
        for amount, name in zip(MOVES, ('two','three')):
            target = route(step(score,amount))
            links.append(f'<a href="{target}"><img width="39%" src="{at}assets/{name}.svg" alt="Pass {amount} points"></a>')
        h += ['<p align="center">',' &nbsp; '.join(links),'</p>','',
              f'**{src} passes to {dst}.** The player with more points always gives away 2 or 3. Get them to six each.','']
        if score == 7:
            h += ['Can you do it in **two moves**? Pick a button above. Each one opens the next board right here on GitHub.','']
        h += [f'[Restart]({route(7)}) · [10–2 challenge]({route(10)}) · [12–0 challenge]({route(12)})','',
              '<details><summary>Peek at both outcomes and their Solana compute costs</summary>','',
              '| Move | Byte after | Nibble after | LiteSVM |','|---|---:|---:|---:|']
        for amt in MOVES:
            n = step(score,amt)
            v = results[label(score,amt)]
            h.append(f'| Pass {amt} | {n} | {TOTAL-n} | [{v["cu"]} CU]({at}moves.tsv#L{v["line"]+1}) |')
        h += ['',f'The [Rattle program]({root}backend/examples/arcade.rt) sees the sender first. '
              f'The [test harness]({root}backend/vm/README.md) tried each move with both signatures, '
              'then with each signature missing. Both scores stayed unchanged when a signature was missing.',
              '','</details>', '',
              f'Local simulation · [How this works]({at}guide.md) · No wallet or network transaction']
    return '\n'.join(h)+'\n'


def files():
    receipts = ledger()
    yield 'assets/header.svg', art.hero()
    for action,ink,title in (('two',art.CYAN,'PASS 2'), ('three',art.GOLD,'PASS 3'),
                             ('play',art.MINT,'PLAY >'),('quiz',art.GOLD,'QUIZ >'),('build',art.CYAN,'BUILD >')):
        yield f'assets/{action}.svg', art.button(title,ink)
    for n in range(TOTAL+1):
        yield f'assets/{n:02}.svg', art.board(n)
        yield ('README.md' if n == 7 else f'boards/{n:02}.md'), page(n, receipts)
    scene = art.board(7)
    markup = (BASE/'browser.in').read_text()
    graph = {s:{a:dict(next=step(s,a),**receipts[label(s,a)]) for a in MOVES}
             for s in range(13) if s != GOAL}
    # Reuse static sky, sprites and SVG definitions across every score.
    frames = [art.board(n) for n in range(TOTAL+1)]
    prefix = scene[:scene.index('</g>\n')+5]
    for frame in frames:
        if frame.split('</title>',1)[1].split('</g>\n',1)[0] != prefix.split('</title>',1)[1].split('</g>\n',1)[0]:
            raise ValueError('inconsistent frame background')
    background = prefix.split('<title>')[0]+'<title>Pass the Points</title>'+prefix.split('</title>')[1]
    suffixes = [s.split('</g>\n',1)[1].rsplit('</svg>',1)[0] for s in frames]
    markup = markup.replace('<!--SCENE-->',background+'<g id="frame"></g></svg>')
    for key, value in [('LEVELS',LEVELS),('FRAMES',suffixes),('GRAPH',graph)]:
        markup = markup.replace('__'+key+'__',json.dumps(value,separators=(',',':')))
    yield 'play.html', markup


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    for name, body in files():
        path = BASE/name
        if args.check:
            if not path.is_file() or path.read_text() != body:
                raise SystemExit(f'Regenerate {name} with python3 -B arcade/render.py')
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(body)


if __name__ == '__main__':
    main()
