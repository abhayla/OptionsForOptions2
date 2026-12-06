pc = {1: "live worker and monitoring on real ticks", 2: "live price crossing a stop at the open", 3: "live loss moving back and forth",
      7: "live leg stop firing on real tick", 8: "real index crossing tick", 11: "live Execute errors, watch only",
      12: "real Execute press, not runnable today", 13: "broker session and real position", 14: "broker session and real position",
      15: "broker disconnect on the PC", 17: "silent index tick on the live feed",
      18: "needs hold-back relay on live feed, not runnable today", 19: "needs hold-back relay on live feed, not runnable today",
      25: "same-minute figures on live ticks, money", 32: "slow prices on real link, feed on",
      33: "owner's real closed rows (counts 14 vs 15)", 34: "needs a leg expiring today, not runnable today",
      35: "owner's real rows expired 1 Dec", 49: "live feed 429 log count over 30 min", 50: "live bid/ask samples at four times",
      51: "real worker stop and restart on the PC", 52: "real link speed to the database", 54: "two testers, request timing",
      55: "live bid/ask on a new expiry in market hours", 56: "real open and 15:30 close transitions",
      57: "live leg times after 15:35", 60: "owner's Zerodha login and live socket", 68: "PC build, database, memory, disk",
      69: "real 08:30 contract-list load time", 70: "owner's 9 real running paper trades",
      78: "narrow window needs owner's hands (#853)"}
live = {1, 2, 3, 7, 8, 17, 25, 49, 50, 55, 56, 57, 60}
browser = {4, 5, 6, 9, 10, 16, 20, 21, 22, 23, 24, 26, 28, 29, 30, 31, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 53, 58,
           59, 61, 62, 63, 64, 65, 66, 67, 71, 72, 73, 74, 75, 76, 77, 79, 80, 81, 82, 83, 84, 85, 86}
out = []
for n in range(1, 87):
    if n in pc:
        c, p = "PC ONLY: " + pc[n], ("live market" if n in live else "PC")
    else:
        c, p = "CLOUD", ("cloud browser" if n in browser else "cloud test")
    out.append(f"TR-{n:03d}\t{c}\t{p}")
open("classes.tsv", "w").write("\n".join(out) + "\n")
