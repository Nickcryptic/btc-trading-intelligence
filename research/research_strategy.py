import json,math,ast,bisect,datetime
from statistics import median
from pathlib import Path
# Import production strategy without application startup.
ns={'math':math,'median':median}
tree=ast.parse(Path('app.py').read_text())
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('ema','atr','independent_v13_decision')]
exec(compile(ast.Module(body=nodes,type_ignores=[]),'app.py','exec'),ns)
ema,atr,old=ns['ema'],ns['atr'],ns['independent_v13_decision']
def bars(sym):
 return [{'ts':x['time'],**{k:float(x[k]) for k in ('open','high','low','close','volume')}} for x in json.load(open('/tmp/'+sym+'_70d15m.json'))]
def aggregate(rows,period):
 result=[]
 for x in rows:
  t=x['ts']//period*period
  if not result or result[-1]['ts']!=t:result.append(dict(x,ts=t))
  else:
   b=result[-1];b.update(high=max(b['high'],x['high']),low=min(b['low'],x['low']),close=x['close'],volume=b['volume']+x['volume'])
 return result
def trend_model(b,h,f,price,variant='balanced'):
 a=atr(b,14)
 if not a or len(h)<35 or len(f)<35:return None
 c=[x['close'] for x in b];hc=[x['close'] for x in h];fc=[x['close'] for x in f]
 e9,e21=ema(c,9),ema(c,21); h21=ema(hc,21);hprev=ema(hc[:-3],21); f21=ema(fc,21)
 last,prev=b[-1],b[-2];rv=last['volume']/max(1e-9,median(x['volume'] for x in b[-25:-1]))
 for side in (1,-1):
  context=(hc[-1]-h21)*side>0 and (h21-hprev)*side>0
  slow=(fc[-1]-f21)*side>0
  trend=(e9-e21)*side>0
  pivot=max(x['high'] for x in b[-13:-1]) if side==1 else min(x['low'] for x in b[-13:-1])
  fresh=(last['close']-pivot)*side>0.08*a and (prev['close']-pivot)*side<=0
  retest=((min(x['low'] for x in b[-4:-1])<=e9) if side==1 else (max(x['high'] for x in b[-4:-1])>=e9)) and (last['close']-e9)*side>0 and (last['close']-prev['high'] if side==1 else prev['low']-last['close'])>.04*a
  reversal=(last['close']-b[-5]['close'])*side>=1.4*a and fresh and rv>=1.35
  body=(last['close']-last['open'])*side>=.15*a
  if not body or not trend:continue
  if variant=='strict':
   if not (context and slow and (fresh or retest) and rv>=1.1):continue
  elif variant=='breakout':
   if not (context and (slow or reversal) and fresh and rv>=1.0):continue
  else:
   if not ((context and (fresh or retest) and rv>=.85 and (slow or rv>=1.15)) or (reversal and context)):continue
  swing=min(x['low'] for x in b[-6:]) if side==1 else max(x['high'] for x in b[-6:])
  stop=min(swing-.12*a,price-1.25*a) if side==1 else max(swing+.12*a,price+1.25*a)
  risk=abs(price-stop)
  if not (.0015<=risk/price<=.022 and risk<=3.2*a and abs(price-last['close'])<=.75*a):continue
  return side,stop,('BREAKOUT' if fresh else 'PULLBACK'),rv
 return None
def get_signal(rows,i,h,f,ht,ft,model):
 # strictly completed data at next candle open; no lookahead.
 now=rows[i]['ts'];b=rows[max(0,i-162):i];hi=bisect.bisect_right(ht,now-3600000);fi=bisect.bisect_right(ft,now-14400000)
 hh=h[max(0,hi-162):hi];ff=f[max(0,fi-162):fi];price=rows[i]['open']
 if model=='old':
  # Production drops final current candle. Supply a dummy open-only current bar.
  d=old(b+[{'ts':now}],hh+[{'ts':now}],ff+[{'ts':now}],price,1,None,None)
  if d['levels']:return (1 if d['direction'].startswith('LONG') else -1,d['levels']['stop'],d['trigger'],d.get('relative_volume_observed'))
  return None
 return trend_model(b,hh,ff,price,model)
def replay(rows,model,begin,end,cost=15):
 h=aggregate(rows,3600000);f=aggregate(rows,14400000);ht=[x['ts'] for x in h];ft=[x['ts'] for x in f];trades=[];i=begin
 while i<end-1:
  if i<192 or not (s:=get_signal(rows,i,h,f,ht,ft,model)):i+=1;continue
  side,stop,typ,rv=s;entry=rows[i]['open'];risk=abs(entry-stop)
  if risk<1e-6:i+=1;continue
  # One open trade per asset. Partial exits thirds at 1.2R/2R/3R.
  weights=[1/3]*3;targets=[1.2,2,3];hit=0;rets=0;remaining=1;closeidx=None
  for j in range(i,min(end,i+96)):
   bar=rows[j];stop_hit=bar['low']<=stop if side==1 else bar['high']>=stop
   # pessimistic when intrabar stop and a new target share a bar
   if stop_hit:rets-=remaining;closeidx=j;break
   reached=(bar['high']-entry)*side/risk if side==1 else (entry-bar['low'])/risk
   while hit<3 and reached>=targets[hit]:
    rets+=weights[hit]*targets[hit];remaining-=weights[hit];hit+=1
   if hit==3:closeidx=j;break
  if closeidx is None:
   closeidx=min(end-1,i+95);rets+=remaining*(rows[closeidx]['close']-entry)*side/risk
  net=rets-(cost/10000)*entry/risk;trades.append((i,closeidx,net,side,typ));i=closeidx+1
 return trades
def stats(t):
 net=sum(x[2] for x in t);pos=sum(x[2] for x in t if x[2]>0);neg=-sum(x[2] for x in t if x[2]<0);eq=peak=dd=0
 for x in t:eq+=x[2];peak=max(peak,eq);dd=max(dd,peak-eq)
 return dict(n=len(t),net=round(net,2),wr=round(100*sum(x[2]>0 for x in t)/len(t),1) if t else 0,pf=round(pos/neg,2) if neg else None,dd=round(dd,2),expect=round(net/len(t),3) if t else 0)
if __name__=='__main__':
 for model in ('old','balanced','strict','breakout'):
  for period,begin,end in [('research',14*96,42*96),('holdout',42*96,70*96)]:
   agg=[]
   for sym in ('PF_XBTUSD','PF_ETHUSD'):
    r=bars(sym);t=replay(r,model,begin,end,15);agg+=t;print(model,period,sym,stats(t),flush=True)
   print(model,period,'aggregate net',stats(agg),flush=True)
