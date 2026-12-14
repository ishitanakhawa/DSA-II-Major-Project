# DSA-II Case Study 72 — Spelling Suggestion Ranker

## Analytical Report

**Course:** DSA-II Major Project
**Topic:** Comparing three dynamic-programming approaches to spell-check
ranking on a campus-directory dictionary
**Date:** December 2026

---

## 1. Title Page

| | |
|---|---|
| **Title** | Spelling Suggestion Ranker — A Comparative Study of Full DP, Length-Filtered DP and Banded DP |
| **Case Study** | DSA-II Case Study No. 72 |
| **Deliverables** | Source code (`src/`), design document (`DESIGN.md`), test suite (`src/test_spell.py`), benchmark harness (`src/benchmark.py`), results (`results/`), this report, and a four-slide presentation (`slides/`) |

---

## 2. Abstract

This project implements and compares three dynamic-programming algorithms
for correcting misspelled words against a dictionary: (1) a **full
Levenshtein DP** that computes the complete edit-distance table for every
candidate, (2) a **length-filter + full DP** variant that first discards
candidates whose length differs from the query by more than a threshold,
and (3) a **banded DP** variant that only computes the diagonal band of the
table where a distance ≤ threshold is still possible.

All three approaches were evaluated on the same workload: a campus
directory of ~1,545 fictional words (names, departments, locations, lab
codes and offices) plus deterministic benchmark dictionaries of 200–4,000
words. Correctness was verified by 87 automated tests, including a
1,500-case brute-force consistency check between banded and full DP.
Accuracy was measured on 72 deliberately misspelled queries
(Top-1/Top-3/Top-5). Runtime and peak memory were measured across five
dictionary sizes.

The results show that **banded DP is the fastest and most memory-efficient
approach at every dictionary size** (16.73 ms/query vs 31.24 ms/query for
full DP at N = 4,000, about 1.87× faster), at the cost of a small accuracy
loss confined to queries whose true distance exceeds the threshold.
Length filtering gives a smaller speed-up (~1.29×) but never rejects a
hopeless query outright. The report recommends banded DP with a full-DP
fallback.

---

## 3. Problem Statement

A campus-directory search box receives **misspelled names and words** and
must return the most likely corrections, ranked by how "close" each
dictionary word is to the query. "Close" is measured by **edit distance**:
the minimum number of single-character insertions, deletions and
substitutions needed to turn one string into the other.

The engineering problem is not just computing one distance — it is doing
it **for every word in the dictionary, for every query, as fast as
possible**, while keeping memory low. Because the dictionary can grow to
thousands of words and each distance computation is itself a quadratic
DP, the choice of algorithm matters. This case study therefore compares
three DP variants on identical inputs and recommends one **using measured
evidence rather than opinion**.

---

## 4. Objectives

1. Implement the classic full-table Levenshtein DP correctly.
2. Implement a length-filter pruning rule and prove it loses nothing.
3. Implement a threshold-based banded DP and prove distances ≤ threshold
   stay exact.
4. Verify correctness with hand-worked cases and brute-force comparison.
5. Measure Top-1 / Top-3 / Top-5 suggestion accuracy on realistic typos.
6. Measure runtime and peak memory for dictionary sizes 200–4,000.
7. Compare the three approaches and recommend one with justification.

---

## 5. Input and Output Specification

### Inputs

| Item | Specification |
|---|---|
| Query | A single misspelled word (string; may be empty) |
| Dictionary | List of candidate words, one per line in `data/dictionary.txt`. The loader lowercases entries, strips whitespace, drops empties and duplicates, and keeps entries that are alphanumeric, contain at least one letter, and are 2–15 characters long. This allows classroom/lab codes such as `lab101` and `room107`. |
| `top_k` | Number of suggestions to return; must be ≥ 1 (default 5) |
| `threshold` | Maximum distance used for pruning; must be ≥ 0 (default 3) |
| `damerau` | Optional flag: count an adjacent-letter swap as 1 edit instead of 2 (full DP and length filter only) |

