"""Lane W3 item 1 core, server unknown-outcome block (Lane B2, public.order_attempts, wave 2 build 6cb539f11). Scenario PATH-10 API (8001), database ofo_dev.
An OPEN attempt is left by SQL (what a crashed or late request leaves): then a second order with a DIFFERENT key and a DIFFERENT body must be refused with nothing stored; after the settle time (120 s) with nothing stored it is released."""
import json, subprocess, sys, time, uuid, httpx
BASE = "http://127.0.0.1:8001"; ENV = {"PGUSER": "postgres", "PGPASSWORD": "postgres_ci_dummy_pw", "PGDATABASE": "ofo_dev", "PGHOST": "127.0.0.1", "PATH": "/usr/bin:/bin"}
def sql(q): return subprocess.run(["psql", "-Atc", q], capture_output=True, text=True, env=ENV).stdout.strip()
def n(): return int(sql("select count(*) from paper_orders"))
def body(qty, cid=61): return {"orders": [{"contract_id": cid, "side": "SELL", "quantity": qty, "price": "0", "kind": "exit"}]}
def post(key, b, label):
    before = n(); t = time.time(); r = httpx.post(f"{BASE}/paper/strategies/1/orders", json={**b, "client_request_id": key}, timeout=30); after = n()
    try: j = r.json(); code = j.get("code"); what = j.get("what_happened"); imp = j.get("impact")
    except Exception: code = what = imp = r.text[:100]
    print(f"  {label}: POST qty={b['orders'][0]['quantity']} key={key[:8]} -> {r.status_code} {code} after {time.time()-t:.1f}s; orders {before}->{after}; {what} | {imp}")
    return r
print("attempts before:", sql("select count(*) from order_attempts"), "| user_ref of strategy 1:", sql("select user_ref from strategies where id=1"))
sql(f"insert into order_attempts (user_ref, strategy_id, door, request_key, body_sha256, state) values ((select user_ref from strategies where id=1), 1, 'paper', '{uuid.uuid4()}', NULL, 'open')")
print("left one OPEN attempt (outcome unknown); attempts:", sql("select state, started_at from order_attempts"))
post(str(uuid.uuid4()), body(65), "second order, new key K1, body A")
post(str(uuid.uuid4()), body(130), "second order, new key K2, DIFFERENT body B")
print("attempt still:", sql("select state from order_attempts"), "| orders", n())
if len(sys.argv) > 1 and sys.argv[1] == "settle":
    print("waiting 125 s for the settle time ..."); time.sleep(125)
    post(str(uuid.uuid4()), body(65), "after 125 s, nothing stored")
    print("attempts now:", sql("select state from order_attempts order by id"))
