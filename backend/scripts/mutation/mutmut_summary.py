"""Summarise `mutmut results --all true` output: score per module, and survivor diffs grouped.

Usage (inside the container, in /work): python mutmut_summary.py /tmp/all.txt
"""
import collections
import re
import subprocess
import sys

rows = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if "__mutmut_" in line]
per = collections.defaultdict(collections.Counter)
survivors = []
for row in rows:
    name, status = row.rsplit(":", 1)
    status = status.strip()
    module = re.split(r"\.x[_ǁ]", name)[0]
    per[module][status] += 1
    if status == "survived":
        survivors.append(name)

print(f"{'module':30s} {'total':>5s} {'killed':>6s} {'timeout':>7s} {'survived':>8s} {'score':>6s}")
tot = collections.Counter()
for module, c in sorted(per.items(), key=lambda kv: -(kv[1]['killed'] + kv[1]['timeout']) / sum(kv[1].values())):
    total = sum(c.values())
    caught = c["killed"] + c["timeout"]
    tot.update(c)
    print(f"{module:30s} {total:5d} {c['killed']:6d} {c['timeout']:7d} {c['survived']:8d} {caught / total * 100:5.1f}%")
total = sum(tot.values())
print(f"{'TOTAL':30s} {total:5d} {tot['killed']:6d} {tot['timeout']:7d} {tot['survived']:8d} "
      f"{(tot['killed'] + tot['timeout']) / total * 100:5.1f}%")

if len(sys.argv) > 2:
    with open(sys.argv[2], "w", encoding="utf-8") as out:
        for name in survivors:
            diff = subprocess.run(["mutmut", "show", name], capture_output=True, text=True).stdout
            out.write(f"### {name}\n{diff}\n")