### Outputs

A ranked list of `top_k` tuples `(word, distance)`, sorted by
**distance ascending, then word alphabetically**. The alphabetical
secondary key makes ties deterministic and the output reproducible.
Thresholded approaches may return fewer than `top_k` entries — banded DP
returns `[]` when no candidate is within `threshold`.

---

## 6. Assumptions and Constraints

- **Equal edit costs:** insertion = deletion = substitution = 1, as the
  case study specifies. Transposition is an optional extension, not part
  of the base metric.
- **Dictionary format:** lowercase alphanumeric strings with at least one
  letter, length 2–15. The shipped campus dictionary has 1,545 unique
  entries; 30 of them contain digits (`lab101`–`lab120`,
  `room101`–`room110`). The loader enforces this format — it does *not*
  require pure-alphabetic words.
- **Single-token words:** no phrases, punctuation or spaces.
- **In-memory dictionary:** the whole dictionary fits in RAM; no
  external-memory search is attempted.
- **Small `top_k`:** typically ≤ 10. For simplicity the implementation
  sorts all N scores (O(N log N)) rather than maintaining a heap —
  documented as a limitation since sorting is identical across all three
  approaches and does not affect the comparison.
- **No fancy index:** no trie, BK-tree or hash index is used, so the
  comparison isolates the DP variants on the same workload.

---

## 7. Algorithm Design

All three approaches share the same skeleton:

```
for each word in dictionary:
    compute distance(query, word)   # the only part that differs
collect (distance, word) pairs
sort by (distance, word)
return first top_k pairs
```

They differ only in **how the distance is computed or skipped**:

1. **Full DP** — always compute the exact Levenshtein distance.
2. **Length filter + Full DP** — skip words whose length gap makes the
   threshold unreachable, then compute the exact distance on survivors.
3. **Banded DP** — compute the DP only inside a diagonal band; distances
   beyond `threshold` return "no answer" and the word is dropped.

Because sorting and ranking are identical, any measured difference comes
purely from the distance-computation stage — which is exactly what the
case study asks to isolate.

---

## 8. Full Dynamic Programming

### The recurrence

Let `a` be the query (length `m`) and `b` a dictionary word (length `n`).
Define `dp[i][j]` = edit distance between `a[:i]` and `b[:j]`.

```
dp[0][j] = j          (empty prefix of a -> j insertions)
dp[i][0] = i          (empty prefix of b -> i deletions)

dp[i][j] = dp[i-1][j-1]                                  if a[i-1] == b[j-1]
         = 1 + min( dp[i-1][j],      # delete a[i-1]
                    dp[i][j-1],      # insert b[j-1]
                    dp[i-1][j-1] )   # substitute a[i-1] -> b[j-1]
                                     otherwise
```

The answer is `dp[m][n]`. The implementation keeps the **whole**
`(m+1)×(n+1)` table (a list of lists) so the recurrence is easy to read
and verify; an optional Damerau extension adds
`dp[i][j] = min(dp[i][j], dp[i-2][j-2] + 1)` when `a[i-1]==b[j-2]` and
`a[i-2]==b[j-1]` (an adjacent swap).

### Why it works

The recurrence is optimal substructure: the cheapest way to align
`a[:i]` with `b[:j]` is either a free match (last characters equal), or
one of the three single edits applied to the best alignment of shorter
prefixes. Since every edit costs exactly 1, taking the minimum over the
three predecessors yields the true distance. Computing row by row
guarantees `dp[i-1][*]` and `dp[i][j-1]` are already final when needed.

### Cost

Per word: `O(m·n)` time, `O(m·n)` auxiliary space. Over N words:
`O(N·L²)` where `L` is the average word length.

---

## 9. Length Filtering

### The idea

Every edit operation changes string length by **at most 1**:
insertion `+1`, deletion `−1`, substitution `0`. Therefore, for any two
strings,

