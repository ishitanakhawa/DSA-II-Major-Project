import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from spell_ranking import (levenshtein, banded_levenshtein,
                           clean_dictionary, full_dp_rank,
                           length_filter_rank, banded_dp_rank,
                           full_dp_rank_words, length_filter_rank_words,
                           banded_dp_rank_words, suggest_all)
from dictionary import (load_base_dictionary, misspell, multi_misspell)
import random

PASSED = 0
FAILED = 0
FAILURES = []


def check(name, condition, detail=""):
    """Record one test result and print it immediately."""
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS  {name}")
    else:
        FAILED += 1
        FAILURES.append(name)
        print(f"  FAIL  {name}   {detail}")


# ---------------------------------------------------------------------------
# Section 1 - Hand-worked Levenshtein distance cases
# ---------------------------------------------------------------------------

def test_levenshtein_basic():
    print("\n[1] Hand-worked Levenshtein distances")

    # distance("kitten", "sitting") = 3  (classic textbook example)
    check("kitten->sitting == 3",
          levenshtein("kitten", "sitting") == 3,
          f"got {levenshtein('kitten', 'sitting')}")

    # identical strings -> 0
    check("same string == 0", levenshtein("apple", "apple") == 0)

    # one substitution -> 1
    check("apple->applf == 1", levenshtein("apple", "applf") == 1)

    # one insertion -> 1
    check("apple->apples == 1", levenshtein("apple", "apples") == 1)

    # one deletion -> 1
    check("apples->apple == 1", levenshtein("apples", "apple") == 1)

    # empty string cases
    check("empty->abc == 3", levenshtein("", "abc") == 3)
    check("abc->empty == 3", levenshtein("abc", "") == 3)
    check("empty->empty == 0", levenshtein("", "") == 0)

    # symmetry
    check("symmetric", levenshtein("horse", "ros") ==
          levenshtein("ros", "horse"))


# ---------------------------------------------------------------------------
# Section 2 - Transpositions: Levenshtein vs Damerau
# ---------------------------------------------------------------------------

def test_transpositions():
    print("\n[2] Transpositions")

    # "ab" -> "ba" is one adjacent swap.
    # Plain Levenshtein must count it as 2 edits.
    lev = levenshtein("ab", "ba")
    check("Levenshtein(ab,ba) == 2", lev == 2, f"got {lev}")

    # Damerau variant counts it as 1.
    dam = levenshtein("ab", "ba", damerau=True)
    check("Damerau(ab,ba) == 1", dam == 1, f"got {dam}")

    # Non-adjacent swap is NOT a single transposition.
    check("Levenshtein(abc,cba) == 2",
          levenshtein("abc", "cba") == 2,
          f"got {levenshtein('abc', 'cba')}")

    # Ranking with damerau should surface transposed corrections better.
    # 'wrod' is a transposition of 'word'. 'ward' is distance 2 under BOTH
    # metrics, so Damerau must prefer 'word' (distance 1) while plain
    # Levenshtein ties 'ward' and 'word' at distance 2 (alphabetical -> ward).
    dic = ["word", "ward", "wordy", "worn"]
    plain = full_dp_rank("wrod", dic, top_k=1)
    damerau = full_dp_rank("wrod", dic, top_k=1, damerau=True)
    check("plain top-1 for 'wrod' is 'ward' (tie, alphabetical)",
          plain == [("ward", 2)], f"got {plain}")
    check("damerau prefers transposition 'word' (distance 1)",
          damerau == [("word", 1)], f"got {damerau}")


# ---------------------------------------------------------------------------
# Section 3 - Ranking behaviour: order, ties, duplicates, empty input
# ---------------------------------------------------------------------------

