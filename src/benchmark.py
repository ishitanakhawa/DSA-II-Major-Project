"""
benchmark.py
Run from the project root:
    .venv/bin/python src/benchmark.py
"""

import csv
import os
import platform
import random
import sys
import time
import tracemalloc

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matplotlib
matplotlib.use("Agg")  # save PNGs without needing a display
import matplotlib.pyplot as plt

from spell_ranking import (levenshtein, clean_dictionary,
                           full_dp_rank_words, length_filter_rank_words,
                           banded_dp_rank_words)
from dictionary import (get_dictionary, load_base_dictionary, misspell,
                        multi_misspell)

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
RESULTS_DIR = os.path.join(PROJECT_ROOT, "results")
GRAPHS_DIR = os.path.join(RESULTS_DIR, "graphs")
CSV_PATH = os.path.join(RESULTS_DIR, "results.csv")
ENV_PATH = os.path.join(RESULTS_DIR, "environment.txt")

# ---------------------------------------------------------------------------
# Configuration (kept small so the benchmark finishes quickly on a laptop)
# ---------------------------------------------------------------------------
SIZES = [200, 500, 1000, 2000, 4000]
N_QUERIES = 15          # misspelled queries per dictionary size (timing)
THRESHOLD = 3
TOP_K = 5
REPEATS = 3             # timing repeats; we report the average
SEED = 123

APPROACHES = ["full_dp", "length_filter", "banded_dp"]