```
distance(a, b) ≥ |len(a) − len(b)|
```

If `|len(query) − len(word)| > threshold`, the true distance **cannot** be
≤ threshold, so under a thresholded ranking the word can never qualify.
The filter checks this in `O(1)` per word and skips the DP entirely for
rejected candidates.

### Correctness

Skipping a word is safe **only with respect to the threshold**: the word
might still be the nearest neighbour in absolute terms, but it cannot be
within `threshold`. The implementation therefore uses the filter purely
as a *pre-pruning* step and still runs the exact same full DP on every
survivor — so every reported distance is exact, and no word that could
have been within `threshold` is ever dropped.

### Important semantic difference

Length filtering prunes by **length only, not distance**. On a hopeless
query (nothing within `threshold`), banded DP correctly returns `[]`,
while length-filter DP still returns its nearest survivors — all with
distances > threshold. This is measured in the accuracy study
(Section 16).

### Cost

`O(N)` filter checks plus `O(N_pass · m · n)` DP work, where
`N_pass ≤ N` is the number of survivors. Worst case degenerates to full
DP when all lengths are similar.

---

## 10. Banded Dynamic Programming

### The idea

In the full table, cell `dp[i][j]` represents aligning `a[:i]` with
`b[:j]`. A cell far from the diagonal (`|i − j| > threshold`) can only be
reached by an alignment needing more than `threshold` insertions and
deletions — i.e. distance > threshold. So for a thresholded query we can
treat every cell outside the band `|i − j| ≤ threshold` as **infinity**
and never compute it.

### The banded recurrence

```
banded_levenshtein(a, b, k):
    if |len(a) - len(b)| > k: return None        # same length bound as filter
    prev[j] = INF for all j                       # two 1-D rows only
    for i in 0..m:
        curr[j] = INF for all j
        for j in max(0, i-k) .. min(n, i+k):      # only band cells
            compute dp[i][j] exactly as in full DP
        prev = curr
    return prev[n] if <= k else None
```

Only about `2k+1` cells per row are computed instead of `n`, and only two
rows are stored.

### Correctness of the band

Any edit path reaching cell `(i,j)` with `|i−j| > k` must contain more
than `k` net insertions/deletions, hence represents a distance > k.
Setting those cells to ∞ cannot change the value of any cell whose true
distance is ≤ k, because optimal alignments within the threshold never
need to visit them. Therefore the returned value is **exact whenever it
is ≤ k**, and `None` correctly signals "distance > k". This was verified
empirically by a brute-force check of 1,500 random string pairs ×
thresholds 0–4 against the full DP (all matched).

### Limitations

- Plain Levenshtein only — **no Damerau transposition option** (the band
  recurrence has no `dp[i-2][j-2]` access pattern implemented).
- Returns nothing for distance > threshold, so it must be paired with a
  fallback if the true correction is far away.

### Cost

`O(N · m · k)` time per query (band width proportional to `k`, not `n`)
and `O(n)` auxiliary space for two rows.

---

## 11. Pseudocode

The full pseudocode for all three approaches is in `DESIGN.md` §2 and
mirrors the implementation in `src/spell_ranking.py`:

- `levenshtein(a, b, damerau)` — full `(m+1)×(n+1)` table.
- `length_filter_rank_words` — `if abs(qlen - len(word)) > threshold:
  continue`, else full DP.
- `banded_levenshtein` / `banded_dp_rank_words` — banded two-row DP,
  `None` for distance > threshold.
- `rank_words` — sort `(distance, word)` tuples, return top-k.

All public `*_rank` functions call `clean_dictionary` first (lowercase,
strip, drop empties, deduplicate) and delegate to `*_rank_words` twins
that accept pre-cleaned lists — this lets the benchmark exclude
dictionary preprocessing from algorithm measurements.

---

## 12. Correctness Explanation

Correctness rests on three arguments:

1. **Full DP recurrence** — standard optimal-substructure argument
   (Section 8); verified on hand-worked cases (`kitten→sitting = 3`,
   `horse→ros = 3`, empty-string distances, symmetry).
