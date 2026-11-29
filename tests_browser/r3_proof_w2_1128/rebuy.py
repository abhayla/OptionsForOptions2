# Lane W2 I-41 re-buy on 6cb539f11: exit a leg of PATH-01 (stored), buy the SAME contract again; money figures of the builder at each step
import httpx, uuid, json
B = 'http://127.0.0.1:4173/api'
def snap(tag):
    d = httpx.get(f'{B}/paper/strategies/1').json()
    t = d.get('totals') or {}
    keys = [k for k in d if any(w in k for w in ('booked', 'unbooked', 'pnl', 'closed', 'charges'))]
    print(tag, {k: d[k] for k in keys if not isinstance(d[k], (list, dict))}, '| legs:', [(p['contract_text'].split(' ')[1], p['net_quantity'] if 'net_quantity' in p else p.get('lots'), p.get('avg_price') or p.get('entry'), p.get('ltp'), p.get('booked')) for p in (d.get('positions') or d.get('net') or [])])
    return d
def post(kind, side, price, cid=36, qty=65):
    r = httpx.post(f'{B}/paper/strategies/1/orders', json={'orders': [{'contract_id': cid, 'side': side, 'quantity': qty, 'price': price, 'kind': kind}], 'client_request_id': str(uuid.uuid4())}); print(kind, side, '->', r.status_code, (r.json().get('code') if r.status_code >= 400 else 'stored')); return r
snap('0 start')
post('exit', 'SELL', '0'); d = snap('1 after exit of 22950 PE (bought at 60.05, exit at its market)')
post('open', 'BUY', '9.40'); d = snap('2 after re-buy of the SAME contract at 9.40')
print('top-level keys:', [k for k in d.keys()][:40])
