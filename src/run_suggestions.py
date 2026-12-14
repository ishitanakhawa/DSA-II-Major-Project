import argparse
import sys
import os

# Allow running this file directly from src/.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from spell_ranking import (full_dp_rank, length_filter_rank,
                           banded_dp_rank)
from dictionary import get_dictionary


def print_rank(title, ranked):
    print(f"\n{title}")
    print("-" * 50)
    if not ranked:
        print("  (no candidates within threshold)")
        return
    for i, (word, dist) in enumerate(ranked, 1):
        print(f"  {i}. {word:<15} distance = {dist}")


def main():
    parser = argparse.ArgumentParser(
        description="Spelling Suggestion Ranker (DSA-72)")
    parser.add_argument("query", help="the misspelled word to correct")
    parser.add_argument("--top", type=int, default=5,
                        help="number of suggestions to show (default 5)")
    parser.add_argument("--threshold", type=int, default=3,
                        help="distance threshold for filter/banded "
                             "approaches (default 3)")
    parser.add_argument("--size", type=int, default=None,
                        help="dictionary size (default: built-in small dict)")
    parser.add_argument("--damerau", action="store_true",
                        help="use transposition-aware distance for full DP")
    args = parser.parse_args()

    # Validate the documented constraints: top_k >= 1, threshold >= 0.
    if args.top < 1:
        parser.error("--top must be a positive integer (>= 1), "
                     f"got {args.top}")
    if args.threshold < 0:
        parser.error("--threshold must be non-negative (>= 0), "
                     f"got {args.threshold}")

    dictionary = get_dictionary(size=args.size)
    print(f"Query     : '{args.query}'")
    print(f"Dictionary: {len(dictionary)} campus-directory words")
    print(f"Top-K     : {args.top}   Threshold: {args.threshold}")

    print_rank("APPROACH 1 - Full DP (Levenshtein%s)" %
               (" + Damerau" if args.damerau else ""),
               full_dp_rank(args.query, dictionary, args.top,
                            damerau=args.damerau))

    print_rank(f"APPROACH 2 - Length filter (<= {args.threshold}) + Full DP",
               length_filter_rank(args.query, dictionary, args.top,
                                  args.threshold, damerau=args.damerau))

    print_rank(f"APPROACH 3 - Banded DP (band threshold = {args.threshold})",
               banded_dp_rank(args.query, dictionary, args.top,
                              args.threshold))


if __name__ == "__main__":
    main()
