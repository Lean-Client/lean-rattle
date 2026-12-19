"""Original pixel sprites and scenery. Render as standalone GitHub-friendly SVG."""
import random
from html import escape
from itertools import groupby

DARK = '#10112d'
ICE = '#f6f5ff'
CYAN = '#65e8ff'
MINT = '#81f7af'
GOLD = '#ffde85'

# Five-column bitmap lettering. Keep the title and score in the pixel grid.
GLYPH = {
    'A':'0e11111f111111', 'B':'1e11111e11111e', 'C':'0f10101010100f',
    'D':'1e11111111111e', 'E':'1f10101e10101f', 'F':'1f10101e101010',
    'G':'0f10101711110f', 'H':'1111111f111111', 'I':'1f04040404041f',
    'J':'0702020202120c', 'K':'11121418141211', 'L':'1010101010101f',
    'M':'111b1515111111', 'N':'11191513111111', 'O':'0e11111111110e',
    'P':'1e11111e101010', 'Q':'0e11111115120d', 'R':'1e11111e141211',
    'S':'0f10100e01011e', 'T':'1f040404040404', 'U':'1111111111110e',
    'V':'11111111110a04', 'W':'1111111515150a', 'X':'11110a040a1111',
    'Y':'11110a04040404', 'Z':'1f01020408101f', '×':'0000110a040a11',
    '0':'0e11131519110e','1':'040c040404040e','2':'1e01010e10101f',
    '3':'1e01010e01011e','4':'02060a121f0202','5':'1f10101e01011e',
    '6':'0e10101e11110e','7':'1f010204080808','8':'0e11110e11110e',
    '9':'0e11110f01010e','!':'04040404040004','+':'0004041f040400',
    ' ':'00000000000000','>':'00100804081000',
}

# Byte, a little walking computer with a glowing antenna.
BYTE = """
         ooo
        oywyo
        oyyyo
         ooo
          o
       ooooooo
    oootttttttooo
   otwwwwwwwwtttso
  otwtttttttttttsso
  ottooooooooooosso
 ootobbddddddddboosoo
ototobdddddddddbostoso
owotodddccdddccdoswoso
ototodddwwdddwwdostoso
 osoooddccdddccdoosoo
  osooppddddddpposso
  otsooooooooooosso
   ossstttttttssso
    ooosssssssooo
    osottttttsoooo
  oottotwwwwtsottoo
 otwwtotbyybtsooowo
 ottsootbyybtsootto
  oooossssssssoooo
     oooosoooo
     osso  osso
   oottto  otttoo
   osssso  osssso
   oooooo  oooooo
"""
# Nibble, a rattlesnake with a striped tail.
NIBBLE = """
       ooooooooo
     oogggggggggo
    ogwwwwhlhhgggo
   ogwlhhhhlhhgggo
  oghhhhhhhhhhggggo
  oghhhhhhoohhhggso
 oghhhhhhowwohhggso
 oghhhhhhowwohhggso
oghhhhhhhoooohhgso
oghhhohhhhhhpppgso
oghhhhhhhhhhppggso
 ohhhhhhhhhhhggso
  ooooooooooggso
pppooyyyyyyhggso
p    ooooyyhggso        oo
        oyyhggso       oyo
       oyyyhggso      oyyo
       oyyhhggso     oooo
      oyyhhgggso    oyyyo
    oooohhggggoooooooyyo
  ooghhhoooogghhhggsooo
 oghlhhggggggghhhgggggo
 ohhhhsggssggggsgggssso
  ooggghhhhhhhhhhhhgoo
 ogghhhhhhggghhggggggso
 oghhhhhgggggsggggsssso
  oosssssssssssssssooo
    oooooooooooooo
"""
GEM = """
    ooo
   oywyo
  oywwyyo
 oywwyyyy o
oyywyyaaaao
 oyyyaaaao
  oyyaaao
   oyaao
    ooo
""".replace('yyyy o','yyyyo')
PALETTE = dict(o='#10102c', y=GOLD, w=ICE, t='#549cff', b='#31498a', d='#161a49',
               c=CYAN, s='#30479d', p='#ff90aa', g='#31ba88', h=MINT, l='#c7ffe1', a='#f07c55')


