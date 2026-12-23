from research_strategy import *
def read_flow(sym):
 cvd={int(k):v for k,v in json.load(open('/tmp/'+sym+'_cvd.json')).items()}
 book={int(k):v for k,v in json.load(open('/tmp/'+sym+'_orderbook.json')).items()}
 return cvd,book
def ratio(x,y):return (x-y)/(x+y) if x+y>0 else 0.0
def candidate(b,h,f,price,cvd,book,model):
 if len(b)<35 or len(h)<35 or len(f)<35:return
 a=atr(b,14);last=b[-1];prev=b[-2];c=[x['close'] for x in b];hc=[x['close'] for x in h];fc=[x['close'] for x in f]
 if not a or a<=0:return
 e9=ema(c,9);e21=ema(c,21);h21=ema(hc,21);f21=ema(fc,21)
 rv=last['volume']/max(1e-9,median(x['volume'] for x in b[-25:-1]))
 dates=[x['ts'] for x in b[-3:]]
 if any(t not in cvd or t not in book for t in dates):return
 buy=sum(cvd[t][0] for t in dates);sell=sum(cvd[t][1] for t in dates)
 tape=ratio(buy,sell); tape1=ratio(*cvd[dates[-1]])
 ib=median(ratio(*book[t][:2]) for t in dates); bid,ask=book[dates[-1]][2:]
 spread=(ask-bid)/price*1e4
 if spread<0 or spread>8:return
 if model in ('legacy_flow','legacy_confirm'):
  d=old(b+[{}],h+[{}],f+[{}],price,spread,ib,tape)
  if not d['levels']:return
  side=1 if d['direction'].startswith('LONG') else -1
  if model=='legacy_confirm' and not (tape*side>=.05 and ib*side>=-.10):return
  return side,d['levels']['stop'],d['trigger'],rv
 for side in (1,-1):
  trend=(e9-e21)*side>0;hour=(hc[-1]-h21)*side>0;four=(fc[-1]-f21)*side>0
  p=max(x['high'] for x in b[-13:-1]) if side==1 else min(x['low'] for x in b[-13:-1])
  breakout=(last['close']-p)*side>.04*a and (prev['close']-p)*side<=0
  retest=((min(x['low'] for x in b[-4:-1])<=e9) if side==1 else (max(x['high'] for x in b[-4:-1])>=e9)) and (last['close']-e9)*side>0 and (last['close']-prev['high'] if side==1 else prev['low']-last['close'])>.04*a
  body=(last['close']-last['open'])*side>.10*a
  setup=(breakout or retest) and body and trend
  if model=='flow40_relaxed':setup=body and trend and ((last['close']-b[-5]['close'])*side>=.7*a or retest or breakout)
  if not setup or not hour or tape*side<.03 or tape1*side<-.05 or ib*side<-.12 or rv<.75:continue
  if not four and (tape*side<.12 or rv<1.1):continue
  structure=(10 if trend else 0)+(12 if hour else 0)+(8 if four else 0)
  volume=(min(10,6*rv)) + max(0,min(10,5+20*tape*side))
  depth=max(0,min(20,10+50*ib*side))
  setup_points=20 if breakout else 17 if retest else 13
  swing=min(x['low'] for x in b[-6:]) if side==1 else max(x['high'] for x in b[-6:])
  stop=min(swing-.12*a,price-1.25*a) if side==1 else max(swing+.12*a,price+1.25*a)
  risk=abs(price-stop)
  if not (.0015<=risk/price<=.022 and risk<=3.2*a and abs(price-last['close'])<=.8*a):continue
  score=structure+volume+depth+setup_points+10
  if score<67:continue
  return side,stop,'FLOW40 '+('BREAKOUT' if breakout else 'PULLBACK' if retest else 'MOMENTUM'),rv
def replay_flow(rows,cvd,book,model,begin,end,cost=15):
 h=aggregate(rows,3600000);f=aggregate(rows,14400000);ht=[x['ts'] for x in h];ft=[x['ts'] for x in f];trades=[];i=begin
 while i<end-1:
  now=rows[i]['ts'];b=rows[max(0,i-162):i];hi=bisect.bisect_right(ht,now-3600000);fi=bisect.bisect_right(ft,now-14400000);hh=h[max(0,hi-162):hi];ff=f[max(0,fi-162):fi];entry=rows[i]['open']
  s=candidate(b,hh,ff,entry,cvd,book,model)
  if not s:i+=1;continue
  side,stop,typ,rv=s;risk=abs(entry-stop)
  if risk<1e-6:i+=1;continue
  hit=0;rets=0;remaining=1;closeidx=None;targets=[1.2,2,3]
  for j in range(i,min(end,i+96)):
   x=rows[j];stop_hit=x['low']<=stop if side==1 else x['high']>=stop
   if stop_hit:rets-=remaining;closeidx=j;break
   reached=(x['high']-entry)/risk if side==1 else (entry-x['low'])/risk
   while hit<3 and reached>=targets[hit]:rets+=targets[hit]/3;remaining-=1/3;hit+=1
   if hit==3:closeidx=j;break
  if closeidx is None:closeidx=min(end-1,i+95);rets+=remaining*(rows[closeidx]['close']-entry)*side/risk
  trades.append((i,closeidx,rets-cost/10000*entry/risk,side,typ));i=closeidx+1
 return trades
if __name__=='__main__':
 for model in ('legacy_flow','legacy_confirm','flow40','flow40_relaxed'):
  for period,begin,end in [('research',14*96,42*96),('holdout',42*96,70*96)]:
   agg=[]
   for sym in ('PF_XBTUSD','PF_ETHUSD'):
    cvd,book=read_flow(sym); r=bars(sym);t=replay_flow(r,cvd,book,model,begin,end,15);agg+=t;print(model,period,sym,stats(t),flush=True)
   print(model,period,'aggregate',stats(agg),flush=True)
