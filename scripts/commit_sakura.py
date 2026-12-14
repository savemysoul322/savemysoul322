"""Render a sakura-themed GIF from a GitHub contribution calendar."""
import argparse
import json
import math
import os
import random
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont

W, H, N = 900, 224, 100
COLS, ROWS = 53, 7
X, Y, STEP, SIZE = 27, 56, 16, 12
BG, BORDER, TEXT, MUTED = '#191725', '#453044', '#f7c4d7', '#ad90a7'
COLORS = ['#302737', '#583248', '#99516b', '#d77d9d', '#ffc1d6']
ACCENT = '#e7a5bd'


def font(size):
    try:
        return ImageFont.truetype('DejaVuSansMono.ttf', size)
    except OSError:
        return ImageFont.load_default(size=size)


def parse_calendar(calendar):
    weeks = calendar['weeks'][-COLS:]
    grid = [[None] * ROWS for _ in range(COLS - len(weeks))]
    for week in weeks:
        col = [None] * ROWS
        for day in week['contributionDays']:
            row, count = day['weekday'], day['contributionCount']
            if not isinstance(row, int) or not 0 <= row < ROWS:
                raise ValueError('Invalid weekday in GitHub response')
            if not isinstance(count, int) or count < 0:
                raise ValueError('Invalid contribution count in GitHub response')
            col[row] = count
        grid.append(col)
    return grid, sum(n or 0 for col in grid for n in col)


def get_calendar(login, token):
    query = '''query($login: String!) { user(login: $login) {
      contributionsCollection { contributionCalendar {
        weeks { contributionDays { weekday contributionCount } }
      } }
    } }'''
    req = Request('https://api.github.com/graphql',
                  data=json.dumps({'query': query, 'variables': {'login': login}}).encode(),
                  headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json',
                           'User-Agent': 'commit-sakura'}, method='POST')
    with urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    user = (data.get('data') or {}).get('user')
    if data.get('errors') or not user:
        raise RuntimeError('GitHub API did not return a calendar. Check token permissions.')
    return parse_calendar(user['contributionsCollection']['contributionCalendar'])


def demo_calendar():
    rng = random.Random(322)
    grid = [[rng.choice([0, 0, 0, 0, 0, 1, 2, 4, 8]) for _ in range(ROWS)] for _ in range(COLS)]
    return grid, sum(map(sum, grid))


def level(n, peak):
    if not n:
        return 0
    return min(4, max(1, math.ceil(4 * math.log1p(n) / math.log1p(peak))))


def mix(a, b, t):
    a = tuple(bytes.fromhex(a.lstrip('#'))) if isinstance(a, str) else a
    b = tuple(bytes.fromhex(b.lstrip('#'))) if isinstance(b, str) else b
    t = max(0, min(1, t))
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))


def petal(d, x, y, s, a, col):
    shape = [(0,-1),(.48,-.78),(.80,-.3),(.72,.20),(.30,.75),(0,1),(-.38,.55),(-.67,.03),(-.55,-.56)]
    ca, sa = math.cos(a), math.sin(a)
    d.polygon([(x+s*(u*ca-v*sa),y+s*(u*sa+v*ca)) for u,v in shape], fill=col)
    d.line((x,y,x+s*.55*sa,y-s*.55*ca), fill=mix(col,'#ffffff',.4))


def render(grid, total, output, demo=False):
    peak = max(1, *(n or 0 for col in grid for n in col))
    levels = [[level(n, peak) for n in col] for col in grid]
    base = Image.new('RGB', (W,H), BG)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((1,1,W-2,H-2),radius=12,outline=BORDER)
    d.text((25,16),'C O M M I T   S A K U R A',font=font(14),fill=TEXT)
    label = 'DEMO / SAMPLE DATA' if demo else f'{total:,} contributions / displayed year'
    d.text((875,18),label,font=font(11),fill=MUTED,anchor='ra')
    d.line((25,41,875,41),fill=BORDER)
    d.line((25,181,875,181),fill=BORDER)
    d.text((25,194),'PETALS IN THE WIND',font=font(11),fill=ACCENT)
    d.text((748,194),'LESS',font=font(11),fill=MUTED,anchor='ra')
    for i,c in enumerate(COLORS):
        d.rounded_rectangle((758+i*13,193,767+i*13,202),radius=2,fill=c)
    d.text((875,194),'MORE',font=font(11),fill=MUTED,anchor='ra')
    frames=[]
    for f in range(N):
        t=f/N; phase=t*math.tau
        im=base.copy(); d=ImageDraw.Draw(im)
        for c,col in enumerate(levels):
            for r,v in enumerate(col):
                if grid[c][r] is None:
                    continue
                x,y=X+c*STEP,Y+r*STEP
                color=COLORS[v]
                wave=(math.sin(c*.17+r*.41-phase)+1)/2
                if v:
                    color=mix(color,'#ffdde9',.22*wave**4)
                d.rounded_rectangle((x,y,x+SIZE-1,y+SIZE-1),radius=2,fill=color)
        rng=random.Random(301)
        for _ in range(32):
            off=rng.random(); xx=rng.uniform(30,870); speed=rng.choice([1,2]); p=(off+t*speed)%1
            yy=45+p*132; xx=25+(xx-25+45*math.sin(phase*speed+off*6)+p*75)%850
            s=rng.uniform(2.5,5.6); a=phase*speed+off*8
            opacity=min(1,p*9,(1-p)*9)
            col=mix(BG,rng.choice(['#f8a5c2','#f6c1d6','#fbdbe5','#dc749c']),opacity)
            petal(d,xx,yy,s,a,col)
        for k in range(3):
            x=24+k*10; y=172-k*2
            d.line((20,177,x+5,y-7),fill='#b883a1',width=1)
            for j in range(5):
                a=j*math.tau/5
                petal(d,x+5+3*math.sin(a),y-7-3*math.cos(a),2.6,a,'#f3a9c5')
        frames.append(im)
    sample=Image.new('RGB',(W,H*10))
    for i in range(10):
        sample.paste(frames[i*10],(0,i*H))
    pal=sample.quantize(colors=256)
    frames=[im.quantize(palette=pal,dither=Image.Dither.NONE) for im in frames]
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    frames[0].save(output,save_all=True,append_images=frames[1:],duration=80,loop=0,disposal=1,optimize=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--login',default=os.environ.get('GITHUB_REPOSITORY_OWNER'))
    parser.add_argument('--output',default='assets/commit-sakura.gif')
    parser.add_argument('--demo',action='store_true')
    args=parser.parse_args()
    if args.demo:
        grid,total=demo_calendar()
    else:
        token=os.environ.get('GITHUB_TOKEN')
        if not token or not args.login:
            parser.error('GITHUB_TOKEN and --login (or GITHUB_REPOSITORY_OWNER) are required')
        grid,total=get_calendar(args.login,token)
    render(grid,total,args.output,args.demo)
    print(f'Saved {args.output}')


if __name__=='__main__':
    main()
