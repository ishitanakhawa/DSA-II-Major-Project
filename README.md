# DSA-72 — Spelling Suggestion Ranker

A campus-directory spell checker that ranks dictionary corrections by
**edit distance**. Implements and compares three algorithms:

1. **Full DP** — classic Levenshtein distance on the whole `(m+1)×(n+1)` table.
2. **Length filter + Full DP** — skip candidates whose length differs from
   the query by more than `threshold` (they cannot be within it), then run
   the same full DP on survivors.
3. **Banded DP** — threshold-based banded Levenshtein that only computes a
   diagonal band of width `2·threshold+1`.

Also supported: restricted **Damerau transposition** (swap of adjacent
letters costs 1) in the full-DP and length-filter approaches,
deterministic tie-breaking, duplicate removal, and empty-string handling.

The built-in dictionary (`data/dictionary.txt`, ~1,545 unique entries)
models a campus directory: common English words plus fictional Indian
student and faculty names, department names, campus locations,
classroom/laboratory codes (`lab101`, `room107`) and administrative
offices. All entries are fictional sample data.

## Project layout

```
DSA II_Major Project/
├── DESIGN.md                  # Algorithm design document (pseudocode,
│                              #   correctness, complexity, data structures)
├── README.md                  # this file
├── data/
│   └── dictionary.txt         # campus-directory dictionary (~1545 words)
├── src/
│   ├── spell_ranking.py       # the three algorithms + helpers
│   ├── dictionary.py          # dictionary loading, misspelling generators
│   ├── run_suggestions.py     # command-line demo
│   ├── test_spell.py          # correctness tests (PASS/FAIL output)
│   └── benchmark.py           # accuracy eval + timing/memory benchmark + graphs
├── results/
│   ├── results.csv            # benchmark table (size, approach, ms, memory)
│   ├── accuracy_details.csv   # per-query ranks for every approach
│   ├── environment.txt        # python/platform/config record
│   └── graphs/                # runtime_vs_dict_size.png, memory_vs_dict_size.png
├── report/
│   └── REPORT.md              # 5-7 page analytical report
└── slides/
    └── SLIDES.md              # exactly 4 presentation slides
```

## Requirements

- Python 3.9+ (developed on 3.14)
- `matplotlib` — only needed for the benchmark graphs
  (`requirements.txt` lists it)
- `python-pptx` — optional, only needed to regenerate `slides/SLIDES.pptx`
  (`pip install python-pptx`; the shipped PPTX is already generated)

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install matplotlib
```

## How to run

All commands are run from the **project root**.

### 1. Interactive suggestions

```bash
.venv/bin/python src/run_suggestions.py "mechnical"
.venv/bin/python src/run_suggestions.py "sharma" --top 3
.venv/bin/python src/run_suggestions.py "aarv" --size 4000 --top 5 --threshold 3
.venv/bin/python src/run_suggestions.py "wrod" --damerau   # transposition-aware
```

`--size N` swaps the built-in dictionary for a deterministic N-word
dictionary built from `/usr/share/dict/words` (padded with synthetic
words if needed), used for the large-dictionary benchmarks.

### 2. Correctness tests

```bash
.venv/bin/python src/test_spell.py
```

Prints `PASS`/`FAIL` for 87 checks: hand-worked distances, ties,
duplicates, empty strings, very different lengths, transpositions,
banded-vs-full consistency (including a 1500-case brute-force check),
multi-edit and no-candidate queries, campus-dictionary sanity, and CLI
argument validation for `--top`/`--threshold`.
Exits non-zero if anything fails.

### 3. Benchmark + accuracy + graphs

```bash
.venv/bin/python src/benchmark.py
```

- Builds ~72 deliberately misspelled queries on the campus dictionary
  (single insert/delete/substitute/transpose, two-edit, three-edit,
  difficult and no-candidate queries) and reports Top-1/Top-3/Top-5
  accuracy per approach → `results/accuracy_details.csv`.
- Times all three approaches (average of 3 repeats) for dictionary
  sizes 200–4000 on a **pre-cleaned** dictionary, so preprocessing is
  not counted in algorithm runtime/memory. Dictionary preprocessing
  memory is measured separately → `results/results.csv`.
- Records the environment (Python version, platform, config) →
  `results/environment.txt`.
- Writes two labelled PNG graphs under `results/graphs/`.

## Beginner-friendly code notes

- `src/spell_ranking.py` uses only loops, lists, dictionaries and tuples.
- The full DP keeps the entire `(m+1)×(n+1)` table so you can see exactly
  what the recurrence computes; the banded DP keeps only two rows.
- Each public rank function has a `*_words` twin that accepts an
  already-cleaned word list — used by the benchmark to keep preprocessing
  out of the algorithm measurements.
- Every function has a docstring explaining *why* it works, not just what.
- Costs are equal (insert = delete = substitute = 1), as the case study
  requires; transposition is an optional extension.

## Limitations (also discussed in the report)

- Plain Levenshtein treats adjacent transpositions as 2 edits; the Damerau
  flag fixes this only for the full-DP and length-filter approaches —
  banded DP does not support transpositions.
- Threshold-based approaches discard candidates beyond `threshold`; a
  badly misspelled query may lose its true correction if `threshold` is
  too small (the accuracy study measures exactly this effect).
- Length filter prunes by length only: it never returns an empty list
  unless no word passes the length test, even when every candidate is
  far away — unlike banded DP, which returns `[]`.
- No index structures (trie/BK-tree) — intentionally, to keep the
  algorithm comparison clean.
