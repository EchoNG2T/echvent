"""Daily and weekly price structure and independent long/short scores."""
import datetime as dt
from statistics import mean, median

def r(x):return round(x+1e-9,2)
def ema(xs,n):
 v=xs[0]; out=[]
 for x in xs:v+=(x-v)*2/(1+n);out.append(v)
 return out
def tr(c,h,l):
 return [max(hi-lo,abs(hi-prev),abs(lo-prev)) for hi,lo,prev in zip(h,l,[c[0]]+c[:-1])]
def roll(a,n):return [mean(a[max(0,i-n+1):i+1]) for i in range(len(a))]
def dirn(c,m,s,lag):
 if c[-1]>m[-1]>s[-1] and m[-1]>m[-1-lag]:return 1
 if c[-1]<m[-1]<s[-1] and m[-1]<m[-1-lag]:return -1
 return 0
def regress(a):
 xbar=(len(a)-1)/2;m=mean(a)
 slope=sum((i-xbar)*y for i,y in enumerate(a))/sum((i-xbar)**2 for i in range(len(a)))
 b=m-slope*xbar
 return slope,b,1-sum((v-b-i*slope)**2 for i,v in enumerate(a))/(sum((v-m)**2 for v in a) or 1)
def keyzones(h,l,c,a):
 n=len(c);px=c[-1];piv=[]
 for i in range(3,n-3):
  if h[i]==max(h[i-3:i+4]):piv.append((h[i],i,1))
  if l[i]==min(l[i-3:i+4]):piv.append((l[i],i,-1))
 groups=[]
 for p,i,sign in sorted(piv):
  if not groups or p-groups[-1][0][0]>.70*a: groups.append([])
  groups[-1].append((p,i,sign))
 zs=[]
 for g in groups:
  g.sort(key=lambda x:x[1])
  p=r(median([x[0] for x in g]));count=len(g);age=n-1-g[-1][1]
  if count==1 and age>65 and g[0][0] not in [max(h),min(l)]:continue
  zs.append(dict(p=p,hits=count,age=age,idx=g[-1][1],width=max(.01,r(.16*a))))
 zs.sort(key=lambda z:z['p'])
 return zs,piv
def setup(c,h,l,a,m,dt,pivs):
 n=len(c);p=c[-1];upper=max(h[-21:-1]);lower=min(l[-21:-1])
 for s,y in [(1,upper),(-1,lower)]:
  if (p-y)*s>0:return ('20D breakout' if s==1 else '20D breakdown','Close above the prior 20-session high.' if s==1 else 'Close below the prior 20-session low.',s,[[[n-21,y],[n-1,y]]])
 for s in (1,-1):
  extreme=h if s<0 else l;opposite=l if s<0 else h
  pts=[(x,i) for x,i,side in pivs if side==-s and n-50<=i]
  if len(pts)>=2:
   y,j=pts[-1]
   for x,i in pts[-2::-1]:
    if j-i<6 or n-1-j>10 or abs(x-y)>.45*a:continue
    k=max(range(i+1,j),key=lambda k:s*opposite[k]);mid=opposite[k]
    if (mid-x)*s<1.6*a or (p-y)*s<0.35*a:continue
    if any((v-y)*s<-.4*a for v in extreme[i:j+1]) or any((v-y)*s<-.2*a for v in extreme[j+1:]):continue
    if abs(mid-y)<1.6*a or any((v-y)*s<-.2*a for v in extreme[max(0,i-6):i]):continue
    if any((v-mid)*s>0 for v in c[j+1:-1]) and (p-mid)*s<=0:continue
    hit=(p-mid)*s>0
    name='Double bottom' if s==1 else 'Double top'
    return name,('Close crossed' if hit else 'Watching')+' the neckline at $%.2f.'%mid,s if hit else 0,[[[i,x],[k,mid],[j,y],[n-1,p]],[[i,mid],[n-1,mid]]]
 hi=[];lo=[]
 for i in range(n-25,n,5):
  hi.append(max(h[i:i+5]));lo.append(min(l[i:i+5]))
 mh,bh,rh=regress(hi);ml,bl,rl=regress(lo)
 if bh-bl>1.8*a and .7*a<bh+4*mh-bl-4*ml<.72*(bh-bl) and (rl>.48 or rh>.48) and abs(mh-ml)>.25*a and p<=bh+4*mh+.35*a and p>=bl+4*ml-.35*a:
  lines=[[[n-25,r(bh)],[n-1,r(bh+4*mh)]],[[n-25,r(bl)],[n-1,r(bl+4*ml)]]]
  if mh<-.12*a and ml>.12*a:name='Symmetrical triangle'
  elif abs(mh)<=.12*a and ml>.12*a:name='Ascending triangle'
  elif abs(ml)<=.12*a and mh<-.12*a:name='Descending triangle'
  elif mh>0 and ml>0:name='Rising wedge'
  else:name='Falling wedge'
  return name,'Possible compression across five blocks of five sessions. A break is unconfirmed.',0,lines
 if dt and (p-c[-6])*dt<-.35*a and abs(p-m[-1])<1.70*a:
  return ('Pullback' if dt>0 else 'Relief rally'),'Price retraced against the daily trend toward the 20-day EMA.',dt,[[[n-6,c[-6]],[n-1,p]]]
 sl,b,rsq=regress(c[-25:]);deviations=[x-b-i*sl for i,x in enumerate(c[-25:])]
 top=max(x-b-i*sl for i,x in enumerate(h[-25:]));bot=min(x-b-i*sl for i,x in enumerate(l[-25:]))
 if rsq>=.40 and abs(sl)*24>=1.25*a:
  return ('Rising channel' if sl>0 else 'Falling channel'),'25-day linear fit bounded by the most distant high and low. R² %.2f.'%rsq,1 if sl>0 else -1,[[[n-25,r(b+d)],[n-1,r(b+d+sl*24)]] for d in (top,bot)]
 if upper-lower<4.0*a:
  return 'Trading range','The prior 20-session range is narrower than four average true ranges.',0,[[[n-21,z],[n-1,z]] for z in (upper,lower)]
 return 'No clear pattern','No breakout, defined retracement or qualifying formation.',0,[]