def test_ranking_behaviour():
    print("\n[3] Ranking, ties, duplicates, empty input")

    # Tie: 'hat' vs ["mat","cat","bat"] are all distance 1 -> alphabetical.
    res = full_dp_rank("hat", ["mat", "cat", "bat"], top_k=3)
    words = [w for w, _ in res]
    check("tie broken alphabetically",
          words == ["bat", "cat", "mat"], f"got {words}")

    # Duplicates must not appear twice.
    dic_dup = ["apple", "apple", "Apple", "apply", "apple"]
    res = full_dp_rank("aple", dic_dup, top_k=5)
    words = [w for w, _ in res]
    check("duplicates removed", len(words) == len(set(words)),
          f"got {words}")
    check("duplicate dict keeps 'apple' once",
          words.count("apple") <= 1, f"got {words}")

    # Empty query: distance equals word length -> shortest words first.
    res = full_dp_rank("", ["hi", "hello", "a"], top_k=3)
    check("empty query ranks shortest first",
          [w for w, _ in res] == ["a", "hi", "hello"],
          f"got {res}")

    # Empty dictionary -> empty result, no crash.
    check("empty dictionary -> []",
          full_dp_rank("abc", []) == [] and
          length_filter_rank("abc", [], threshold=3) == [] and
          banded_dp_rank("abc", [], threshold=3) == [])

    # top_k larger than dictionary -> returns everything.
    res = full_dp_rank("cat", ["cat", "bat"], top_k=10)
    check("top_k > dict size returns all", len(res) == 2)

    # 'cat' in dictionary -> distance 0 first.
    res = full_dp_rank("cat", ["cat", "bat", "car"], top_k=3)
    check("exact match distance 0 first",
          res[0] == ("cat", 0), f"got {res[0]}")

    # Very different lengths: 'a' vs 'abcdefghij' = 9 edits.
    check("very different lengths lev('a','abcdefghij') == 9",
          levenshtein("a", "abcdefghij") == 9,
          f"got {levenshtein('a', 'abcdefghij')}")
    check("banded rejects very different lengths when t=3",
          banded_levenshtein("a", "abcdefghij", 3) is None)
    check("banded matches full when t=10 on very different lengths",
          banded_levenshtein("a", "abcdefghij", 10) == 9)

    # Boundary: threshold=0 keeps only exact matches, no matches -> [].
    check("threshold=0 exact match only",
          banded_dp_rank("cat", ["cat", "bat"], threshold=0) == [("cat", 0)])
    check("no candidates within threshold -> []",
          banded_dp_rank("xyz", ["apple", "banana"], threshold=1) == [])


# ---------------------------------------------------------------------------
# Section 4 - Banded DP correctness vs full DP
# ---------------------------------------------------------------------------

def test_banded_consistency():
    print("\n[4] Banded DP vs full DP consistency")

    pairs = [("kitten", "sitting"), ("apple", "apples"),
             ("horse", "ros"), ("", "abc"), ("abc", ""),
             ("flaw", "lawn"), ("gumbo", "gambol")]

    for a, b in pairs:
        full = levenshtein(a, b)
        for t in (1, 2, 3, 5):
            banded = banded_levenshtein(a, b, t)
            if full <= t:
                check(f"banded({a!r},{b!r},t={t}) == {full}",
                      banded == full,
                      f"expected {full}, got {banded}")
            else:
                check(f"banded({a!r},{b!r},t={t}) correctly rejects",
                      banded is None,
                      f"expected None, got {banded}")

    # banded_dp_rank must agree with full_dp_rank when threshold is generous
    dic = load_base_dictionary()
    query = "speling"
    full = full_dp_rank(query, dic, top_k=5)
    banded = banded_dp_rank(query, dic, top_k=5, threshold=4)
    check("banded rank == full rank (t=4)",
          [w for w, _ in full] == [w for w, _ in banded],
          f"full={full}\nbanded={banded}")

    # length filter must never drop a word inside the threshold
    lf = length_filter_rank(query, dic, top_k=5, threshold=3)
    # With threshold 3 banded keeps only d<=3 candidates; check top sets equal
    banded3 = banded_dp_rank(query, dic, top_k=5, threshold=3)
    check("length-filter top-5 == banded top-5 (t=3)",
          [w for w, _ in lf] == [w for w, _ in banded3],
          f"lf={lf}\nbanded={banded3}")