def rect(x, y, w, h, color, attrs=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" {attrs}/>'


def letters(text, x, y, size, color=ICE, center=False, shadow=True):
    if center:
        x -= ((len(text)*6-1)*size)//2
    ink = []
    for j, c in enumerate(text):
        for i, line in enumerate(bytes.fromhex(GLYPH[c])):
            for n in range(5):
                if line & (1 << (4-n)):
                    ink.append(f'M{j*6+n} {i}h1v1h-1Z')
    path = ''.join(ink)
    under = f'<path d="{path}" fill="{DARK}" transform="translate(0 1)"/>' if shadow else ''
    return f'<g transform="translate({x} {y}) scale({size})">{under}<path fill="{color}" d="{path}"/></g>'


def text(words, x, y, size=24, color=ICE, anchor='middle', space=1):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-family="ui-monospace, '
            f'DejaVu Sans Mono, monospace" font-size="{size}" font-weight="bold" letter-spacing="{space}">'
            f'{escape(words)}</text>')


def sprite(source, x, base, scale, cls):
    colors = {}
    palette = dict(PALETTE)
    if source == NIBBLE:
        palette['s'] = '#197567'
    lines = source.strip('\n').splitlines()
    for j, line in enumerate(lines):
        i = 0
        for key, run in groupby(line):
            n = len(list(run))
            if key != ' ':
                colors.setdefault(palette[key], []).append(f'M{i} {j}h{n}v1h-{n}Z')
            i += n
    body = ''.join(f'<path d="{"".join(data)}" fill="{ink}"/>' for ink, data in colors.items())
    return (f'<g transform="translate({x} {base-len(lines)*scale}) scale({scale})">'
            f'<g class="{cls}">{body}</g></g>')


def start(title, w=1200, h=360):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">',
            f'<title>{escape(title)}</title>', '''<defs>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
<stop stop-color="#100f2e"/><stop offset=".47" stop-color="#27205d"/>
<stop offset=".80" stop-color="#874486"/><stop offset="1" stop-color="#f28689"/>
</linearGradient>
<linearGradient id="sun" x1="0" y1="0" x2="0" y2="1">
<stop stop-color="#fff4ad"/><stop offset=".4" stop-color="#ffbd6b"/><stop offset="1" stop-color="#f47498"/>
</linearGradient>
</defs>
<style>
@media(prefers-reduced-motion:no-preference){
.gem{animation:float 2.3s ease-in-out infinite}
.sparkle{animation:twinkle 3s ease-in-out infinite}
.flicker{animation:twinkle 3s 1s ease-in-out infinite}
@keyframes twinkle{0%,100%{opacity:.25}50%{opacity:1}}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-1.7px)}}
}
</style>''']


