#!/usr/bin/env python3
"""REDLINE V3 — original, self-contained image-based GitHub README renderer.

Usage: python scripts/redline_v3.py --refresh
       python scripts/redline_v3.py --photo /path/to/photo.jpg
       python scripts/redline_v3.py --offline
       python scripts/redline_v3.py --demo --output /tmp/redline-demo
Requires Pillow and DejaVu fonts. All network reads are public GitHub endpoints.
"""
from __future__ import annotations
import argparse, datetime as dt, io, json, math, os, random, re, shutil, tempfile
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlparse, urlencode
from urllib.error import HTTPError
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/redline-v3'
CONFIG = ROOT / 'redline-v3.json'
W = 1200
# Two chromatic anchors: Arctic White and glowing red. Transparent canvas.
# A light-theme variant substitutes black typography for white, preserving contrast.
TRANSPARENT=(0,0,0,0)
def set_theme(light=False):
    global RED,HOT,WHITE,MUTED,BORDER,HALO,EMPTY,EMPTY_PENDING,LEVELS,MATTE,BRIGHT
    RED=(211,12,36) if light else (255,48,65)
    HOT=(225,29,49) if light else (255,100,108)
    WHITE=(18,18,18) if light else (242,248,252)
    MUTED=(65,65,65) if light else (216,220,224)
    BORDER=(172,87,96) if light else (109,25,36)
    HALO=(244,198,200) if light else (81,13,23)
    EMPTY=(247,228,229) if light else (52,15,22)
    EMPTY_PENDING=(251,240,241) if light else (35,10,15)
    MATTE=(255,255,255) if light else (0,0,0)
    BRIGHT=(255,110,115) if light else (255,198,202)
    LEVELS=[(212,136,140),(180,76,82),(179,20,39),(211,12,36),(225,29,49),(120,5,19)] if light else [(84,13,23),(135,22,34),(196,28,46),(255,48,65),(255,105,111),(255,223,226)]
set_theme()
FONTDIR = Path('/usr/share/fonts/truetype/dejavu')
MONO = FONTDIR / 'DejaVuSansMono.ttf'; MONOB = FONTDIR / 'DejaVuSansMono-Bold.ttf'
SANS = FONTDIR / 'DejaVuSans.ttf'; BOLD = FONTDIR / 'DejaVuSans-Bold.ttf'
from functools import lru_cache
@lru_cache(None)
def f(size, kind='mono'):
    return ImageFont.truetype(str({'mono': MONO, 'monob': MONOB, 'sans': SANS, 'bold': BOLD}[kind]), size)

def text(d,x,y,s,size=18,color=None,kind='mono',anchor='lt'):
    d.text((x,y), str(s), font=f(size,kind), fill=WHITE if color is None else color, anchor=anchor)

def mix(a,b,t):
    return tuple(round(x+(y-x)*max(0,min(1,t))) for x,y in zip(a,b))

def base(h):
    im=Image.new('RGBA',(W,h),TRANSPARENT); d=ImageDraw.Draw(im)
    # A short red edge marker; leave the actual GitHub background visible.
    d.rounded_rectangle((2,12,6,min(64,h-12)),radius=2,fill=RED)
    return im

def rule(d,y):
    d.line((34,y,W-34,y),fill=BORDER,width=1)

def panel(d,box,outline=None,r=12):
    d.rounded_rectangle(box,radius=r,outline=BORDER if outline is None else outline,width=2)

def glow(d,x,y,c=None,r=5):
    c=RED if c is None else c
    d.ellipse((x-r*2,y-r*2,x+r*2,y+r*2),fill=HALO)
    d.ellipse((x-r,y-r,x+r,y+r),fill=c)

def clip_text(value,maxlen):
    return value if len(value)<=maxlen else value[:maxlen-1]+'…'

# Fixed glyph geometry. Every ASCII cell receives an absolute pixel coordinate.
COLS, ROWS=44,24
CELL_W,CELL_H=7,11
RAMP=' .,:;irsXA253hMHGS#9B&@'
def ascii_cells(photo: Image.Image):
    photo=ImageOps.exif_transpose(photo).convert('RGB')
    # Cell ratio accounts for the taller character cell, so faces are not squeezed.
    # Keep a portrait's square source centered; fit to physical aspect of ASCII grid.
    crop=ImageOps.fit(photo,(COLS*CELL_W,ROWS*CELL_H),method=Image.Resampling.LANCZOS,centering=(.5,.43))
    gray=ImageOps.autocontrast(ImageOps.grayscale(crop),cutoff=1)
    sample=gray.resize((COLS,ROWS),Image.Resampling.LANCZOS)
    return [[sample.getpixel((c,r)) for c in range(COLS)] for r in range(ROWS)]

