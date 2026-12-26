import sys
from math import prod
R = {}; order = []
for l in open(sys.argv[1]):
    if l.startswith("ROW "):
        lang, name, hot, wr, ms = l[4:].strip().split("|"); key = lang + ": " + name
        if key not in R: R[key] = {}; order.append(key)
        R[key][(int(hot), int(wr))] = float(ms)
W = [(h, w) for h in (0, 50, 90) for w in (10, 50)]
print(f"{'milliseconds; popular%/writes%':42s}" + "".join(f"{f'{h}/{w}':>8s}" for h, w in W) + f"{'geomean':>9s}")
for k in sorted(order, key=lambda k: prod(R[k][w] for w in W)): print(f"{k:42s}" + "".join(f"{R[k][w]:8.0f}" for w in W) + f"{prod(R[k][w] for w in W) ** (1 / 6):9.0f}")
