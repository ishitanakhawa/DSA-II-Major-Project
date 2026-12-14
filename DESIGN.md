# Algorithm Design Document — DSA-72 Spelling Suggestion Ranker

## 1. Problem Definition

A campus directory search receives **misspelled names/words** and must return
the most likely corrections, ranked by edit distance. We must compare three
algorithmic approaches and recommend one **using measured evidence**, not
opinion.

### Input specification

| Item | Specification |
|---|---|
| Query | A single misspelled word (string, may be empty) |
| Dictionary | A list of candidate words (list of lowercase strings, duplicates removed). The shipped `data/dictionary.txt` is a campus directory: ~1,545 unique entries mixing common English words with fictional Indian student/faculty names, department names, campus locations, classroom/lab codes (`lab101`, `room107`) and admin offices. Codes with digits are allowed as long as they contain a letter. |
| Parameters | `top_k` (how many suggestions), `threshold` (max distance for pruning approaches) |

### Output specification

A ranked list of `top_k` tuples `(word, distance)` sorted by
**(distance ascending, word alphabetical)**. Ties are broken
alphabetically so output is deterministic and reproducible.

### Constraints

- `top_k >= 1` and `threshold >= 0`.
- Word lengths in the dictionary are `2..15` characters (`3..12` in `/usr/share/dict/words` benchmark subsets). Entries may contain digits (e.g. `lab101`) but must contain at least one letter.
- Equal unit edit costs (`insert = delete = substitute = 1`).
- No external packages are used by the ranking algorithms (standard Python lists/sets/tuples only).

### Assumptions

- All words are lowercase strings containing only letters and digits
  (`isalnum()`), with at least one letter, length 2–15 — this is what the
  dictionary loader actually enforces. The shipped campus dictionary
  therefore includes classroom/lab codes such as `lab101` and `room107`;
  entries with digits are treated like any other word by the distance
  metric.
- Insertion, deletion and substitution each cost **1** (equal costs, per
  the case-study hint).
- The dictionary fits in memory; we are not doing external-memory search.
- `top_k` is small (≤ 10); we never need a full sort of the dictionary,
  though we do one for simplicity (documented limitation).

### Success criteria

1. Correct distances on hand-worked examples (verified by tests).
2. All three approaches return identical top-k lists when the threshold is
   generous enough.
3. Measured runtime/memory recorded for dictionary sizes 200–4000.
4. Top-1 / Top-3 / Top-5 accuracy measured on ~70 deliberately misspelled
   queries covering single edits, transpositions, two-edit and three-edit
   mistakes, difficult crowded-neighbourhood queries, and queries with no
   valid candidate within the threshold.

## 2. Pseudocode

Each public ranking function has a `*_words` twin that accepts an
already-cleaned word list; the public version just calls
`clean_dictionary` first and delegates. The benchmark uses the `_words`
variants so dictionary preprocessing is not counted in algorithm
runtime/memory.

### Approach 1 — Full DP (`full_dp_rank`)

```
for each word in dictionary:
    d = levenshtein(query, word)      # full (m+1)x(n+1) DP table
d = levenshtein(a, b):
    build dp[0..m][0..n]
    dp[i][0] = i ; dp[0][j] = j
    for i in 1..m, j in 1..n:
        if a[i-1] == b[j-1]: dp[i][j] = dp[i-1][j-1]
        else: dp[i][j] = 1 + min(dp[i-1][j], dp[i][j-1], dp[i-1][j-1])
        (optional Damerau: if adjacent swap, also try dp[i-2][j-2]+1)
    return dp[m][n]
sort all (distance, word) pairs; return top_k
```

### Approach 2 — Length filter + Full DP

```
for each word in dictionary:
    if abs(len(query) - len(word)) > threshold: skip      # O(1) check
    else: d = levenshtein(query, word)                    # same full DP
sort and return top_k
```

**Correctness of the filter:** each edit changes string length by at most
1, and substitution changes it by 0. So distance ≥ |len(a) − len(b)|.
If the length gap already exceeds `threshold`, the true distance cannot
be ≤ threshold and the word cannot belong in a top-k list built under
that threshold. Skipping it loses nothing.

### Approach 3 — Threshold-based banded DP

```
for each word in dictionary:
    d = banded_levenshtein(query, word, threshold)
    if d is not None: keep (d, word)
sort and return top_k

banded_levenshtein(a, b, k):
    if abs(len(a)-len(b)) > k: return None
    maintain two DP rows; compute cell (i,j) only if |i-j| <= k
    cells outside the band = infinity
    return dp[m][n] if <= k else None
```

**Correctness of the band:** any alignment whose edit path leaves the
diagonal band |i−j| > k must contain more than k insertions/deletions,
hence distance > k. Treating those cells as ∞ cannot change any value
≤ k, so the returned distance is exact whenever it is ≤ k.

## 3. Data-structure choices (justified)

| Structure | Where used | Why |
|---|---|---|
| `list` of words | dictionary | simplest container; sequential scan matches the O(N·L²) nature of the problem |
| 2-D `list` of ints | full DP table `dp[i][j]` | direct translation of the recurrence; easy for beginners to verify |
| two 1-D rows | banded DP | banded DP only needs previous/current rows (space optimisation) |
| `set` | dedup in `clean_dictionary` | O(1) membership while preserving first-seen order |
| `list` of tuples + `sort` | ranking | `(distance, word)` tuples give distance-primary, alphabetical tie-break for free |

We deliberately did **not** use a trie, BK-tree or hashing index: the
case study asks to compare DP variants on the *same* workload, and a
fancy index would confound the comparison. This is stated as a limitation.

## 4. Complexity analysis

Let `m = len(query)`, `n = len(word)`, `N = |dictionary|`, `k = threshold`,
`L` = average word length.

| Approach | Time per query | Auxiliary space per distance call |
|---|---|---|
| Full DP | O(N · m · n) ≈ O(N · L²) | O(m · n) for the full table (we keep the whole table for clarity) |
| Length filter + DP | O(N) filter + O(N_pass · m · n); N_pass ≤ N | O(m · n) per surviving candidate |
| Banded DP | O(N · m · k) — only band cells computed | O(n) for two rows (banded cells only) |

Sorting the N scores costs O(N log N) for all approaches — identical,
so it does not affect the comparison.

The theoretical predictions match the measurements in Section 5 of the
report: banded DP is the fastest because its inner loop touches ~2k+1
cells per row instead of n, and length filtering removes most candidates
before DP runs at all.

## 5. Edge cases handled

- **Empty query** → distance = word length; ranking still works.
- **Empty dictionary** → returns `[]`, no crash.
- **Empty strings inside dictionary** → dropped by the loader.
- **Duplicates / case variants** → removed by `clean_dictionary`.
- **Ties** → alphabetical secondary key → deterministic output.
- **Transpositions** → plain Levenshtein counts "ab"→"ba" as 2 edits;
  optional restricted Damerau counts it as 1 (implemented and tested in
  the full-DP and length-filter approaches). Banded DP keeps plain
  Levenshtein — documented limitation, it does NOT support transpositions.
- **No candidate within threshold** → banded DP returns `[]` (it only
  keeps distances ≤ threshold). Length filter still returns its nearest
  survivors because it prunes by length only, not by distance — a real
  semantic difference, visible in the accuracy study.
