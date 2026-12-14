# DSA-72 Spelling Suggestion Ranker — 4 Slides

> Each `## Slide` section is one slide. Bullets are what appears on the
> slide; italic lines are optional speaker notes.

---

## Slide 1 — Scenario & Problem

**Spelling Suggestion Ranker** — campus directory search must correct
misspelled names and rank likely candidates.

- **Input:** misspelled query + dictionary of ~1,545 campus words
  (fictional Indian names, departments, locations, lab codes, offices)
- **Output:** top-k `(word, edit_distance)` suggestions, ties alphabetical
- **Costs:** insert = delete = substitute = 1 (equal, per spec)
- **Goal:** compare algorithms on correctness, speed, memory — evidence,
  not opinion
- **Deliverables:** [DESIGN.md](../DESIGN.md) ·
  [src/](../src/) · [results/](../results/) ·
  [report/](../report/) ·

*Speaker note: frame it as an algorithmic investigation; the product is
secondary.*

---

## Slide 2 — Algorithms & Data Structures

Three approaches, same workload, same ranking rule:

| Approach | Idea | Time / query | Aux. DP space |
|---|---|---|---|
| **Full DP** | Complete Levenshtein table per word | O(N·L²) | O(L²) |
| **Length filter + DP** | Skip `|Δlen| > k`, then full DP | O(N) + O(N_pass·L²) | O(L²) |
| **Banded DP** | DP only inside band `|i−j| ≤ k` | O(N·L·k) | O(L) |

- Length filter is safe: `distance ≥ |Δlen|` always — but it prunes by
  length only, so it never returns empty on hopeless queries.
- Band cells outside `|i−j| ≤ k` are ∞ — distances ≤ k stay exact;
  beyond k it returns nothing.
- Optional **Damerau** mode counts adjacent swaps as 1 edit —
  full DP & length filter only; banded DP does **not** support it.
- Data structures: lists, 2-D DP table, two-row banded DP, set dedup,
  `(distance, word)` tuple sort for alphabetical tie-breaks.

Code: [src/spell_ranking.py](../src/spell_ranking.py)

---

## Slide 3 — Experimental Evidence

**Correctness:** 87/87 tests PASS — hand-worked distances, ties,
duplicates, empty strings, long gaps, transpositions, 1500-case
brute-force banded↔full check, multi-edit & no-candidate queries
([src/test_spell.py](../src/test_spell.py)).

**Accuracy** (72 misspelled queries on the campus dictionary):

| Approach | Top-1 | Top-3 | Top-5 |
|---|---:|---:|---:|
| Full DP | 66.7% | 81.8% | 86.4% |
| Length filter | 68.2% | 81.8% | 86.4% |
| Banded DP (k=3) | 63.6% | 77.3% | 81.8% |

Single edits ≈ solved; transpositions 70% Top-1 (swap costs 2);
two-edit 20%; banded loses recall only when true distance > 3.
No-candidate queries: banded returns `[]` 6/6 (correct).

**Speed** (ms/query, avg of 3, pre-cleaned dictionary):

| Dict size | Full DP | Length filter | Banded DP |
|---:|---:|---:|---:|
| 1,000 | 9.32 | 7.25 | 4.72 |
| 4,000 | 31.24 | 24.20 | 16.73 |

Runtime grows ~linearly with N; banded ≈1.87× faster than full DP at
N=4000 (and length filter ≈1.29×), algorithm peak memory 0.7 KiB vs
172.8 KiB (preprocessing measured separately).
Graphs: [results/graphs/](../results/graphs/) ·
data: [results/results.csv](../results/results.csv),
[accuracy_details.csv](../results/accuracy_details.csv)

---

## Slide 4 — Comparison, Recommendation & Limitations

**Recommend: Banded DP (k = 3) as default + full-DP fallback** when it
returns fewer than top-k candidates — best measured speed and memory,
accuracy loss confined to > threshold queries which the fallback covers.

- **Why not length filter alone?** ~1.3× speed-up only; still pays full
  DP per survivor and cannot reject hopeless queries.
- **Blind spot:** transpositions cost 2 edits in plain Levenshtein —
  mitigated by the Damerau option (not available in banded DP).
- **Risk:** `threshold` too small silently drops true corrections on
  multi-edit typos — measured: two-edit Top-1 only 20% for *all*
  approaches; banded additionally misses distance-4/5 truths.
- **Limitations:** ~72-query accuracy study on one dictionary;
  `tracemalloc` is indicative not exact; no trie/BK-tree index;
  single-token lowercase words only.

Full analysis: [report/REPORT.md](../report/REPORT.md) ·
Design: [DESIGN.md](../DESIGN.md) ·
Run it: `src/benchmark.py`, `src/test_spell.py`, `src/run_suggestions.py`
