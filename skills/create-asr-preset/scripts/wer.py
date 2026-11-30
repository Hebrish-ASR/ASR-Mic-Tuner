#!/usr/bin/env python3
"""Word error rate of a transcript against known reference text. Standard library only.

Usage:
  wer.py --ref "reference text" --hyp "transcript"
  wer.py --ref-file ref.txt --hyp-file hyp.txt
  wer.py --ref-file ref.txt --hyp-file raw.txt --hyp-file processed.txt   # several at once

Prints JSON: one object per hypothesis with wer (0.0 = perfect), substitutions,
deletions, insertions, ref_words, hyp_words and the normalised texts.

Normalisation: lower case, curly quotes and dashes folded, punctuation removed
(apostrophes inside words kept: "it's" stays one word), digits and number words are
NOT converted ("14th" and "fourteenth" count as different words; read numbers as words
in the reference if your recogniser writes words, or accept that as an error).
"""

import argparse
import json
import re
import sys
import unicodedata


def normalise(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"[‐-―-]", " ", text)          # hyphens and dashes split words
    text = re.sub(r"[^\w\s']", " ", text)                   # other punctuation goes
    text = re.sub(r"(?<!\w)'|'(?!\w)", " ", text)           # quotes, not apostrophes in words
    return text.split()


def align(ref, hyp):
    """(substitutions, deletions, insertions) by Levenshtein over words."""
    rows, cols = len(ref) + 1, len(hyp) + 1
    d = [[(0, 0, 0, 0)] * cols for _ in range(rows)]      # (cost, sub, del, ins)
    for i in range(1, rows):
        d[i][0] = (i, 0, i, 0)
    for j in range(1, cols):
        d[0][j] = (j, 0, 0, j)
    for i in range(1, rows):
        for j in range(1, cols):
            if ref[i - 1] == hyp[j - 1]:
                d[i][j] = d[i - 1][j - 1]
                continue
            c, s, de, n = d[i - 1][j - 1]
            sub = (c + 1, s + 1, de, n)
            c, s, de, n = d[i - 1][j]
            dele = (c + 1, s, de + 1, n)
            c, s, de, n = d[i][j - 1]
            ins = (c + 1, s, de, n + 1)
            d[i][j] = min(sub, dele, ins)
    _, s, de, n = d[-1][-1]
    return s, de, n


def score(ref_text, hyp_text):
    ref, hyp = normalise(ref_text), normalise(hyp_text)
    s, de, n = align(ref, hyp)
    return {"wer": round((s + de + n) / len(ref), 4) if ref else None,
            "substitutions": s, "deletions": de, "insertions": n,
            "ref_words": len(ref), "hyp_words": len(hyp),
            "ref_normalised": " ".join(ref), "hyp_normalised": " ".join(hyp)}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--ref")
    p.add_argument("--ref-file")
    p.add_argument("--hyp", action="append", default=[])
    p.add_argument("--hyp-file", action="append", default=[])
    a = p.parse_args()
    ref = a.ref if a.ref is not None else (open(a.ref_file, encoding="utf-8").read() if a.ref_file else None)
    if ref is None or not (a.hyp or a.hyp_file):
        p.error("need --ref/--ref-file and at least one --hyp/--hyp-file")
    out = [dict(score(ref, h), source="--hyp") for h in a.hyp]
    for path in a.hyp_file:
        out.append(dict(score(ref, open(path, encoding="utf-8").read()), source=path))
    print(json.dumps(out[0] if len(out) == 1 else out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