def landscape(x, y, radius, ground):
    rng = random.Random(488)
    out = [rect(0,0,1200,360,'url(#sky)')]
    out.append('<g shape-rendering="crispEdges">')
    for k in range(88):
        px, py = rng.randrange(3,297)*4, rng.randrange(5,63)*4
        if ((y == 228 and py < 186 and any(abs(px-s)<145 for s in (246,600,954))) or
                (y != 228 and px < 770 and 43 < py < 247)):
            continue
        size = rng.choice((2,2,3,4))
        out.append(rect(px,py,size,size,rng.choice(('#665aa1','#6767aa','#9e83ce')),
                        'class="sparkle"' if k%2 else 'class="flicker"'))
    for px,py in [(45,56),(736,82),(1120,54),(898,44),(550,68),(155,163),(1000,116),(626,155),(483,196)]:
        if (y == 228 and abs(px-600)<310 and py<130) or (y == 228 and abs(px-954)<128 and py<155):
            continue
        if y != 228 and 65<px<775 and py>65:
            continue
        out.append(f'<path class="sparkle" d="M{px-8} {py-2}h6v-6h4v6h6v4h-6v6h-4v-6h-6z" fill="#ffedbf"/>')
    out.append(f'<circle cx="{x}" cy="{y}" r="{radius+12}" fill="#f878aa" opacity=".10"/>')
    out.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="url(#sun)"/>')
    for i in range(6):
        out.append(rect(x-radius-2,y+8+15*i,2*radius+4,i+2,'#7c4483'))
    for px,py in [(x-170,y+18),(x+96,y-5),(48,244),(714,228),(1076,195)]:
        out.append(f'<path d="M{px} {py}h38v-5h40v-6h31v6h15v5h36v4H{px}z" fill="#f6a7aa" opacity=".38"/>')
    # Two bands of stepped peaks, then a layer of dark, low mesas.
    for row,(base,color,shade) in enumerate(((ground-14,'#58346f','#704680'),(ground+18,'#342661','#482e70'))):
        for px in range(-32+row*60,1240,144):
            height = rng.randint(7,15)*6
            steps = height//6
            out.append(f'<path fill="{color}" d="M{px-height+6} {base}'+
                       'v-6h6'*steps+'h6'+'v6h6'*steps+'Z"/>')
            out.append(f'<path fill="{shade}" d="M{px-height+6} {base}'+
                       'v-6h6'*steps+f'v{height}Z"/>')
    for i in range(0,1200,32):
        height = rng.randrange(2,10)*4
        out.append(rect(i,ground-height,32,height,'#211e4d'))
        if i % 96 == 0:
            out.append(rect(i+10,ground-height-14,5,18,'#211e4d'))
            out.append(rect(i+10,ground-height-17,5,4,'#f099a8'))
    out += [rect(0,ground,1200,360-ground,DARK),rect(0,ground,1200,5,'#a697ed'),
            rect(0,ground+5,1200,7,'#514292')]
    for i in range(0,1200,12):
        out.append(rect(i,ground+12,12,rng.randint(0,4)*4,'#2a2458'))
    out.append('</g>')
    return out


def hero():
    out = start('Lean × Rattle · Build for Solana')
    out += landscape(924,183,101,298)
    out += [rect(0,0,1200,360,'#0d0c2c','opacity=".13"'),
            text('LEAN CLIENT  /  SOLANA',72,72,19,CYAN,'start',4),
            letters('LEAN',70,110,10),letters('×',332,102,9,GOLD),
            letters('RATTLE',412,110,10,MINT),
            text('From Rattle source to Solana bytecode',73,239,25,ICE,'start',0),
            sprite(BYTE,776,298,6,'byte'),sprite(NIBBLE,982,298,6,'nibble'),
            sprite(GEM,907,113,6,'gem'),'</svg>']
    return '\n'.join(out)+'\n'


def board(score):
    right = 12 - score
    win = score == right
    out = start(f'Byte {score} · Nibble {right} · '+('Perfect split!' if win else 'Make it six each'))
    out += landscape(600,228,78,305)
    for x, name, n, ink in [(246,'BYTE',score,CYAN),(954,'NIBBLE',right,MINT)]:
        out += [letters(name,x,29,5,ink,center=True),
                letters(str(n),x,85,8,center=True),
                rect(x-144,158,290,26,DARK)]
        for j in range(12):
            out.append(rect(x-139+j*24,163,19,16,ink if j<n else '#3f356e'))
    out += [sprite(BYTE,198,305,4,'byte'),sprite(NIBBLE,900,305,4,'nibble')]
    if win:
        out += [letters('PERFECT!',600,44,6,GOLD,True), sprite(GEM,544,260,10,'gem')]
    else:
        out += [text('GOAL   6 + 6',600,67,26,GOLD),sprite(GEM,566,218,6,'gem'),
                text(('BYTE' if score>6 else 'NIBBLE')+' MOVES',600,343,22,ICE)]
    out.append('</svg>')
    return '\n'.join(out)+'\n'


def button(label, color):
    out = start(label,340,80)
    out += [f'<path d="M12 0H328V6H334V12H340V68H334V74H328V80H12V74H6V68H0V12H6V6H12Z" fill="{DARK}"/>',
            f'<path d="M14 5H326V11H334V60H326V68H14V60H6V11H14Z" fill="{color}"/>',
            rect(16,6,308,5,'#fff','opacity=".48"'),letters(label,170,23,4,DARK,True,False),'</svg>']
    return '\n'.join(out)+'\n'
