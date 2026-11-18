"""Rough syllable counts for English words. The teleprompter's pacer gives each word time in proportion to its syllables,
so this only has to be about right; a project can pin unusual tokens in its "syllables" setting (version numbers, names
of variables, anything read out letter by letter)."""
import re

FIXED = {
    "didn't": 2, "doesn't": 2, "isn't": 2, "wasn't": 2, "hasn't": 2, "hadn't": 2, "couldn't": 2, "wouldn't": 2, "shouldn't": 2, "haven't": 2,
    "don't": 1, "can't": 1, "won't": 1, "aren't": 1, "weren't": 1,
    'every': 2, 'different': 2, 'several': 2, 'interesting': 3, 'business': 2, 'usually': 3, 'usual': 3, 'actually': 3, 'basically': 3,
    'area': 3, 'idea': 3, 'video': 3, 'create': 2, 'being': 2, 'doing': 2, 'going': 2, 'really': 2, 'real': 1, 'science': 2, 'quiet': 2, 'client': 2,
    'the': 1, 'people': 2, 'able': 2, 'table': 2, 'simple': 2, 'little': 2, 'file': 1, 'files': 1, 'while': 1, 'our': 1, 'hour': 1, 'hours': 1,
    'javascript': 3, 'typescript': 2, 'python': 2, 'api': 3, 'cli': 3, 'sdk': 3, 'url': 3, 'ui': 2, 'ai': 2, 'vs': 2, 'cd': 2, 'json': 2, 'html': 4, 'css': 3,
    'github': 2, 'markdown': 2, 'ripgrep': 2, 'bash': 1, 'git': 1, 'claude': 1, 'experimental': 5, 'variable': 4, 'environment': 4, 'session': 2,
    'gateway': 2, 'requirement': 3, 'requirements': 3, 'console': 2, 'rule': 1, 'rules': 1, 'role': 1,
    'something': 2, 'sometimes': 2, 'somewhere': 2, 'everything': 3, 'anything': 3, 'nothing': 2,
}
DIGITS = {'0': 2, '1': 1, '2': 1, '3': 1, '4': 1, '5': 1, '6': 1, '7': 2, '8': 1, '9': 1}


def bare(token):
    """The token without the punctuation and quotes around it."""
    return re.sub(r"^[^\w]+|[^\w]+$", '', token)


def count(token, pinned=None):
    t = bare(token)
    if pinned and t in pinned: return int(pinned[t])
    if not t: return 0
    low = t.lower().replace('’', "'")
    if low in FIXED: return FIXED[low]
    stem = re.sub(r"'(s|d|ll|re|ve|m)$", '', low)
    if stem in FIXED: return FIXED[stem]
    if re.fullmatch(r"[\d.,:]+", low):                                  # numbers read out digit by digit, "point" for a dot
        return max(1, sum(DIGITS.get(c, 0) for c in low) + low.strip('.').count('.'))
    if re.search(r"[-_/]", low):                                         # joined words: count each part
        return max(1, sum(count(p, pinned) for p in re.split(r"[-_/]+", t) if p))
    if re.search(r"[a-z][A-Z]", t):                                      # camelCase: count each part
        return max(1, sum(count(p, pinned) for p in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", t)))
    if t.isupper() and len(t) <= 4 and not re.search(r"[AEIOUY]", t): return len(t)   # letters said one by one: SRC, HTTP
    w = re.sub(r"'s$|'d$|'ll$|'re$|'ve$|'m$", '', low); w = re.sub(r"[^a-z]", '', w)
    if not w: return 1
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith('e') and not re.search(r'[^aeiouy]le$|ee$|ye$', w[-4:] if len(w) > 3 else w) and n > 1: n -= 1   # silent e: make, code, console (not table)
    elif re.search(r"[^aeiouy]es$", w) and not re.search(r"(?:[cgsxz]|ch|sh|[^aeiouy]l)es$", w) and n > 1: n -= 1  # makes, files (not changes, uses)
    elif re.search(r"[^aeioutd]ed$", w) and n > 1: n -= 1                                               # stopped, asked (not edited, added)
    n += len(re.findall(r"(?<![ct])ia(?!n$)|eo|iu|[^q]ua(?!r)|io(?!n)|ying|uou|(?<=[^aeiouy]{2})ier$|(?<=f)ier$", w))                   # vowels said separately: var-i-a-ble, vid-e-o
    return max(1, n)


if __name__ == '__main__':
    import sys
    for w in sys.argv[1:]: print(w, count(w))
