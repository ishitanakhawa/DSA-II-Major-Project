import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
SYSTEM_DICT = "/usr/share/dict/words"


def load_base_dictionary(path=None):
    """
    Load words from a text file (one word per line).
    Lowercases, strips whitespace, drops empties and duplicates.
    """
    if path is None:
        path = os.path.join(DATA_DIR, "dictionary.txt")
    words = []
    seen = set()
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            w = line.strip().lower()
            # keep words and codes like "lab101": letters/digits, at
            # least one letter, reasonable length
            if (w.isalnum() and any(c.isalpha() for c in w)
                    and 2 <= len(w) <= 15 and w not in seen):
                seen.add(w)
                words.append(w)
    return words


def _system_words():
    """Read /usr/share/dict/words if present; return cleaned word list."""
    if not os.path.exists(SYSTEM_DICT):
        return []
    words = []
    seen = set()
    with open(SYSTEM_DICT, "r", encoding="latin-1") as f:
        for line in f:
            w = line.strip().lower()
            if w.isalpha() and 3 <= len(w) <= 12 and w not in seen:
                seen.add(w)
                words.append(w)
    return words


def _synthetic_words(count, seed=42):
    """Fallback: generate simple random lowercase words if system dict is missing."""
    rng = random.Random(seed)
    letters = "abcdefghijklmnopqrstuvwxyz"
    words = []
    seen = set()
    while len(words) < count:
        length = rng.randint(4, 10)
        w = ""
        for _ in range(length):
            w += rng.choice(letters)
        if w not in seen:
            seen.add(w)
            words.append(w)
    return words


def get_dictionary(size=None, seed=42):
    """
    Return a dictionary (list of unique lowercase words).

    size=None  -> the shipped data/dictionary.txt (small demo dictionary).
    size=N     -> up to N words, preferring real words from the system
                  dictionary, padded with synthetic words if needed.
    """
    if size is None:
        return load_base_dictionary()

    pool = _system_words()

    # Deterministic shuffle so every run uses the same subset.
    rng = random.Random(seed)
    rng.shuffle(pool)

    words = pool[:size]
    if len(words) < size:
        existing = set(words)
        for w in _synthetic_words(size - len(words), seed=seed + 1):
            if w not in existing:
                existing.add(w)
                words.append(w)
    return words[:size]


def misspell(word, rng):
    """
    Create ONE deliberate misspelling of `word` using a random edit:
    substitution, insertion, deletion, or adjacent transposition.
    Returns (misspelled_word, edit_type).
    """
    w = list(word)
    if len(w) < 2:
        return word + "x", "insertion"

    op = rng.choice(["substitute", "insert", "delete", "transpose"])

    if op == "substitute":
        i = rng.randrange(len(w))
        letters = "abcdefghijklmnopqrstuvwxyz"
        w[i] = rng.choice(letters)
    elif op == "insert":
        i = rng.randrange(len(w) + 1)
        w.insert(i, rng.choice("abcdefghijklmnopqrstuvwxyz"))
    elif op == "delete":
        i = rng.randrange(len(w))
        del w[i]
    else:  # transpose two adjacent characters
        i = rng.randrange(len(w) - 1)
        w[i], w[i + 1] = w[i + 1], w[i]

    return "".join(w), op


def multi_misspell(word, n_edits, rng):
    """
    Apply `misspell` n_edits times in a row to build a harder query
    (two-edit, three-edit mistakes, ...). Returns (bad_word, ops) where
    ops is the list of edit types that were applied.
    """
    bad = word
    ops = []
    for _ in range(n_edits):
        bad, op = misspell(bad, rng)
        ops.append(op)
    return bad, ops
