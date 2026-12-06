import re, sys
src, dst = sys.argv[1:3]
pc = {1: "needs the live feed and the real worker on strategy 207", 2: "needs a real stop crossing on live ticks at 09:15", 3: "follows TR-002 on live ticks",
7: "needs a leg stop to fire on live ticks", 8: "needs a real index crossing tick", 9: "first accepted paper exit needs live prices", 10: "same first live exit as TR-009",
11: "watch only, seen only on live Execute presses", 12: "needs a real Execute press (not runnable today)", 13: "needs a Zerodha session and his real position",
14: "needs his real position and the Zerodha session", 15: "disconnects his Zerodha session", 17: "needs a silent live index feed",
25: "same-minute live tick comparison across screens", 28: "needs fresh live prices at the open", 33: "his real closed trades (14 vs 15 count)",
35: "his real trades that expired on 1 Dec", 49: "counts Kite 429s in the live API log", 50: "live bid/ask/LTP at four clock times",
51: "restarts his real worker and feed stack", 52: "nine real trades and his real database link speed", 54: "his real database link speed under load",
55: "live option chain in market hours", 56: "live feed close times and 15:30 timing", 57: "live feed close times after 15:35",
60: "owner logs in to Zerodha; live socket connect", 68: "checks the build, database and memory on his machine",
69: "live contract-list load time at 08:30", 70: "his nine real running paper trades", 78: "his hands on the DevTools device toolbar (#853)"}
na = {12, 18, 19, 23, 34, 36, 71, 72}
out = []
for l in open(src, encoding="utf-8"):
    m = re.match(r"\| TR-(\d+) \|", l)
    if m:
        n = int(m.group(1))
        cs = l.rstrip("\n").split("|")
        if n in pc:
            cl, pl = "PC ONLY: " + pc[n], "not yet (PC)"
        else:
            cl, pl = "CLOUD", "cloud browser (to walk)"
        if n in na:
            pl = "blocked: not runnable today"
        cs[2:2] = [" " + cl + " ", " " + pl + " "]
        out.append("|".join(cs) + "\n")
    elif l.startswith("| ID |"):
        cs = l.rstrip("\n").split("|")
        cs[2:2] = [" Class ", " Proof level "]
        out.append("|".join(cs) + "\n")
    elif l.startswith("|---|---|"):
        out.append("|---|---|---" + l)
    else:
        out.append(l)
open(dst, "w", encoding="utf-8").write("".join(out))