def test_banded_brute_force():
    print("\n[4b] Banded DP vs full DP - brute force check")

    # Try many random string pairs and thresholds. Whenever the true
    # distance is <= threshold, banded MUST return the same number;
    # otherwise it MUST return None. No exceptions allowed.
    rng = random.Random(99)
    letters = "abc"
    checked = 0
    mismatches = 0
    for _ in range(300):
        a = "".join(rng.choice(letters) for _ in range(rng.randrange(0, 7)))
        b = "".join(rng.choice(letters) for _ in range(rng.randrange(0, 7)))
        full = levenshtein(a, b)
        for t in range(0, 5):
            banded = banded_levenshtein(a, b, t)
            checked += 1
            if full <= t:
                if banded != full:
                    mismatches += 1
                    print(f"    MISMATCH a={a!r} b={b!r} t={t}: "
                          f"full={full} banded={banded}")
            elif banded is not None:
                mismatches += 1
                print(f"    MISMATCH a={a!r} b={b!r} t={t}: "
                      f"full={full} banded={banded} (should be None)")
    check(f"brute-force banded==full on {checked} cases",
          mismatches == 0, f"{mismatches} mismatches")


# ---------------------------------------------------------------------------
# Section 5 - End-to-end: deliberately misspelled queries on real dictionary
# ---------------------------------------------------------------------------

def test_end_to_end():
    print("\n[5] End-to-end misspelling suggestions")

    dic = load_base_dictionary()
    rng = random.Random(7)

    # Pick some known dictionary words and misspell them.
    targets = ["spelling", "language", "computer", "keyboard",
               "because", "friend"]

    for target in targets:
        if target not in dic:
            continue
        bad, op = misspell(target, rng)
        res = full_dp_rank(bad, dic, top_k=3)
        top_words = [w for w, _ in res]
        check(f"'{bad}' ({op} of '{target}') -> top3 contains '{target}'",
              target in top_words,
              f"got {top_words}")

    # All three approaches must return the same top-5 for a normal query.
    allres = suggest_all("recieve", dic, top_k=5, threshold=3)
    ref = [w for w, _ in allres["full_dp"]]
    for name in ("length_filter", "banded_dp"):
        got = [w for w, _ in allres[name]]
        check(f"approach '{name}' agrees with full_dp on 'recieve'",
              got == ref, f"ref={ref} got={got}")


# ---------------------------------------------------------------------------
# Section 6 - Multi-edit queries, no-candidate queries, pre-cleaned variants
# ---------------------------------------------------------------------------

def test_multi_edit_and_edge_queries():
    print("\n[6] Multi-edit, no-candidate, pre-cleaned variants")

    dic = load_base_dictionary()
    words = clean_dictionary(dic)
    rng = random.Random(31)

    # Two-edit and three-edit misspellings: full DP should still find the
    # truth; thresholded approaches may drop it when distance > threshold
    # (that is expected behaviour, tested separately below).
    targets = [w for w in words if len(w) >= 6][:40]
    rng.shuffle(targets)
    # With ~1500 dictionary words a 2-3 edit typo genuinely has many
    # close competitors, so we ask for top-10 here; the accuracy benchmark
    # measures the stricter top-1/3/5 rates properly.
    found2 = found3 = 0
    n2 = n3 = 0
    for w in targets[:10]:
        bad, _ = multi_misspell(w, 2, rng)
        if levenshtein(w, bad) < 2:
            continue
        n2 += 1
        res = full_dp_rank(bad, dic, top_k=10)
        if any(word == w for word, _ in res):
            found2 += 1
    for w in targets[10:20]:
        bad, _ = multi_misspell(w, 3, rng)
        if levenshtein(w, bad) < 3:
            continue
        n3 += 1
        res = full_dp_rank(bad, dic, top_k=10)
        if any(word == w for word, _ in res):
            found3 += 1
    check("two-edit queries: truth in top-10 for most cases",
          found2 >= int(n2 * 0.7), f"found {found2}/{n2}")
    check("three-edit queries: truth in top-10 for several cases",
          found3 >= int(n3 * 0.5), f"found {found3}/{n3}")

    # A query with no word within threshold: banded + length filter must
    # return [] while full DP still returns its nearest neighbours.
    gibberish = "zxqwvbnm"
    check("no-candidate: banded returns []",
          banded_dp_rank(gibberish, words, top_k=5, threshold=3) == [])
    # Length filter only prunes by length, not distance, so it still
    # returns its nearest (far) neighbours - but every distance must
    # exceed the threshold.
    lf_far = length_filter_rank(gibberish, words, top_k=5, threshold=3)
    check("no-candidate: length filter distances all > threshold",
          len(lf_far) == 5 and all(d > 3 for _, d in lf_far),
          f"got {lf_far}")
    check("no-candidate: full DP still returns top-k",
          len(full_dp_rank(gibberish, words, top_k=5)) == 5)

    # Pre-cleaned variants must give identical results to the wrappers.
    q = "speling"
    check("pre-cleaned full_dp == wrapper",
          full_dp_rank_words(q, words, 5) ==
          full_dp_rank(q, dic, 5))
    check("pre-cleaned length_filter == wrapper",
          length_filter_rank_words(q, words, 5, 3) ==
          length_filter_rank(q, dic, 5, 3))
    check("pre-cleaned banded == wrapper",
          banded_dp_rank_words(q, words, 5, 3) ==
          banded_dp_rank(q, dic, 5, 3))

    # Campus dictionary sanity: names/departments/locations are present
    # and load correctly (lowercase, unique, alphanumeric codes allowed).
    for expected in ("aarav", "sharma", "mechanical", "hostel",
                     "lab101", "registrar"):
        check(f"campus entry '{expected}' loads",
              expected in words, f"missing from dictionary")
    check("dictionary has no duplicates",
          len(words) == len(set(words)))
    check("dictionary size is campus-scale (>1000)",
          len(words) > 1000, f"got {len(words)}")


