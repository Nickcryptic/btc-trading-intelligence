"""Fetch public Kraken candles and analytics for the 115-day experiment; no keys."""
import concurrent.futures, datetime, json, time, urllib.request
from pathlib import Path
SYMBOLS=('PF_XBTUSD','PF_ETHUSD')
ROOT='https://futures.kraken.com/api/charts/v1'
def fetch(sym,typ,a,b):
    if typ=='price':
        url=f'{ROOT}/trade/{sym}/15m?from={a}&to={b}'
    else:
        url=f'{ROOT}/analytics/{sym}/{typ}?since={a}&to={b}&interval=900'
    with urllib.request.urlopen(url,timeout=30) as r: p=json.loads(r.read())
    if typ=='price': return sym,typ,{x['time']:x for x in p['candles']}
    x=p['result'];d=x['data'];out={}
    if x.get('more'):raise RuntimeError(f'Truncated response: {sym} {typ} {a}')
    for i,t in enumerate(x['timestamp']):
        values=(d['buy_volume'][i],d['sell_volume'][i]) if typ=='cvd' else (d['bid']['liquidity005'][i],d['ask']['liquidity005'][i],d['bid']['bestPrice'][i],d['ask']['bestPrice'][i])
        if values and all(v is not None for v in values):out[int(t)*1000]=list(map(float,values))
    return sym,typ,out
def run(endstring,days,blind):
    end=int(datetime.datetime.fromisoformat(endstring+'T00:00:00+00:00').timestamp()); start=end-days*86400
    dest={(s,t):{} for s in SYMBOLS for t in ('price','cvd','orderbook')}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        fs=[ex.submit(fetch,s,t,a,min(a+7*86400,end-900)) for s,t in dest for a in range(start,end,7*86400)]
        for f in concurrent.futures.as_completed(fs):
            s,t,r=f.result();dest[s,t].update(r)
    for (s,t),data in dest.items():
        data={k:v for k,v in data.items() if k<end*1000}
        if len(data)!=days*96:raise RuntimeError(f'Missing buckets: {s} {t} {len(data)} of {days*96}')
        name=s+('_blind15m' if blind else '_70d15m') if t=='price' else s+'_'+t+('_blind' if blind else '')
        Path('/tmp/'+name+'.json').write_text(json.dumps([data[k] for k in sorted(data)] if t=='price' else data))
if __name__=='__main__':
    run('2026-12-23',70,False)
    run('2026-10-14',45,True)
