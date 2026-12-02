"""Put each surviving mutant in a rough category from its diff.

Usage: python categorise_survivors.py survivors.diff out.json
"""
import collections
import json
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
blocks = [b for b in text.split("### ") if b.strip()]

STRING = re.compile(r"""(['"]).*?\1""")


def strip_strings(line):
    return STRING.sub("S", line)


cats = collections.defaultdict(list)
for block in blocks:
    name = block.splitlines()[0].strip()
    minus = [l[1:] for l in block.splitlines() if l.startswith("-") and not l.startswith("---")]
    plus = [l[1:] for l in block.splitlines() if l.startswith("+") and not l.startswith("+++")]
    joined = " ".join(minus + plus)
    module = re.split(r"\.x[_ǁ]", name)[0]
    if "logger." in joined or "logging" in joined:
        cat = "A. log message"
    elif minus and plus and len(minus) == len(plus) and all(strip_strings(a) == strip_strings(b) for a, b in zip(minus, plus)):
        cat = "B. text of a message / prompt / label changed"
    else:
        cat = "C. logic"
    cats[cat].append({"name": name, "module": module, "minus": minus, "plus": plus})

summary = {c: len(v) for c, v in sorted(cats.items())}
print(json.dumps(summary, indent=1))
by_mod = collections.Counter((c, m["module"]) for c, v in cats.items() for m in v)
for (c, m), n in sorted(by_mod.items()):
    print(f"{c:45s} {m:28s} {n}")
json.dump(cats, open(sys.argv[2], "w", encoding="utf-8"), indent=1, ensure_ascii=False)