def weekly(b,dates):
 a={}
 for d,bar in zip(dates,b):
  k=dt.date.fromisoformat(d).isocalendar()[:2]
  if k not in a:a[k]=[d,*bar]
  else:
   z=a[k];z[0]=d;z[2]=max(z[2],bar[1]);z[3]=min(z[3],bar[2]);z[4]=bar[3];z[5]+=bar[4]
 return list(a.values())[1:]
def inspect(t,D,dates,stock):
 o,h,l,c,v=map(list,zip(*D['bars']));p=c[-1];a=max(.000001,mean(tr(c,h,l)[-14:]));m=ema(c,20);s=ema(c,50)
 w=weekly(D['bars'],dates);wc=[b[4] for b in w];wm=ema(wc,10);ws=ema(wc,20)
 d=dirn(c,m,s,5);wk=dirn(wc,wm,ws,2)
 zs,pivs=keyzones(h,l,c,a)
 sup=[z for z in zs[::-1] if z['p']<p];res=[z for z in zs if z['p']>p]
 name,note,ps,lines=setup(c,h,l,a,m,d,pivs)
 sl,b,r2=regress(c[-50:])
 dailychg=[x-y for x,y in zip(c[1:],c)]
 up=ema([max(0,x) for x in dailychg],27)[-1];dn=ema([max(0,-x) for x in dailychg],27)[-1]
 D.update(d=d,w=wk,p=p,atr=r(a),e20=r(m[-1]),e50=r(s[-1]),sma=r(mean(c[-200:])),rsi=r(100*up/(up+dn)) if up+dn else 50,ret=r(100*(p/c[-21]-1)),nameP=name,why=note,ps=ps,lines=lines,sup=sup[:3],res=res[:3],trend=[[len(c)-50,r(b)],[len(c)-1,r(b+sl*49)]],slope=r(100*sl*49/p),weekly=w,avgD=r(mean([x*y for x,y in zip(c[-20:],v[-20:])])/1e6))
 if t in ('SPY','QQQ'):return
 rs=D['ret']-stock['SPY']['ret'];D['rs']=r(rs)
 ext=(p-m[-1])/a;D['ext']=r(ext)
 D['shock']=any(abs((x/y)-1)>.15 for x,y in zip(c[-5:],c[-6:-1]))
 D['earn']=bool(D.get('earn'))
 D['side']={}
 for side in (1,-1):
  u=side==1
  noConflict=d==side and wk!=-side
  high,low=(h[-1],l[-1]) if u else (l[-1],h[-1])
  entry=r(high+side*.01)
  stop=r(low-side*.15*a)
  risk=max(.01,abs(entry-stop))
  wall=res if u else sup
  wall=[z for z in wall if (z['p']-entry)*side>=-z['width'] and (z['hits']>=2 or z['age']<=45)]
  if wall:
   tar1=r(wall[0]['p']-side*wall[0]['width'])
   rr1=(tar1-entry)*side/risk
   if rr1>2.5:tar1=r(entry+side*risk*2)
  else:tar1=r(entry+side*risk*2)
  tar2=r(entry+side*3*risk)
  for z in wall:
   edge=r(z['p']-side*z['width'])
   if (edge-tar1)*side>=.45*risk:
    tar2=r(entry+side*min(3.5*risk,(edge-entry)*side))
    break
  rr1=r((tar1-entry)*side/risk);rr2=r((tar2-entry)*side/risk)
  candle=(p-low)*side/max(.01,abs(high-low))
  candleok=candle>=.6 and side*(p-o[-1])>0
  dist=side*ext
  point=side*ps
  alignment=(16 if d==side else 6 if d==0 else 0)+(12 if wk==side else 5 if wk==0 else 0)
  momentum=min(15,max(0,round(7.5+side*rs*.85)))
  loc=12 if 0<=dist<=1.65 else 7 if -.5<dist<=2.4 else 2 if abs(dist)<3 else 0
  quality=(8 if candleok else 3 if candle>=.45 else 0)+(7 if point==1 else 3 if point==0 else 0)
  volume=min(10,round(D['rv']*6)) if (p-c[-2])*side>0 else max(0,round(5-3*D['rv']))
  room=15 if rr1>=1.5 and rr2>=2.5 else 9 if rr1>=1 else 4 if rr1>=.5 else 0
  market=sum(2 if stock[idx]['d']==side else 1 if not stock[idx]['d'] else 0 for idx in ['SPY','QQQ'])+int(sl*side>0)
  parts=[alignment,momentum,loc,quality,volume,room,market]
  score=sum(parts)
  reasons=[]
  if D['earn']:reasons.append('Earnings window overlaps the next five sessions')
  if D['shock']:reasons.append('Move above 15% in the last 5 sessions')
  if not noConflict:reasons.append('Daily trend is mixed' if d==0 else 'Daily trend points the other way' if d!=side else 'Weekly trend conflicts')
  if abs(dist)>2.4:reasons.append('Extended beyond 2.4 ATR from EMA 20')
  if not candleok:reasons.append('Weak signal candle')
  if risk>1.85*a or risk<.45*a:reasons.append('Signal range outside risk limits')
  if rr1<1.5 or rr2<2.5:reasons.append(('Next '+('resistance' if u else 'support')+' at $%.2f leaves %.2fR to the near edge'%(wall[0]['p'],rr1) if wall and rr1>0 and rr1<1.5 else 'Trigger inside a pivot zone' if rr1<=0 else 'Second target offers less than 2.5R'))
  if rr2<=rr1 or min(stop,tar1,tar2,entry)<=0:reasons.append('Invalid target spacing')
  if score<70:reasons.append('Score below 70')
  if D['avgD']<15:reasons.append('Average turnover under $15M')
  if D['rv']<.75:reasons.append('Relative volume below 0.75×')
  plan=None
  if not reasons:
   assert rr1>=1.5 and rr2>=2.5 and rr1<rr2
   plan=dict(entry=entry,stop=stop,tp1=tar1,tp2=tar2,risk=r(risk),rr1=rr1,rr2=rr2,method1='2R projection' if abs(rr1-2)<.01 else 'Pivot zone',method2='3R projection' if abs(rr2-3)<.01 else '3.5R cap' if abs(rr2-3.5)<.01 else 'Pivot zone')
  D['side']['L' if u else 'S']=dict(score=score,parts=parts,reasons=reasons,plan=plan,barrier=wall[0]['p'] if wall else None)
 D['pick']='L' if D['side']['L']['score']>=D['side']['S']['score'] else 'S'
 if D['side']['L']['plan']:D['pick']='L'
 if D['side']['S']['plan']:D['pick']='S'
 D['pickscore']=D['side'][D['pick']]['score']