# ---------------------------------------------------------------------------
# Section 7 - CLI argument validation (run_suggestions.py)
# ---------------------------------------------------------------------------

def test_cli_validation():
    print("\n[7] CLI argument validation")

    script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "run_suggestions.py")

    def run_cli(*argv):
        return subprocess.run(
            [sys.executable, script, *argv],
            capture_output=True, text=True, timeout=60)

    # Invalid values must be rejected with a non-zero exit and a clear
    # message on stderr.
    for argv, fragment in [
        (("abc", "--top", "0"), "--top"),
        (("abc", "--top", "-2"), "--top"),
        (("abc", "--threshold", "-1"), "--threshold"),
    ]:
        proc = run_cli(*argv)
        check(f"CLI rejects {' '.join(argv[1:])}",
              proc.returncode != 0 and fragment in proc.stderr,
              f"rc={proc.returncode} stderr={proc.stderr.strip()[:120]}")

    # Boundary values that satisfy the constraints must still work.
    for argv in [("abc", "--top", "1"),
                 ("abc", "--threshold", "0"),
                 ("abc", "--top", "3", "--threshold", "5")]:
        proc = run_cli(*argv)
        check(f"CLI accepts {' '.join(argv[1:])}",
              proc.returncode == 0 and "APPROACH 1" in proc.stdout,
              f"rc={proc.returncode} stderr={proc.stderr.strip()[:120]}")

    # Defaults remain unchanged: a bare query still runs with top=5, k=3.
    proc = run_cli("recieve")
    check("CLI defaults still work (top=5, threshold=3)",
          proc.returncode == 0 and
          "Top-K     : 5   Threshold: 3" in proc.stdout,
          f"rc={proc.returncode}")


# ---------------------------------------------------------------------------

def main():
    print("=" * 60)
    print("DSA-72 Spelling Suggestion Ranker - Test Suite")
    print("=" * 60)

    test_levenshtein_basic()
    test_transpositions()
    test_ranking_behaviour()
    test_banded_consistency()
    test_banded_brute_force()
    test_end_to_end()
    test_multi_edit_and_edge_queries()
    test_cli_validation()

    print("\n" + "=" * 60)
    print(f"RESULT: {PASSED} passed, {FAILED} failed "
          f"({PASSED + FAILED} total)")
    if FAILURES:
        print("Failed tests:", ", ".join(FAILURES))
    print("=" * 60)
    return 0 if FAILED == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
