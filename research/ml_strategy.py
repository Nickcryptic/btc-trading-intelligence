import json,math,datetime
import pandas as pd,numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from pathlib import Path
DAY=96
def get(sym):
 ds=[]
 for suff in ['_blind15m','_70d15m']:
  ds+=json.load(open('/tmp/'+sym+suff+'.json'))
 df=pd.DataFrame(ds).drop_duplicates('time').sort_values('time').set_index('time')
 for k in ['open','high','low','close','volume']:df[k]=df[k].astype(float)
 flow={}
 for kind in ('cvd','orderbook'):
  r={}
  for suff in ('_blind',''):r.update({int(k):v for k,v in json.load(open('/tmp/'+sym+'_'+kind+suff+'.json')).items()})
  flow[kind]=pd.DataFrame.from_dict(r,orient='index').sort_index()
 c=df.close;vol=df.volume
 tr=pd.concat([df.high-df.low,(df.high-c.shift()).abs(),(df.low-c.shift()).abs()],axis=1).max(axis=1);atr=tr.rolling(14).mean()
 x=pd.DataFrame(index=df.index)
 for n in [1,2,4,8,16,32]:x[f'ret{n}']=(c-c.shift(n))/atr
 for n in [9,21,96,336]:x[f'ema{n}']=(c-c.ewm(span=n,adjust=False).mean())/atr
 x['atr_pct']=atr/c;x['rvol']=np.log((vol+1e-8)/(vol.shift().rolling(24).median()+1e-8)).clip(-4,4)
 x['candle_body']=(c-df.open)/atr;x['close_location']=(c-df.low)/(df.high-df.low).replace(0,np.nan)
 x['range_pos']=(c-df.low.rolling(24).min())/(df.high.rolling(24).max()-df.low.rolling(24).min()).replace(0,np.nan)
 cv=flow['cvd'].reindex(df.index);ob=flow['orderbook'].reindex(df.index)
 for n in (1,3,6,12):
  b=cv[0].rolling(n).sum();s=cv[1].rolling(n).sum();x[f'tape{n}']=(b-s)/(b+s).replace(0,np.nan)
  x[f'book{n}']=((ob[0]-ob[1])/(ob[0]+ob[1]).replace(0,np.nan)).rolling(n).median()
 x['spread']=(ob[3]-ob[2])/c*10000
 # Inputs at the next bar open must exclusively be previous completed bars.
 x=x.shift(1);risk=np.clip(atr.shift(1)*1.5,df.open*.0025,df.open*.02)
 return df,x,risk
def outcome(df,risk,i,side,cost=15,end=None):
 entry=df.open.iloc[i];r=risk.iloc[i]
 if not np.isfinite(r) or r<=0:return np.nan,i
 stop=entry-side*r; hit=0;ret=0;remaining=1;targets=(1.2,2,3)
 lo=df.low.values;hi=df.high.values;cl=df.close.values
 last=min(len(df)-1 if end is None else end-1,i+95)
 for j in range(i,last+1):
  if (lo[j]<=stop if side==1 else hi[j]>=stop):return ret-remaining-cost/10000*entry/r,j
  reached=(hi[j]-entry)/r if side==1 else (entry-lo[j])/r
  while hit<3 and reached>=targets[hit]:
   ret+=targets[hit]/3;remaining-=1/3;hit+=1
  if hit==3:return ret-cost/10000*entry/r,j
 return ret+remaining*(cl[last]-entry)*side/r-cost/10000*entry/r,last
from research_strategy import stats
sets={s:get(s) for s in ['PF_XBTUSD','PF_ETHUSD']}
for typ in ('ridge','hgb'):
 for training,testa,testb in [(45,45,75),(75,75,95),(95,95,115)]:
  xs=[];ys=[[],[]]
  for s,(df,x,risk) in sets.items():
   for i in range(10*DAY,training*DAY-DAY):
    v=x.iloc[i].values
    if not np.isfinite(v).all():continue
    xs.append(v)
    for k,side in enumerate((1,-1)):ys[k].append(outcome(df,risk,i,side)[0])
  models=[]
  for y in ys:
   model=make_pipeline(StandardScaler(),Ridge(alpha=100)) if typ=='ridge' else HistGradientBoostingRegressor(max_iter=70,max_leaf_nodes=9,min_samples_leaf=100,l2_regularization=8,random_state=1)
   model.fit(np.array(xs),y);models.append(model)
  for cost in (15,25):
   agg=[]
   for s,(df,x,risk) in sets.items():
    vv=x.fillna(0).values;pp=np.vstack([m.predict(vv) for m in models]);i=testa*DAY;tr=[]
    while i<testb*DAY:
     v=pp[:,i];valid=np.isfinite(x.iloc[i].values).all();direction=1 if v[0]>v[1] else -1
     if not valid or max(v)<0.20 or abs(v[0]-v[1])<0.18:i+=1;continue
     out,j=outcome(df,risk,i,direction,cost,end=testb*DAY);tr.append((i,j,out,direction,typ));i=j+1
    agg+=tr;print(typ,training,testa,testb,cost,s,stats(tr),flush=True)
   print('TOTAL',typ,training,testa,testb,cost,stats(agg),flush=True)