2. **Length filter** — the triangle-inequality-style bound
   `distance ≥ |Δlen|` (Section 9); the filter can only skip words that
   are provably beyond `threshold`.
3. **Banded DP** — cells outside `|i−j| ≤ k` are unreachable within `k`
   edits, so treating them as ∞ preserves every value ≤ k (Section 10);
   verified by 1,500 brute-force random comparisons plus boundary tests
   (`threshold=0` keeps only exact matches).

Tie-breaking is handled by sorting `(distance, word)` tuples, so equal
distances always order alphabetically — e.g. query `wrod` ties `ward` and
`word` at distance 2 under plain Levenshtein and returns `ward` first;
under Damerau, `word` wins at distance 1.

---

## 13. Time Complexity Analysis

Let `N` = dictionary size, `m` = query length, `n` = word length,
`L` ≈ average word length, `k` = threshold.

| Approach | Time per query | Sorting (all approaches) |
|---|---|---|
| Full DP | `O(N · m · n)` ≈ `O(N · L²)` | `O(N log N)` |
| Length filter + DP | `O(N)` checks + `O(N_pass · m · n)` | `O(N log N)` |
| Banded DP | `O(N · m · k)` — only `2k+1` band cells per row | `O(N log N)` |

Predictions: full DP is slowest; banded DP is fastest when `k ≪ n`
(here `k=3`, `n≈7–12`, so the band touches ~7 cells per row instead of
~10 — plus early `None` returns for far words); length filter sits
between, paying full DP only on survivors. These predictions are
confirmed by the measurements in Section 18.

---

## 14. Auxiliary Space Complexity Analysis

Space **per distance call** (what the benchmark measures with
`tracemalloc`):

| Approach | Auxiliary space |
|---|---|
| Full DP | `O(m · n)` — the whole `(m+1)×(n+1)` integer table |
| Length filter + DP | `O(m · n)` per surviving candidate (same table) |
| Banded DP | `O(n)` — only two 1-D rows of length `n+1` |

The banded variant's memory advantage is structural: it never allocates
the 2-D table. Measured peaks at N = 4,000 confirm this: 172.8 KiB
(full) vs 151.7 KiB (filter) vs **0.7 KiB** (banded) — a ~250× reduction.
Note this is *algorithm* memory only; dictionary preprocessing
(`clean_dictionary`) is measured separately (Section 19) and is identical
for all approaches.

---

## 15. Dataset and Experimental Setup

### Dictionaries

- **Campus dictionary** (`data/dictionary.txt`): 1,545 unique entries —
  common English words plus fictional Indian student/faculty names,
  departments, campus locations, classroom/lab codes (`lab101`,
  `room107`) and admin offices. All fictional sample data.
- **Benchmark dictionaries**: deterministic subsets built from
  `/usr/share/dict/words` (real words, length 3–12, padded with
  synthetic words if needed), sizes **200, 500, 1,000, 2,000, 4,000**,
  fixed seed `123`.

### Timing protocol

- 15 single-edit misspelled queries per dictionary size.
- Each approach timed with `time.perf_counter()`; **average of 3
  repeats** reported as ms/query.
- Dictionary is cleaned **once** before timing, so preprocessing is not
  counted in algorithm runtime/memory; its peak is recorded separately.
- Memory measured with `tracemalloc` peak during ranking on
  pre-cleaned words (indicative, not exact — see limitations).

### Environment

Python 3.14.3, macOS arm64, matplotlib 3.11.2 — full record in
`results/environment.txt`.

### Accuracy query set

72 deliberately misspelled queries on the campus dictionary:
10 substitute, 10 insert, 10 delete, 10 transpose, 10 two-edit,
8 three-edit, 8 "hard" (crowded neighbourhood), 6 no-candidate.
66 queries have a true correction; 6 are random strings far from every
word. Full per-query detail: `results/accuracy_details.csv`.