# Accuracy query-set sizes per category.
ACC_COUNTS = {
    "substitute": 10,
    "insert": 10,
    "delete": 10,
    "transpose": 10,
    "two_edit": 10,
    "three_edit": 8,
    "hard": 8,
    "no_candidate": 6,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def rank_words_on(name, query, words):
    """Run one ranking approach (on pre-cleaned words) by name."""
    if name == "full_dp":
        return full_dp_rank_words(query, words, TOP_K)
    if name == "length_filter":
        return length_filter_rank_words(query, words, TOP_K, THRESHOLD)
    return banded_dp_rank_words(query, words, TOP_K, THRESHOLD)


def truth_rank(ranked, truth):
    """Return 1-based rank of truth in the top-k list, or 0 if absent."""
    for i, (word, _) in enumerate(ranked, 1):
        if word == truth:
            return i
    return 0


def make_queries(words, n, seed):
    """Create n single-edit misspelled queries for the timing benchmark."""
    rng = random.Random(seed)
    pool = [w for w in words if len(w) >= 4]
    rng.shuffle(pool)
    queries = []
    for w in pool[:n]:
        bad, op = misspell(w, rng)
        if bad != w:
            queries.append((bad, w, op))
    return queries


def pick_targets(words, n, seed, min_len=5):
    """Deterministically sample n target words of length >= min_len."""
    rng = random.Random(seed)
    pool = [w for w in words if len(w) >= min_len]
    rng.shuffle(pool)
    return pool[:n]


def neighbour_count(word, dictionary, limit):
    """How many dictionary words are within `limit` edits of `word`."""
    count = 0
    for w in dictionary:
        if w != word and levenshtein(word, w) <= limit:
            count += 1
    return count


# ---------------------------------------------------------------------------
# Part 1 - Accuracy evaluation
# ---------------------------------------------------------------------------

def build_accuracy_queries(dictionary):
    """
    Build the categorized query set on the shipped campus dictionary.
    Returns a list of dicts: {query, truth, category, edits, distance}.
    """
    rng = random.Random(SEED + 7)
    queries = []

    def add_single_edits(category, count, op_filter):
        targets = pick_targets(dictionary, count * 8,
                               SEED + len(queries) + 1000)
        added = 0
        for w in targets:
            if added >= count:
                break
            bad, op = misspell(w, rng)
            if bad != w and op == op_filter:
                d = levenshtein(w, bad)
                queries.append({"query": bad, "truth": w,
                                "category": category, "edits": 1,
                                "distance": d})
                added += 1

    # Single-edit categories (one op each, distance is normally 1, but a
    # transposition can be distance 2 under plain Levenshtein).
    for cat, op in [("substitute", "substitute"), ("insert", "insert"),
                    ("delete", "delete"), ("transpose", "transpose")]:
        add_single_edits(cat, ACC_COUNTS[cat], op)

    # Two-edit and three-edit mistakes: apply misspell repeatedly and keep
    # only queries whose true distance really is >= the intended count,
    # so the categories genuinely stress the threshold approaches.
    for cat, n_edit in [("two_edit", 2), ("three_edit", 3)]:
        count = ACC_COUNTS[cat]
        targets = pick_targets(dictionary, count * 4, SEED + n_edit)
        added = 0
        for w in targets:
            if added >= count:
                break
            for _try in range(20):
                bad, ops = multi_misspell(w, n_edit, rng)
                if bad == w:
                    continue
                d = levenshtein(w, bad)
                if d >= n_edit:
                    queries.append({"query": bad, "truth": w,
                                    "category": cat, "edits": n_edit,
                                    "distance": d})
                    added += 1
                    break

    # "hard" queries: two-edit mistakes whose neighbourhood is crowded -
    # many dictionary words sit within the threshold, so ranking is
    # genuinely difficult. Pick the targets with the most neighbours.
    candidates = pick_targets(dictionary, 30, SEED + 99)
    scored = []
    for w in candidates:
        scored.append((neighbour_count(w, dictionary, THRESHOLD), w))
    scored.sort(reverse=True)
    added = 0
    for _, w in scored:
        if added >= ACC_COUNTS["hard"]:
            break
        for _try in range(20):
            bad, ops = multi_misspell(w, 2, rng)
            if bad != w and levenshtein(w, bad) >= 2:
                queries.append({"query": bad, "truth": w,
                                "category": "hard", "edits": 2,
                                "distance": levenshtein(w, bad)})
                added += 1
                break

    # "no_candidate" queries: random strings far from every dictionary
    # word, so thresholded approaches must return nothing.
    letters = "abcdefghijklmnopqrstuvwxyz"
    added = 0
    tries = 0
    while added < ACC_COUNTS["no_candidate"] and tries < 200:
        tries += 1
        q = "".join(rng.choice(letters)
                    for _ in range(rng.randrange(6, 10)))
        # far from everything? check the cheapest possible distance
        if min(levenshtein(q, w) for w in dictionary) > THRESHOLD:
            queries.append({"query": q, "truth": "", "category":
                            "no_candidate", "edits": 0,
                            "distance": -1})
            added += 1

    return queries


def evaluate_accuracy():
    print("=" * 64)
    print("PART 1 - Accuracy evaluation (Top-1 / Top-3 / Top-5)")
    print("=" * 64)

    dictionary = load_base_dictionary()
    words = clean_dictionary(dictionary)
    queries = build_accuracy_queries(words)

    stats = {name: {"top1": 0, "top3": 0, "top5": 0}
             for name in APPROACHES}
    n_truth = 0
    details = []

    for q in queries:
        truth = q["truth"]
        row = {"query": q["query"], "truth": truth,
               "category": q["category"], "edits": q["edits"],
               "distance": q["distance"]}
        if truth:
            n_truth += 1
        for name in APPROACHES:
            ranked = rank_words_on(name, q["query"], words)
            rank = truth_rank(ranked, truth) if truth else -1
            hit1 = rank == 1
            hit3 = 1 <= rank <= 3
            hit5 = 1 <= rank <= 5
            if truth:
                stats[name]["top1"] += int(hit1)
                stats[name]["top3"] += int(hit3)
                stats[name]["top5"] += int(hit5)
            # encode: rank of truth (1-5), 0 = missed, - = no truth
            row[name] = rank if truth else ("none" if not ranked else "x")
        details.append(row)
        if truth:
            print(f"  [{q['category']:<12}] '{q['query']}' -> '{truth}' "
                  f"(d={q['distance']}): " +
                  "  ".join(f"{n}=r{row[n]}" for n in APPROACHES))
        else:
            print(f"  [no_candidate] '{q['query']}': " +
                  "  ".join(f"{n}={row[n]}" for n in APPROACHES))

    print(f"\n  {n_truth} queries with a true word "
          f"(+{len(queries) - n_truth} no-candidate queries)")
    print(f"  {'approach':<16} {'Top-1':>14} {'Top-3':>14} {'Top-5':>14}")
    for name in APPROACHES:
        t1 = stats[name]["top1"] / n_truth * 100
        t3 = stats[name]["top3"] / n_truth * 100
        t5 = stats[name]["top5"] / n_truth * 100
        print(f"  {name:<16} {t1:5.1f}% ({stats[name]['top1']:>2}/{n_truth})"
              f" {t3:5.1f}% ({stats[name]['top3']:>2}/{n_truth})"
              f" {t5:5.1f}% ({stats[name]['top5']:>2}/{n_truth})")

    # Per-category breakdown so weaknesses are visible, not hidden.
    cats = sorted({q["category"] for q in queries})
    print("\n  Top-1 accuracy by category:")
    print(f"  {'category':<14} {'n':>3} " +
          " ".join(f"{n:>14}" for n in APPROACHES))
    for cat in cats:
        members = [r for r in details
                   if r["category"] == cat and r["truth"]]
        if not members:
            continue
        cells = []
        for name in APPROACHES:
            hits = sum(1 for r in members if r[name] == 1)
            cells.append(f"{hits / len(members) * 100:5.0f}%")
        print(f"  {cat:<14} {len(members):>3} " + " ".join(cells))

    # No-candidate behaviour: thresholded approaches should return [].
    nc = [r for r in details if r["category"] == "no_candidate"]
    if nc:
        for name in ("length_filter", "banded_dp"):
            good = sum(1 for r in nc if r[name] == "none")
            print(f"  no-candidate: {name} returned empty for "
                  f"{good}/{len(nc)} queries")

    return stats, details, words


# ---------------------------------------------------------------------------
# Part 2 - Benchmark across dictionary sizes
# ---------------------------------------------------------------------------

def measure_preprocess(raw_dictionary):
    """Peak memory used by clean_dictionary (dictionary preprocessing)."""
    tracemalloc.start()
    words = clean_dictionary(raw_dictionary)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return words, peak


def timed_run(name, query, words):
    """One timed run + tracemalloc peak for the ranking core only."""
    t0 = time.perf_counter()
    rank_words_on(name, query, words)
    elapsed = time.perf_counter() - t0

    tracemalloc.start()
    rank_words_on(name, query, words)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return elapsed, peak


def benchmark():
    print("\n" + "=" * 64)
    print("PART 2 - Benchmark across dictionary sizes")
    print("=" * 64)

    rows = []
    graph_data = {name: {"size": [], "time": [], "mem": []}
                  for name in APPROACHES}
    preprocess_mem = {}

    for size in SIZES:
        raw = get_dictionary(size=size, seed=SEED)
        words, prep_peak = measure_preprocess(raw)
        preprocess_mem[size] = prep_peak
        queries = make_queries(words, N_QUERIES, SEED + size)
        min_len = min(len(w) for w in words)
        max_len = max(len(w) for w in words)
        char_info = (f"{len(queries)} single-edit queries; "
                     f"word len {min_len}-{max_len}; k={THRESHOLD}")

        for name in APPROACHES:
            repeat_times = []
            peak_m = 0
            for _ in range(REPEATS):
                total_t = 0.0
                for bad, _, _ in queries:
                    dt, dm = timed_run(name, bad, words)
                    total_t += dt
                    peak_m = max(peak_m, dm)
                repeat_times.append(total_t)

            # average of repeats (less noise than a single run)
            avg_t = sum(repeat_times) / len(repeat_times)
            per_query_ms = avg_t / len(queries) * 1000

            if name == "full_dp":
                obs = ("Exact distances for all words; "
                       "highest O(N*L^2) time")
            elif name == "length_filter":
                obs = "Skips |dlen|>k; same exact full DP on survivors"
            else:
                obs = "Fastest; DP memory is two rows only"

            rows.append({
                "dictionary_size": size,
                "input_characteristics": char_info,
                "approach": name,
                "queries": len(queries),
                "avg_total_seconds": round(avg_t, 4),
                "ms_per_query": round(per_query_ms, 3),
                "preprocess_peak_bytes": prep_peak,
                "algorithm_peak_bytes": peak_m,
                "observations": obs,
            })
            graph_data[name]["size"].append(size)
            graph_data[name]["time"].append(per_query_ms)
            graph_data[name]["mem"].append(peak_m)

            print(f"  size={size:>5}  {name:<16} "
                  f"{per_query_ms:8.3f} ms/query   "
                  f"alg peak {peak_m/1024:8.1f} KiB   "
                  f"preprocess {prep_peak/1024:8.1f} KiB")

    # Save CSV
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(CSV_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n  Results saved to {CSV_PATH}")

    return rows, graph_data, preprocess_mem


# ---------------------------------------------------------------------------
# Part 3 - Graphs
# ---------------------------------------------------------------------------

def make_graphs(graph_data, preprocess_mem):
    os.makedirs(GRAPHS_DIR, exist_ok=True)
    colors = {"full_dp": "#d62728", "length_filter": "#1f77b4",
              "banded_dp": "#2ca02c"}
    labels = {"full_dp": "Full DP",
              "length_filter": "Length filter + Full DP",
              "banded_dp": "Banded DP (threshold)"}

    # --- Runtime graph (log-log) ---
    fig, ax = plt.subplots(figsize=(8, 5))
    for name, d in graph_data.items():
        ax.plot(d["size"], d["time"], marker="o", color=colors[name],
                label=labels[name])
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Dictionary size (number of words)")
    ax.set_ylabel("Average runtime per query (ms, log scale)")
    ax.set_title("DSA-72: Runtime vs Dictionary Size "
                 f"(threshold={THRESHOLD}, top_k={TOP_K}, "
                 f"avg of {REPEATS} repeats)")
    ax.grid(True, which="both", ls="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    path1 = os.path.join(GRAPHS_DIR, "runtime_vs_dict_size.png")
    fig.savefig(path1, dpi=150)
    plt.close(fig)
    print(f"  Graph saved: {path1}")

    # --- Memory graph: algorithm-only peak + preprocessing reference ---
    fig, ax = plt.subplots(figsize=(8, 5))
    for name, d in graph_data.items():
        ax.plot(d["size"], [m / 1024 for m in d["mem"]], marker="s",
                color=colors[name], label=labels[name])
    sizes = sorted(preprocess_mem)
    ax.plot(sizes, [preprocess_mem[s] / 1024 for s in sizes],
            color="gray", ls="--", marker="^",
            label="Dictionary preprocessing (shared, excluded)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Dictionary size (number of words)")
    ax.set_ylabel("Peak algorithm memory per query (KiB, log scale)")
    ax.set_title("DSA-72: Algorithm Memory vs Dictionary Size "
                 f"(pre-cleaned dictionary, threshold={THRESHOLD})")
    ax.grid(True, which="both", ls="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    path2 = os.path.join(GRAPHS_DIR, "memory_vs_dict_size.png")
    fig.savefig(path2, dpi=150)
    plt.close(fig)
    print(f"  Graph saved: {path2}")


# ---------------------------------------------------------------------------
# Part 4 - Environment record (reproducibility)
# ---------------------------------------------------------------------------

def write_environment():
    import matplotlib as mpl
    lines = [
        "DSA-72 benchmark environment",
        "=" * 40,
        f"python: {sys.version.split()[0]} ({sys.executable})",
        f"platform: {platform.platform()}",
        f"machine: {platform.machine()}",
        f"processor: {platform.processor() or 'n/a'}",
        f"matplotlib: {mpl.__version__}",
        f"timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"config: sizes={SIZES}, queries/size={N_QUERIES}, "
        f"threshold={THRESHOLD}, top_k={TOP_K}, repeats={REPEATS}, "
        f"seed={SEED}",
        "notes: timing = average of repeats, measured without tracemalloc;",
        "memory = tracemalloc peak of ranking core on pre-cleaned words;",
        "dictionary preprocessing memory reported separately in CSV.",
    ]
    with open(ENV_PATH, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"  Environment saved to {ENV_PATH}")


# ---------------------------------------------------------------------------

def main():
    print("DSA-72 Benchmark")
    print(f"Config: sizes={SIZES}, queries/size={N_QUERIES}, "
          f"threshold={THRESHOLD}, top_k={TOP_K}, repeats={REPEATS}")

    _, acc_details, acc_words = evaluate_accuracy()

    # Save per-query accuracy detail for the report appendix.
    acc_path = os.path.join(RESULTS_DIR, "accuracy_details.csv")
    os.makedirs(RESULTS_DIR, exist_ok=True)
    fieldnames = ["query", "truth", "category", "edits", "distance"]
    for name in APPROACHES:
        fieldnames.append(name)
    with open(acc_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(acc_details)
    print(f"  Accuracy details saved to {acc_path}")

    rows, graph_data, preprocess_mem = benchmark()
    make_graphs(graph_data, preprocess_mem)
    write_environment()

    print("\nDone. See results/ for CSVs, environment and graphs.")


if __name__ == "__main__":
    main()
