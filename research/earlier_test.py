from research_flow import *
def blindbars(sym):
    return [{'ts':x['time'],**{k:float(x[k]) for k in ('open','high','low','close','volume')}} for x in json.load(open('/tmp/'+sym+'_blind15m.json'))]
if __name__=='__main__':
    for cost in (15,25):
        for model in ('legacy_flow','legacy_confirm'):
            total=[]
            for sym in ('PF_XBTUSD','PF_ETHUSD'):
                cvd={int(k):v for k,v in json.load(open('/tmp/'+sym+'_cvd_blind.json')).items()}
                book={int(k):v for k,v in json.load(open('/tmp/'+sym+'_orderbook_blind.json')).items()}
                trades=replay_flow(blindbars(sym),cvd,book,model,14*96,45*96,cost)
                total+=trades;print(cost,model,sym,stats(trades))
            print(cost,model,'total',stats(total))