---

## 16. Testing and Edge Cases

`src/test_spell.py` runs **87 checks** (all passing) covering:

- Hand-worked distances (`kitten→sitting`, empty strings, symmetry).
- Transpositions under plain vs Damerau distance.
- Ranking order, alphabetical ties, duplicates, empty query/dictionary.
- Boundary thresholds (`threshold=0`, no candidates → `[]`).
- Banded-vs-full consistency: 1,500 brute-force random cases.
- End-to-end suggestions on the real campus dictionary.
- Multi-edit and no-candidate queries.
- **CLI validation**: `--top 0`, `--top -2`, `--threshold -1` are
  rejected with clear errors; valid values and defaults still work.

Edge cases handled: empty query (distance = word length), empty
dictionary (`[]`, no crash), duplicate/case-variant entries (removed by
`clean_dictionary`), ties (alphabetical, deterministic), very different
lengths (banded rejects early), and queries with no in-threshold
candidate.

---

## 17. Top-1 and Top-3 Accuracy

Measured on the 66 campus queries that have a true correction
(`results/accuracy_details.csv`):

| Approach | Top-1 | Top-3 | Top-5 |
|---|---:|---:|---:|
| Full DP | 44/66 = **66.7%** | 54/66 = **81.8%** | 57/66 = **86.4%** |
| Length filter | 45/66 = **68.2%** | 54/66 = **81.8%** | 57/66 = **86.4%** |
| Banded DP (k=3) | 42/66 = **63.6%** | 51/66 = **77.3%** | 54/66 = **81.8%** |

Per-category Top-1 (hits/queries):

| Category | Full DP | Length filter | Banded DP |
|---|---:|---:|---:|
| Substitute (1 edit) | 10/10 | 10/10 | 10/10 |
| Insert (1 edit) | 10/10 | 10/10 | 10/10 |
| Delete (1 edit) | 9/10 | 9/10 | 9/10 |
| Transpose | 7/10 | 7/10 | 7/10 |
| Two-edit | 2/10 | 2/10 | 2/10 |
| Three-edit | 4/8 | 5/8 | 2/8 |
| Hard (crowded) | 2/8 | 2/8 | 2/8 |

**No-candidate queries:** banded DP returned `[]` for **6/6** (correct —
nothing within threshold); length filter returned far neighbours for all
6 (it prunes by length only); full DP always returns its nearest words.

**Interpretation:** single-edit typos are essentially solved by all
approaches. Transpositions reach only 70% Top-1 because a swap costs 2
edits under plain Levenshtein, so the true word often loses to a
distance-1 neighbour. Multi-edit and crowded queries are hard for
*everyone* — the bottleneck is the metric and the dictionary's crowded
neighbourhood, not the DP variant. Banded DP's accuracy loss appears
exactly where predicted: queries whose true distance exceeds `k=3`
(three-edit and some hard cases).

---

## 18. Runtime Benchmark Results

Average ms per query (avg of 3 repeats; pre-cleaned dictionary;
15 single-edit queries per size; `threshold=3`, `top_k=5`):

| Dict size | Full DP | Length filter | Banded DP |
|---:|---:|---:|---:|
| 200 | 1.822 | 1.464 | 0.967 |
| 500 | 4.360 | 3.592 | 2.463 |
| 1,000 | 9.323 | 7.250 | 4.721 |
| 2,000 | 17.475 | 13.789 | 9.178 |
| 4,000 | **31.244** | **24.204** | **16.730** |

At N = 4,000: banded DP is **≈1.87× faster** than full DP and
**≈1.45× faster** than length filter; length filter is ≈1.29× faster
than full DP. Runtime grows essentially linearly with N for all three,
as the `O(N·…)` analysis predicts. These are *measured* values on this
machine — theoretical `O(N·L²)` vs `O(N·L·k)` predicts the ordering, not
the exact constants (Python loop overhead dominates at these sizes).

---

## 19. Memory Analysis

