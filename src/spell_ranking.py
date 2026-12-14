def levenshtein(a, b, damerau=False):

    m, n = len(a), len(b)

    # dp table with (m+1) rows and (n+1) columns
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    # First row and column: distance from/to the empty string.
    # These lines also handle the cases where a or b is empty.
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                # characters match, no edit needed
                dp[i][j] = dp[i - 1][j - 1]
            else:
                # cheapest of: delete, insert, substitute
                dp[i][j] = 1 + min(
                    dp[i - 1][j],      # delete a[i-1]
                    dp[i][j - 1],      # insert b[j-1]
                    dp[i - 1][j - 1],  # substitute
                )
            # Damerau: "ab" -> "ba" is one swap, cost 1
            if (damerau and i > 1 and j > 1
                    and a[i - 1] == b[j - 2]
                    and a[i - 2] == b[j - 1]):
                dp[i][j] = min(dp[i][j], dp[i - 2][j - 2] + 1)

    return dp[m][n]


def banded_levenshtein(a, b, threshold):

    m, n = len(a), len(b)

    # Quick reject: length gap alone already exceeds the threshold.
    if abs(m - n) > threshold:
        return None

    INF = float("inf")
    # Keep two 1D rows instead of the whole table to save memory.
    prev = [INF] * (n + 1)

    for i in range(m + 1):
        curr = [INF] * (n + 1)
        # Only fill columns inside the diagonal band |i - j| <= threshold.
        lo = max(0, i - threshold)
        hi = min(n, i + threshold)
        # 2k+1 {2*3+1=7} 7 cells per row and columns.
        for j in range(lo, hi + 1):
            if i == 0 and j == 0:
                curr[j] = 0
            elif i == 0:
                curr[j] = j            # only insertions possible
            elif j == 0:
                curr[j] = i            # only deletions possible
            elif a[i - 1] == b[j - 1]:
                curr[j] = prev[j - 1]
            else:
                curr[j] = 1 + min(
                    prev[j],      # delete
                    curr[j - 1],  # insert
                    prev[j - 1],  # substitute
                )

        prev = curr

    result = prev[n]
    if result == INF or result > threshold:
        return None
    return result


def clean_dictionary(dictionary):
    """
    Normalise the dictionary:
      * lowercase every word
      * drop empty entries
      * remove duplicates (keep first occurrence order)
    """
    seen = set()
    words = []
    for w in dictionary:
        w = w.strip().lower()
        if w and w not in seen:
            seen.add(w)
            words.append(w)
    return words


def rank_words(scored, top_k):
 
    scored.sort()
    return [(word, dist) for dist, word in scored[:top_k]]


def full_dp_rank(query, dictionary, top_k=5, damerau=False):
    
    words = clean_dictionary(dictionary)
    return full_dp_rank_words(query, words, top_k, damerau)


def full_dp_rank_words(query, words, top_k=5, damerau=False):
   
    query = query.strip().lower()
    scored = []
    for word in words:
        d = levenshtein(query, word, damerau=damerau)
        scored.append((d, word))

    return rank_words(scored, top_k)


def length_filter_rank(query, dictionary, top_k=5, threshold=3,
                       damerau=False):

    words = clean_dictionary(dictionary)
    return length_filter_rank_words(query, words, top_k, threshold,
                                    damerau)


def length_filter_rank_words(query, words, top_k=5, threshold=3,
                             damerau=False):
    
    query = query.strip().lower()
    qlen = len(query)

    scored = []
    for word in words:
        if abs(qlen - len(word)) > threshold:
            continue
        d = levenshtein(query, word, damerau=damerau)
        scored.append((d, word))

    return rank_words(scored, top_k)


def banded_dp_rank(query, dictionary, top_k=5, threshold=3):
 
    words = clean_dictionary(dictionary)
    return banded_dp_rank_words(query, words, top_k, threshold)


def banded_dp_rank_words(query, words, top_k=5, threshold=3):

    query = query.strip().lower()

    scored = []
    for word in words:
        d = banded_levenshtein(query, word, threshold)
        if d is not None:
            scored.append((d, word))

    return rank_words(scored, top_k)


def suggest_all(query, dictionary, top_k=5, threshold=3):
  
    return {
        "full_dp": full_dp_rank(query, dictionary, top_k),
        "length_filter": length_filter_rank(
            query, dictionary, top_k, threshold),
        "banded_dp": banded_dp_rank(query, dictionary, top_k, threshold),
    }
