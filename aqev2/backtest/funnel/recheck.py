"""Rebuild every trade's exit straight from the bars, without score.py or paper.trail, and compare.   S=<scratch folder holding raw/ and fn/> python3 recheck.py"""
import csv,json,os,collections,statistics as st
S=os.environ['S'];rows=list(csv.DictReader(open(S+'/fn/funnel_trades.csv')))
def P(t,kind='prices'):
    return json.load(open(f'{S}/raw/{kind}/{t.replace("/","_")}.json'))
why=collections.Counter();yr=collections.Counter();ex=[]
for r in rows:
    if r['status']!='no usable 5-minute bars': continue
    j=json.load(open(f"{S}/fn/m5/{r['ticker'].replace('/','_')}_{r['session']}.json"))
    j=sorted([x for x in j if '09:30'<=x['date'][11:16]<'16:00'],key=lambda x:x['date'])
    d={x[0]:x[1:5] for x in P(r['ticker'])}
    if not j: w='empty'
    elif j[0]['date'][11:16]!='09:30': w='no 9:30 bar'
    elif len(j)<40: w='short'
    else: w='open differs'; ex.append((r['ticker'],r['session'],round(j[0]['open']/d[r['session']][0],3)))
    why[w]+=1; yr[r['session'][:4]]+=1
print(why,yr);print(ex[:40])
# separate rebuild of exits, straight from bars
bad=[];tot=[]
for r in rows:
    if r['status']!='GO': continue
    e,s0=float(r['entry']),float(r['stop']);D=[x for x in P(r['ticker']) if x[0]<='2026-12-22']
    D={x[0]:x[1:5] for x in D if all(x[1:5])};K=sorted(D);i=K.index(r['session'])
    j=sorted([x for x in json.load(open(f"{S}/fn/m5/{r['ticker'].replace('/','_')}_{r['session']}.json")) if r['go_time']<=x['date'][11:16]<'16:00'],key=lambda x:x['date'])
    s=s0;px=None;line=False
    for b in j:
        if b['low']<s: px=min(b['open'],s);x=r['session'];break
    if px is None:
        te=float(r['traded_entry']);q=e/te;sh=float(r['shares'])/q;import math;be=math.ceil(round((e+2*max(1.99,.0145*sh)/sh)*100,6))/100
        for n in range(i,len(K)):
            o,h,l,c=D[K[n]]
            if n>i and not line and l<s: px,x=min(o,s),K[n];break
            if line and c<s: px,x=c,K[n];break
            m=sum(D[z][3] for z in K[n-20:n+1])/21
            R=(max(D[z][3] for z in K[i:n+1])-e)/(e-s0)
            if R>=1 and not line and s<be: s=be
            if R>=2 and m>s: s=m;line=True
        else: px,x=D[K[-1]][3],K[-1]
    p=(px/e-1)*100-float(r['cost_pct']);tot.append(p)
    if x!=r['exit_date'] or abs(p-float(r['pct']))>.3: bad.append((r['ticker'],r['session'],r['exit_date'],x,round(float(r['pct']),2),round(p,2),r['how']))
print(len(tot),'mean mine',st.mean(tot),'differ',len(bad));print(*bad[:12],sep='\n')