Peak algorithm memory per query (tracemalloc, pre-cleaned words):

| Dict size | Full DP | Length filter | Banded DP |
|---:|---:|---:|---:|
| 200 | 3.07 KiB | 2.76 KiB | 0.29 KiB |
| 500 | 5.47 KiB | 5.18 KiB | 0.32 KiB |
| 1,000 | 12.52 KiB | 11.23 KiB | 0.32 KiB |
| 2,000 | 23.55 KiB | 22.97 KiB | 0.49 KiB |
| 4,000 | **172.78 KiB** | **151.73 KiB** | **0.68 KiB** |

Dictionary preprocessing memory (cleaning, identical for all approaches,
reported separately): 19.5 KiB at N=200 up to 354.7 KiB at N=4,000
(363,218 bytes; intermediate sizes 60.6 and 89.4 KiB at N=500/1,000,
241.1 KiB at N=2,000).

Full DP's peak grows with word length because it allocates a fresh
`(m+1)×(n+1)` table per candidate. Banded DP's stays near-constant —
two rows of `n+1` ints — regardless of N. `tracemalloc` measures Python
allocations and is *indicative*; it does not count interpreter/C-level
overhead, but the relative ordering is robust.

---

## 20. Graphs and Interpretation

Two labelled graphs are generated by `src/benchmark.py` into
`results/graphs/`:

**Figure 1 — Runtime vs dictionary size** (log-log):
`results/graphs/runtime_vs_dict_size.png`

All three curves rise linearly on the log-log plot (confirming
`O(N)` scaling in dictionary size). The banded-DP line sits lowest at
every size; the gap widens with N because the per-word saving
(`m·n` vs `m·k` cells) compounds over more words.

**Figure 2 — Algorithm memory vs dictionary size** (log-log):
`results/graphs/memory_vs_dict_size.png`

The two full-table approaches climb steadily (their per-candidate DP
table grows with word length), while banded DP stays nearly flat near
0.3–0.7 KiB. The dashed grey line shows shared dictionary-preprocessing
memory, plotted for context but excluded from the algorithm comparison.

**Interpretation:** both graphs agree with the complexity analysis —
banded DP wins on time *and* space simultaneously, which is unusual
(enough speed is often bought with memory). The length filter's modest
gain reflects that it removes candidates cheaply but still pays full DP
on every survivor.

---

## 21. Comparison of Three Approaches

| Criterion | Full DP | Length filter + DP | Banded DP |
|---|---|---|---|
| Time/query @ N=4000 | 31.24 ms | 24.20 ms | **16.73 ms** |
| Peak mem @ N=4000 | 172.8 KiB | 151.7 KiB | **0.7 KiB** |
| Top-1 accuracy | 66.7% | **68.2%** | 63.6% |
| Exact distances | always | for survivors | only ≤ k |
| Empty on hopeless query | never | never | **yes ([] 6/6)** |
| Damerau option | yes | yes | no |
| Implementation | simplest | +5 lines | moderate |

- **Full DP** is the reference: simplest, always exact, supports
  Damerau — but slowest and most memory-hungry.
- **Length filter** is a cheap, safe optimisation (~1.29× faster) but
  cannot reject hopeless queries and still allocates full tables.
- **Banded DP** is the best performer on every measured resource
  dimension; its only real costs are the small accuracy loss beyond `k`
  and the missing Damerau option.

---

## 22. Limitations and Failure Cases

1. **Threshold sensitivity.** Banded DP silently drops the true
   correction whenever its distance exceeds `k`. Measured: three-edit
   Top-1 drops to 2/8 for banded vs 4–5/8 for the others. A badly
   misspelled query with `threshold` too small loses its answer with no
   warning — the fallback in the recommendation addresses this.
2. **Transpositions cost 2 edits** under plain Levenshtein, so swapped-
   letter typos (`wrod`→`word`) often lose Top-1 to a distance-1 rival
   (measured 70%). Damerau fixes this for full DP / length filter but
   is unavailable in banded DP — a genuine trade-off.