def demo_cells():
    # Abstract optical target; intentionally not a portrait of Rahul.
    out=[]
    for r in range(ROWS):
        row=[]
        for c in range(COLS):
            x=(c-(COLS-1)/2)*CELL_W; y=(r-(ROWS-1)/2)*CELL_H
            rad=math.hypot(x,y)
            if abs(rad-104)<7 or abs(rad-68)<6 or abs(rad-32)<5: n=145
            elif abs(x)<4 or abs(y)<5: n=70
            elif abs(x-y*1.2)<5 and x>0: n=240
            elif rad<11: n=255
            elif (c*13+r*7)%17==0: n=28
            else:n=5
            row.append(n)
        out.append(row)
    return out

GLYPHS={
'A':["01110","10001","10001","11111","10001","10001","10001"],
'R':["11110","10001","10001","11110","10100","10010","10001"],
'H':["10001","10001","10001","11111","10001","10001","10001"],
'U':["10001","10001","10001","10001","10001","10001","01110"],
'L':["10000","10000","10000","10000","10000","10000","11111"],
'C':["01111","10000","10000","10000","10000","10000","01111"],
'D':["11110","10001","10001","10001","10001","10001","11110"],
'I':["11111","00100","00100","00100","00100","00100","11111"],
}
def name_pixels(d,word,x,y,step,frame):
    scan= (frame%48)/47
    for i,ch in enumerate(word):
        for r,row in enumerate(GLYPHS[ch]):
            for c,on in enumerate(row):
                xx=x+(i*6+c)*step; yy=y+r*step
                if on=='1':
                    basecolor=mix(RED,HOT,(i+r*.35)/max(1,len(word)+2))
                    progress=(i*6+c)/max(1,len(word)*6-1)
                    highlight=max(0,1-abs(progress-scan)*8)
                    col=mix(basecolor,BRIGHT,highlight*.95)
                    d.rounded_rectangle((xx-1,yy-1,xx+step-2,yy+step-2),radius=3,fill=HALO)
                    d.rounded_rectangle((xx,yy,xx+step-3,yy+step-3),radius=2,fill=col)
                elif frame and (i*3+r+c)%19==0:
                    d.point((xx+step//2,yy+step//2),fill=BORDER)

def hero_frame(cells,photo_ok,index):
    im=base(440); d=ImageDraw.Draw(im)
    # Sparse red engineering grid on the transparent canvas.
    for x in range(44,720,28):
        for y in range(64,330,28): d.point((x,y),fill=BORDER)
    glow(d,41,27,RED)
    text(d,57,19,'RELVIXX  /  ROBOTICS LAB',17,WHITE,'monob')
    text(d,1164,19,'NASHIK, IN',15,RED,'mono','rt')
    rule(d,48)
    name_pixels(d,'RAHUL',40,76,15,index)
    name_pixels(d,'CHAUDHARI',40,190,12,index)
    text(d,40,289,'ROBOTICS SOFTWARE  /  COMPUTER VISION',23,WHITE,'bold')
    text(d,40,324,'Automation & Robotics undergraduate',19,MUTED,'sans')
    # Real ASCII grid is contained in a raster image — no README font reflow.
    panel(d,(776,62,1165,373),outline=BORDER)
    d.line((777,92,1164,92),fill=BORDER,width=1)
    glow(d,794,77,RED,3)
    text(d,807,69,'ASCII IDENTITY',14,WHITE,'monob')
    text(d,1149,69,'44 × 24',13,RED,'mono','rt')
    x0,y0=817,101
    # Single scan band, smooth and restrained — characters never move.
    scan_row=(index*1.0)%ROWS
    for r,row in enumerate(cells):
        for c,n in enumerate(row):
            char=RAMP[round(n/255*(len(RAMP)-1))]
            if char==' ': continue
            lev=n/255*(len(LEVELS)-1); lo=min(int(lev),len(LEVELS)-1)
            color=mix(LEVELS[lo],LEVELS[min(lo+1,len(LEVELS)-1)],lev-lo)
            # A highlight sweeps over fixed glyphs.
            if abs(r-scan_row)<1.5: color=mix(color,BRIGHT,.60)
            text(d,x0+c*CELL_W,y0+r*CELL_H,char,11,color,'monob')
    yscan=101+int(scan_row*CELL_H)
    d.line((797,yscan,811,yscan),fill=RED,width=3)
    d.line((1134,yscan,1147,yscan),fill=RED,width=3)
    # Moving status tracer stays on a strong readable border.
    bx=781+round(index/47*344)
    d.line((bx,64,min(bx+38,1162),64),fill=RED,width=2)
    # footer typing terminal. Show full command on initial frame.
    rule(d,386)
    command='> perception → decision → actuation'
    n=len(command) if index==0 or index>32 else min(len(command),max(8,int(index*1.4)))
    text(d,40,402,command[:n],18,RED,'monob')
    cursorx=40+int(d.textlength(command[:n],font=f(18,'monob')))+4
    if index%8<5: d.rectangle((cursorx,402,cursorx+8,419),fill=RED)
    text(d,1164,405,'ASCII AVATAR / SYNCED' if photo_ok else 'OPTICAL PLACEHOLDER / AWAITING PHOTO',13,RED,'mono','rt')
    return im

# Each asset has a fully readable frame 0. Frame data contains no executable JS.
def save_motion(directory,name,make,frames=48,delay=115,static=True):
    ims=[make(i) for i in range(frames)]
    # Quantize against the target theme only for edge antialiasing. Actual empty
    # pixels are written to a reserved transparent palette index (255).
    rgb=[]
    for im in ims:
        flat=Image.new('RGB',im.size,MATTE)
        flat.paste(im,mask=im.getchannel('A'))
        rgb.append(flat)
    thumb=Image.new('RGB',(W,ims[0].height*min(6,frames)))
    for j,k in enumerate([round(i*(frames-1)/max(1,min(6,frames)-1)) for i in range(min(6,frames))]):
        thumb.paste(rgb[k],(0,j*ims[0].height))
    pal=thumb.quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    # Guarantee the reserved index never appears except in transparent pixels.
    palette=pal.getpalette()
    palette[765:768]=[1,0,1]
    pal.putpalette(palette)
    framesp=[]
    for full,flat in zip(ims,rgb):
        q=flat.quantize(palette=pal,dither=Image.Dither.NONE)
        # Quantizer might select reserved index for a near-black edge. Remap it.
        q=q.point(list(range(255))+[0])
        q.putpalette(palette)
        mask=full.getchannel('A').point(lambda a:255 if a<96 else 0)
        q.paste(255,mask=mask)
        q.info['transparency']=255
        framesp.append(q)
    framesp[0].save(directory/(name+'.gif'),save_all=True,append_images=framesp[1:],duration=[delay+700]+[delay]*(frames-1),loop=0,optimize=False,disposal=2,transparency=255,background=255)
    if static: ims[0].save(directory/(name+'.png'),optimize=True)

def project_frame(title,subtitle,stages,metric,metricdesc,note,index):
    im=base(242); d=ImageDraw.Draw(im)
    text(d,35,23,title,31,WHITE,'bold')
    text(d,36,63,subtitle,17,MUTED)
    text(d,1163,29,'VERIFIED MILESTONE',15,RED,'monob','rt')
    rule(d,94)
    xlist=[37,280,523]
    for k,((a,b),x) in enumerate(zip(stages,xlist)):
        col=RED if k==index//10%3 else BORDER
        panel(d,(x,112,x+212,187),outline=col)
        glow(d,x+17,132,RED if k!=index//10%3 else RED,4)
        text(d,x+32,123,a,19,WHITE,'monob')
        text(d,x+13,158,b,14,MUTED)
        if k<2:
            d.line((x+212,149,x+243,149),fill=BORDER,width=2)
            pos=x+213+(index*3+k*10)%29
            d.ellipse((pos-3,146,pos+3,152),fill=RED)
    d.line((766,110,766,189),fill=BORDER,width=2)
    text(d,794,111,metric,39,HOT,'monob')
    text(d,796,163,metricdesc,17,WHITE,'monob')
    text(d,36,210,note,15,MUTED,'sans')
    return im

def stack_frame(index=0):
    im=base(144);d=ImageDraw.Draw(im)
    text(d,36,16,'ENGINEERING STACK',16,RED,'monob'); rule(d,43)
    labs=[('ROS 2','middleware'),('OpenCV','perception'),('Python','software'),('C++','embedded'),('ESP32','control'),('Gazebo','learning')]
    for i,(a,b) in enumerate(labs):
        x=36+i*189
        panel(d,(x,57,x+177,124),outline=RED if i==index else BORDER)
        d.rounded_rectangle((x+11,69,x+21,79),radius=2,fill=RED if i<5 else HOT)
        text(d,x+31,65,a,21,WHITE,'monob')
        text(d,x+11,97,b,14,MUTED)
    return im

def telemetry_frame(data,index):
    im=base(244);d=ImageDraw.Draw(im)
    text(d,36,23,'Engineering telemetry',30,WHITE,'bold')
    text(d,1164,28,data['label'],15,RED,'monob','rt')
    text(d,36,63,'PUBLIC REPOSITORY METADATA  /  NOT LIVE HARDWARE',16,MUTED)
    rule(d,92)
    for i,project in enumerate(data['repos']):
        y=109+i*49
        panel(d,(36,y,1164,y+40),outline=BORDER,r=6)
        glow(d,52,y+20,RED if (index//9)%2==i else BORDER,4)
        text(d,69,y+10,project['label'],18,WHITE,'monob')
        text(d,485,y+12,project['language'],15,RED)
        text(d,680,y+12,'PUSH '+project['pushed'],15,MUTED)
        text(d,1145,y+10,project['status'],15,RED,'monob','rt')
        phase=(index*47+i*490)%1070
        d.line((40+phase,y+38,90+phase,y+38),fill=RED,width=2)
    text(d,36,216,'Last public API snapshot: '+data['date']+' UTC' if data['mode']=='live' else 'Daily GitHub Actions refresh  ·  preview is not a live status report',14,MUTED)
    return im

def activity_frame(data,index):
    im=base(298);d=ImageDraw.Draw(im)
    text(d,36,23,'Public activity scanner',30,WHITE,'bold')
    text(d,1164,29,data['label'],15,RED,'monob','rt')
    text(d,36,63,'30-DAY PUBLIC EVENT WINDOW  /  EXCLUDES PROFILE AUTOMATION',16,MUTED)
    rule(d,94)
    hist=data['counts']; total=sum(hist) if hist is not None else None; active=sum(n>0 for n in hist) if hist is not None else None
    if data['mode']=='live' and data.get('capped'): totalstr=str(total)+'*'
    else: totalstr='—' if total is None else str(total)
    text(d,36,111,totalstr,36,HOT,'monob')
    text(d,36,153,'public events',16,WHITE)
    text(d,36,189,'—' if active is None else str(active),28,RED,'monob')
    text(d,36,224,'active days',16,WHITE)
    d.line((237,111,237,247),fill=BORDER,width=1)
    # 30 date columns, six discrete squares per column, each lit cell represents
    # normalized event volume; zeros are different from unavailable data.
    x0=260;step=30;sz=22; y0=113
    maxv=max(hist or [1]) or 1
    sweep=index%(len(hist) if hist else 30)
    for i in range(30):
        val=None if hist is None else hist[i]
        bars=0 if not val else max(1,math.ceil(6*val/maxv))
        for j in range(6):
            x=x0+i*step;y=y0+(5-j)*24
            col=EMPTY_PENDING if val is None else EMPTY
            if j<bars:
                col=mix(BORDER,HOT,(j+1)/6)
                if i==sweep:col=mix(col,BRIGHT,.7)
            d.rounded_rectangle((x,y,x+sz,y+sz-3),radius=3,fill=col,outline=BORDER)
        if i==sweep:
            d.line((x0+i*step-3,y0-4,x0+i*step-3,y0+141),fill=RED,width=2)
    if hist is None:text(d,702,174,'WAITING FOR FIRST PUBLIC SYNC',20,WHITE,'monob','mt')
    text(d,x0,265,data['start']+'  →  '+data['date'],13,MUTED)
    text(d,1164,265,'* API cap reached' if data.get('capped') else 'Intensity = daily events (relative)',13,MUTED,'mono','rt')
    return im

# public API access: never consume the signed-in owner-view contribution graph.
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError('Unexpected redirect; refusing to send credentials elsewhere')
OPENER=build_opener(NoRedirect)
def get_bytes(url,token=None,max_bytes=8_000_000):
    p=urlparse(url)
    if p.scheme!='https' or p.hostname not in {'api.github.com','avatars.githubusercontent.com'} or p.username or p.password or p.port not in (None,443):
        raise ValueError('Unexpected GitHub URL')
    headers={'User-Agent':'Relvixx-REDLINE-v3','Accept':'application/vnd.github+json' if p.hostname=='api.github.com' else 'image/*'}
    if p.hostname=='api.github.com':
        headers['X-GitHub-Api-Version']='2022-11-28'
        if token:headers['Authorization']='Bearer '+token
    with OPENER.open(Request(url,headers=headers),timeout=25) as resp:
        data=resp.read(max_bytes+1)
    if len(data)>max_bytes:raise ValueError('Response exceeds allowed size')
    return data

def api(path,token):return json.loads(get_bytes('https://api.github.com/'+path,token))
def validate_config(cfg):
    assert re.fullmatch(r'[A-Za-z0-9-]{1,39}',cfg['username'])
    assert len(cfg['projects'])==2
    for repo in cfg['projects']:
        assert re.fullmatch(r'[A-Za-z0-9_.-]+',repo['name'])
        assert len(repo['label']) <= 28

def aggregate_public_events(events,user,today):
    """Counts only explicitly public events belonging to the expected user.
    Dedupe IDs, ignore profile repo, only window dates; no event contents retained.
    """
    begin=today-dt.timedelta(days=29); counts=[0]*30; seen=set()
    for e in events:
        if e.get('public') is not True:continue
        if str(e.get('actor',{}).get('login','')).lower()!=user.lower():continue
        name=str(e.get('repo',{}).get('name',''))
        if not name or name.lower()==f'{user}/{user}'.lower():continue
        ident=e.get('id')
        if not ident or ident in seen:continue
        seen.add(ident)
        try:day=dt.datetime.fromisoformat(e['created_at'].replace('Z','+00:00')).date()
        except (KeyError,ValueError,TypeError):continue
        i=(day-begin).days
        if 0<=i<30:counts[i]+=1
    return counts

def live_data(cfg,today):
    token=os.getenv('GH_TOKEN') or os.getenv('GITHUB_TOKEN'); user=cfg['username']
    avatar=api('users/'+user,token)
    if avatar.get('login','').lower()!=user.lower():raise ValueError('Username mismatch')
    # Avatar download is unauthenticated even when API requests use token.
    photo=None
    if cfg.get('portrait',{}).get('source','github-avatar')=='github-avatar':
        photo=Image.open(io.BytesIO(get_bytes(avatar['avatar_url'],None,5_000_000)))
        photo.load()
    repos=[]
    for pr in cfg['projects']:
        try:repo=api('repos/'+user+'/'+pr['name'],token)
        except HTTPError as exc:
            if exc.code!=404:raise
            repos.append({'label':pr['label'],'language':'—','pushed':'—','status':'UNAVAILABLE'})
            continue
        if repo.get('private') is not False or repo.get('visibility')!='public':
            # Never publish private metadata.
            repos.append({'label':pr['label'],'language':'—','pushed':'—','status':'NOT PUBLIC'})
            continue
        if repo.get('full_name','').lower()!=f"{user}/{pr['name']}".lower():raise ValueError('Repository mismatch')
        repos.append({'label':pr['label'],'language':clip_text(str(repo.get('language') or '—'),15),'pushed':str(repo.get('pushed_at') or '')[:10] or '—','status':'ARCHIVED' if repo.get('archived') else 'PUBLIC'})
    events=[]
    for page in range(1,4):
        batch=api(f'users/{user}/events/public?'+urlencode({'per_page':100,'page':page}),token)
        if not isinstance(batch,list):raise ValueError('Unexpected public event data')
        events+=batch
        if len(batch)<100:break
    return {'mode':'live','label':'PUBLIC API SNAPSHOT','date':today.isoformat(),'start':(today-dt.timedelta(days=29)).isoformat(),'repos':repos,'counts':aggregate_public_events(events,user,today),'capped':len(events)>=300},photo

def offline_data(cfg,today,demo=False):
    return {'mode':'demo' if demo else 'offline',
            'label':'DEMO DATA / NOT REAL' if demo else 'AWAITING FIRST SYNC',
            'date':today.isoformat() if demo else '—',
            'start':(today-dt.timedelta(days=29)).isoformat() if demo else '—',
            'repos':[{'label':p['label'],'language':l if demo else '—','pushed':'SAMPLE DATE' if demo else '—','status':'DEMO' if demo else 'NOT SYNCED'} for p,l in zip(cfg['projects'],('Python','Python'))],
            'counts':[0,1,2,0,0,4,1,0,0,3,2,0,0,5,4,0,1,0,0,3,6,2,0,0,1,4,8,3,0,2] if demo else None,
            'capped':False}

def render_all(directory,data,photo):
    directory.mkdir(parents=True,exist_ok=True)
    cells=ascii_cells(photo) if photo is not None else demo_cells()
    assert len(cells)==ROWS and all(len(row)==COLS for row in cells)
    for light in (False,True):
        set_theme(light)
        suffix='-light' if light else ''
        save_motion(directory,'hero'+suffix,lambda i:hero_frame(cells,photo is not None,i),48,120)
        save_motion(directory,'target-tracking'+suffix,lambda i:project_frame('Visual Target Tracking','ROS 2 Jazzy  /  OpenCV  /  custom interfaces',[('CAMERA','controlled image'),('DETECT','HSV + contours'),('ESTIMATE','centroid + bbox')],'4 / 4','detector checks','Two ROS 2 packages built  ·  controlled-image M2 milestone; closed-loop not asserted',i),30,140)
        save_motion(directory,'otto-control'+suffix,lambda i:project_frame('OTTO Gesture Control','MediaPipe  /  OpenCV  /  ESP32  /  C++',[('LANDMARKS','hand tracking'),('GATE','gesture + timing'),('SERIAL','acknowledged cmd')],'24 + 5','host / mock tests','Earlier physical prototype  ·  packaged firmware and powered hardware retest pending',i),30,140)
        stack_frame().save(directory/('stack'+suffix+'.png'),optimize=True)
        save_motion(directory,'telemetry'+suffix,lambda i:telemetry_frame(data,i),24,160)
        save_motion(directory,'activity'+suffix,lambda i:activity_frame(data,i),30,160)
    set_theme(False)
    for p in directory.iterdir():
        with Image.open(p) as test:
            assert test.width==W
            assert test.convert('RGBA').getpixel((0,0))[3]==0, p
            if p.suffix=='.gif': assert test.n_frames>1 and test.info.get('loop')==0
    return directory

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--refresh',action='store_true')
    group.add_argument('--offline',action='store_true')
    group.add_argument('--demo',action='store_true')
    group.add_argument('--photo',type=Path,help='replace just the hero with a local photo; no upload/network')
    ap.add_argument('--output',type=Path,default=OUT)
    args=ap.parse_args()
    cfg=json.loads(CONFIG.read_text());validate_config(cfg)
    today=dt.datetime.now(dt.timezone.utc).date()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.photo:
        with Image.open(args.photo) as im:
            cells=ascii_cells(im)
        with tempfile.TemporaryDirectory() as tmp:
            stage=Path(tmp)
            for light in (False,True):
                set_theme(light)
                save_motion(stage,'hero'+('-light' if light else ''),lambda i:hero_frame(cells,True,i),48,120)
            set_theme(False)
            for p in stage.iterdir():shutil.copy2(p,args.output/p.name)
        print('Updated both dark and light hero GIF and PNG assets only. Next refresh uses configured portrait source.')
        return
    if args.refresh:
        data,photo=live_data(cfg,today)
        mode=cfg.get('portrait',{}).get('source','github-avatar')
        if mode=='local':
            raw=(ROOT / cfg['portrait']['path']).resolve()
            if not raw.is_relative_to(ROOT):raise ValueError('Portrait path outside repository')
            photo=Image.open(raw);photo.load()
        elif mode!='github-avatar':raise ValueError('Invalid portrait source')
    else:data=offline_data(cfg,today,args.demo);photo=None
    # Stage first. On API errors or rendering failures no existing assets are replaced.
    with tempfile.TemporaryDirectory() as tmp:
        stage=render_all(Path(tmp),data,photo)
        for p in stage.iterdir():shutil.copy2(p,args.output/p.name)
    print('Rendered REDLINE V3:',data['mode'],args.output)
if __name__=='__main__': main()
