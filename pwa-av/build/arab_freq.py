#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-sort ARAB in arabisms.py by real corpus frequency and dump the counts.

Corpus: docs/hakikat.md + avar_wikipedia.md + avar_mats.md + hitinal_avaraze.md +
avarskiy_sokolenok_2024.md (~1.74M tokens). A card's count = the number of corpus tokens
belonging to its word family: the root word and its related words (rel), each as stem + Avar
case/derivation ending, plus every dictionary form (oblique & plural stems: гӀадамал, гӀадамас…)
with the case endings built on it. Homonym entries are told apart by meaning, and every corpus
token is owned by exactly one card (best morphological analysis; full ties split), so nothing is
counted twice anywhere in the deck (palochka-insensitive).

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


def _words(t):
    """content words of a Russian gloss, cut to a 5-letter stem for loose matching"""
    return {w[:5] for w in re.findall(r"[а-яё]{4,}", (t or "").lower())}


def dict_entries():
    """normalized headword -> [(forms, sense words)] — one item per dictionary ENTRY, so the forms of
    an unrelated homonym (мал «скотина» vs мал «имущество», хӀалал «халяль» vs хӀалал pl. of хӀал)
    can be told apart by meaning"""
    import sqlite3
    con = sqlite3.connect(DB)
    hw, forms, senses = {}, collections.defaultdict(set), collections.defaultdict(str)
    for eid, h in con.execute("SELECT id, headword FROM entries"):
        hw[eid] = norm(h)
    for eid, f in con.execute("SELECT entry_id, form FROM forms"):
        forms[eid].add(norm(f))
    for eid, t in con.execute("SELECT entry_id, ru_text FROM senses"):
        senses[eid] += " " + (t or "")
    out = collections.defaultdict(list)
    for eid, h in hw.items():
        out[h].append((forms[eid], _words(senses[eid])))
    return out


def forms_for(word, gloss, entries):
    """dictionary forms of `word` in the sense `gloss`: the only entry, or the entries whose senses
    share a word with the gloss; none if the homonyms can't be told apart"""
    es = entries.get(norm(word), [])
    if len(es) == 1:
        return es[0][0]
    g = _words(gloss)
    out = set()
    for fs, ws in es:
        if g & ws:
            out |= fs
    return out


def oblique_stems(form):
    """plural/ergative forms -> stems that take further case endings"""
    st = {form}
    if form.endswith("ал"):  st.add(form[:-1] + "з")      # гӀадамал -> гӀадамаз‑
    if form.endswith("би"):  st.add(form[:-2] + "баз")    # рукнаби -> рукнабаз‑
    if form.endswith("ул"):  st.add(form[:-1] + "з")      # кутул -> кутуз‑
    return st


def family(entry, entries):
    """the card's word family: [(stem, augment, dictionary forms)] for the root word and its rel words.
    augment = the oblique-stem increment the dictionary ergative shows (хӀал → хӀал‑ал‑лъ ⇒ ‑ал‑), so
    хӀалалда parses as хӀал‑ал‑да, not as хӀалал‑да."""
    words = [(entry[0], entry[1])] + list(entry[7] if len(entry) > 7 else ())
    fam = []
    for w, gloss in words:
        wn = norm(w)
        fs = forms_for(w, gloss, entries) | {wn}
        aug = None
        for f in fs:
            if f.startswith(wn) and f.endswith("лъ") and len(f) > len(wn) + 1:
                aug = f[len(wn):-2]
                break
        fam.append((wn, aug, fs))
    return fam


def claims(fam, toks):
    """token -> score of this card's best analysis of it:
    (3 exact dictionary form | 2 oblique stem + case ending | 1 stem + ending, augment-consistent bonus,
    stem length)"""
    out = {}
    exact = set().union(*(fs for _, _, fs in fam))
    obl = set()
    for wn, _, fs in fam:
        for f in fs:
            if f != wn:
                obl |= oblique_stems(f)
    for t, _ in toks:
        best = None
        if t in exact:
            best = (3, 1, len(t))
        else:
            for st in obl:
                if t.startswith(st) and OBL.match(t[len(st):]):
                    sc = (2, 1, len(st))
                    best = max(best, sc) if best else sc
            if not best:
                for wn, aug, _ in fam:
                    if t.startswith(wn) and SUF.match(t[len(wn):]):
                        rest = t[len(wn):]
                        ok = 1 if (aug is None or rest.startswith(aug) or not rest or
                                   rest.startswith(("аб", "ав", "ай", "ал", "ия", "лъ", "ги", "го", "цин"))) else 0
                        sc = (1, ok, len(wn))
                        best = max(best, sc) if best else sc
        if best:
            out[t] = best
    return out


def frequencies(arab, cnt, entries):
    """corpus frequency per card. Each token goes to the card with the best analysis of it (see claims);
    a full tie splits the token evenly — so no token is ever counted twice across the deck."""
    fams = {e[0]: family(e, entries) for e in arab}
    pre = set()
    for fam in fams.values():
        for wn, _, fs in fam:
            pre.add(wn[:2])
            for f in fs:
                for st in oblique_stems(f):
                    pre.add(st[:2])       # suppletive oblique stems (ханжар ~ хунжрул) start differently
    toks = [(t, c) for t, c in cnt.items() if t[:2] in pre]
    best = collections.defaultdict(list)
    for av, fam in fams.items():
        for t, sc in claims(fam, toks).items():
            best[t].append((sc, av))
    freq = collections.Counter({e[0]: 0 for e in arab})
    for t, cl in best.items():
        top = max(sc for sc, _ in cl)
        owners = [av for sc, av in cl if sc == top]
        for av in owners:
            freq[av] += cnt[t] / len(owners)
    return {av: round(v) for av, v in freq.items()}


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
    freq = frequencies(arab, cnt, dict_entries())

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