3. **Crowded neighbourhoods.** With ~1,545 short words, many candidates
   sit within distance 2–3 of any query; two-edit and "hard" queries top
   out at ~20–25% Top-1 for *all* approaches. The metric itself, not the
   algorithm, is the bottleneck.
4. **Ties are common** among short words at equal distance; alphabetical
   tie-breaking is deterministic but arbitrary — it cannot encode word
   frequency, so `wrod` may rank `ward` above the intended `word`.
5. **Length filter never returns empty** on hopeless queries (it prunes
   by length only), which can mislead a UI expecting "no suggestion".
6. **Measurement caveats.** `tracemalloc` is indicative, not exact;
   timings are single-machine averages of 3 repeats; the accuracy study
   uses ~72 queries on one dictionary — directional, not exhaustive.
7. **Where banded DP performs poorly:** any query whose true correction
   is more than `threshold` edits away — e.g. heavy multi-edit typos or
   very short queries in a dense dictionary — it returns nothing where
   full DP would still rank the truth somewhere in top-k.

---

## 23. Recommendation

**Use banded DP (k = 3) as the default ranking engine, with a full-DP
fallback** when it returns fewer than `top_k` candidates (or `[]`).

Justification from measured evidence:

- Fastest at every dictionary size (16.73 ms vs 31.24 ms at N=4,000,
  ≈1.87×) and ~250× less algorithm memory (0.68 vs 172.78 KiB).
- Its accuracy deficit is confined to queries with true distance > 3 —
  exactly the cases the fallback recovers, because those are rare
  (banded already matches full DP on all single-edit and most
  two-edit queries).
- The fallback is cheap: it only runs when banded under-delivers, so the
  common case stays fast.

Length filter alone is **not** recommended as the primary approach: it
buys only ~1.29× speed, keeps the O(L²) memory profile, and cannot
signal "no good candidate". If Damerau transposition support is
required, run the fallback with `damerau=True` or use length filter +
Damerau as a secondary mode.

---

## 24. Conclusion

This case study implemented three DP variants for spell-suggestion
ranking and compared them on correctness, accuracy, speed and memory
using reproducible benchmarks. The theoretical predictions — banded DP
`O(N·L·k)` time / `O(L)` space vs full DP `O(N·L²)` / `O(L²)` — were
confirmed by measurement at every dictionary size from 200 to 4,000
words.

The central finding is that **algorithmic pruning pays off twice**:
banded DP is simultaneously the fastest and the most memory-efficient
approach, because restricting the DP to a narrow diagonal band reduces
both the number of computed cells and the stored rows. Its weaknesses —
accuracy loss beyond the threshold and no transposition support — are
real but bounded, and both are addressed by the recommended
banded-plus-fallback design.

All deliverables are reproducible: `src/test_spell.py` (87 checks),
`src/benchmark.py` (accuracy + timing + graphs), `results/` (CSVs,
environment record, PNG graphs), `DESIGN.md` (design document),
`slides/` (four-slide presentation) and this report.

---

## 25. References

1. Case Study No. 72 brief — DSA-II Major Project requirements
   (algorithm design document, reproducible tests, benchmark package and
   analytical report, four-slide presentation).
2. Levenshtein, V. I. (1966). *Binary codes capable of correcting
   deletions, insertions, and reversals.* Soviet Physics Doklady.
3. Wagner, R. A. & Fischer, M. J. (1974). *The string-to-string
   correction problem.* Journal of the ACM — banded edit distance.
4. Damerau, F. J. (1964). *A technique for computer detection and
   correction of spelling errors.* — adjacent transpositions.
5. Project files: `src/spell_ranking.py`, `src/dictionary.py`,
   `src/run_suggestions.py`, `src/test_spell.py`, `src/benchmark.py`,
   `DESIGN.md`, `results/results.csv`, `results/accuracy_details.csv`,
   `results/environment.txt`, `results/graphs/`.
