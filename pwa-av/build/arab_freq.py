#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-sort ARAB in arabisms.py by real corpus frequency and dump the counts.

Corpus: docs/hakikat.md + avar_wikipedia.md + avar_mats.md + hitinal_avaraze.md +
avarskiy_sokolenok_2024.md (~1.74M tokens). A card's count = the number of corpus tokens
belonging to its word family: the root word and its related words (rel), each as stem + Avar
case/derivation ending, plus every dictionary form (oblique & plural stems: гӀадамал, гӀадамас…)
with the case endings built on it. Tokens are collected into a set, so nothing counts twice
(palochka-insensitive).

Usage:  python3 arab_freq.py            # report only
        python3 arab_freq.py --write    # rewrite arabisms.py in frequency order
                                        # + write arab_freq.tsv
"""
import collections, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DOCS = [
    "docs/hakikat.md", "docs/avar_wikipedia.md", "docs/avar_mats.md",
    "docs/hitinal_avaraze.md", "docs/avarskiy_sokolenok_2024.md",
]
SRC = os.path.join(HERE, "arabisms.py")

# case / number / derivation endings that may follow a nominal stem
SUF = re.compile(
    r"^(го|ул|уда|удаса|алъ|алъул|алъе|алъда|алъуб|алда|алде|алдаса|ал|аби|абаз|"
    r"абазул|ас|асул|асе|асда|аз|азул|азда|ялъ|ялъул|ялъе|ялда|дул|дуе|де|да|"
    r"лъ|лъул|лъун|лъи|лъизе|аб|ав|ай|ал|ияб|иял|ияв|ияй|ги|цин|хун|го|азе|аздаса|азухъ|"
    r"алъухъ|алъулъ|алдасан|алдехун|алъулги|азулги|алги|абазда|абаздаса|аблъун|лъун|)$"
    # no bare verbal endings (‑е, ‑ун, ‑ана, ‑зе …): балагь «беда» must not collect балагье/балагьун
    # «посмотри/посмотрев» from the native verb балагьизе
)


def norm(s):
    s = s.lower()
    for v in "ӏІіIli":          # every palochka spelling used in the sources
        s = s.replace(v, "Ӏ")
    return s


def corpus_counts():
    cnt = collections.Counter()
    for f in DOCS:
        path = os.path.join(ROOT, f)
        with open(path, encoding="utf-8", errors="ignore") as fh:
            cnt.update(re.findall(r"[а-яёӀ]+", norm(fh.read())))
    return cnt


def load_arab(src):
    ns = {}
    exec("ARAB = " + src.split("ARAB = ", 1)[1].split("\n]", 1)[0] + "\n]", ns)
    return ns["ARAB"]


DB = os.path.join(ROOT, "avar.db")
# case endings that follow an OBLIQUE stem (ergative гӀадамас‑, plural oblique гӀадамаз‑ …)
OBL = re.compile(r"^(|ул|е|да|де|даса|дасан|дехун|ухъ|ухъе|ухъа|ухъан|улъ|улъе|улъа|гун|ги|цин|алда|алъ)$")


def dict_forms():
    """normalized headword -> all dictionary forms (incl. oblique & plural stems)"""
    import sqlite3
    out = collections.defaultdict(set)
    con = sqlite3.connect(DB)
    for hw, form in con.execute(
            "SELECT e.headword, f.form FROM forms f JOIN entries e ON e.id = f.entry_id"):
        out[norm(hw)].add(norm(form))
    return out


def oblique_stems(form):
    """plural/ergative forms -> stems that take further case endings"""
    st = {form}
    if form.endswith("ал"):  st.add(form[:-1] + "з")      # гӀадамал -> гӀадамаз‑
    if form.endswith("би"):  st.add(form[:-2] + "баз")    # рукнаби -> рукнабаз‑
    if form.endswith("ул"):  st.add(form[:-1] + "з")      # кутул -> кутуз‑
    return st


def family_tokens(entry, toks, forms):
    """every corpus token that belongs to the card: root word, its related words (rel), all their
    dictionary forms and the case forms built on them. A set, so nothing is counted twice and
    nothing is lost to stem alternations (гӀадан ~ гӀадамал, рукну ~ рукнаби)."""
    words = [entry[0]] + [r[0] for r in (entry[7] if len(entry) > 7 else ())]
    stems, obl = set(), set()
    for w in words:
        wn = norm(w)
        stems.add(wn)
        for f in forms.get(wn, ()):
            if f != wn:
                obl |= oblique_stems(f)
    hit = set()
    for t, c in toks:
        for st in stems:
            if t.startswith(st) and SUF.match(t[len(st):]):
                hit.add(t); break
        else:
            for st in obl:
                if t.startswith(st) and OBL.match(t[len(st):]):
                    hit.add(t); break
    return hit


def fmt(x):
    if isinstance(x, int):
        return str(x)
    if isinstance(x, (tuple, list)):
        return "(" + "".join(fmt(y) + ", " for y in x) + ")"
    return "'" + x.replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    src = open(SRC, encoding="utf-8").read()
    arab = load_arab(src)
    cnt = corpus_counts()
    # only tokens that could belong to some card: prefilter by first 2 letters
    pre = {norm(w)[:2] for e in arab for w in [e[0]] + [r[0] for r in (e[7] if len(e) > 7 else ())]}
    toks = [(t, c) for t, c in cnt.items() if t[:2] in pre]
    forms = dict_forms()
    freq = {e[0]: sum(cnt[t] for t in family_tokens(e, toks, forms)) for e in arab}

    old = {e[0]: i for i, e in enumerate(arab)}
    # ties keep the previous (hand-curated) relative order
    ordered = sorted(arab, key=lambda e: (-freq[e[0]], old[e[0]]))
    moved = sum(1 for i, e in enumerate(ordered) if old[e[0]] != i)
    print(f"{len(arab)} arabisms, {moved} change position")
    for e in ordered[:15]:
        print(f"  {e[0]:<14} {freq[e[0]]:>6}")

    if "--write" not in sys.argv:
        return
    body = "\n".join("  (" + ", ".join(fmt(x) for x in e) + ")," for e in ordered)
    head, tail = src.split("ARAB = [\n", 1)
    tail = tail.split("\n]", 1)[1]
    open(SRC, "w", encoding="utf-8").write(head + "ARAB = [\n" + body + "\n]" + tail)
    with open(os.path.join(HERE, "arab_freq.tsv"), "w", encoding="utf-8") as fh:
        fh.write("rank\tav\tcorpus_count\n")
        for i, e in enumerate(ordered):
            fh.write(f"{i}\t{e[0]}\t{freq[e[0]]}\n")
    print("rewrote arabisms.py + arab_freq.tsv")


if __name__ == "__main__":
    main()
