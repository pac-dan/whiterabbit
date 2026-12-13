"""Shared checks for the inner pages (Dan, 12 Dec 2026). The wording method, copied from getslopes.com:
a small label, a headline that is an order or the rider's own sentence, then one or two plain sentences.
Nothing about us that a rider would not ask, and none of the patterns that read as machine-written."""
import re
from html import unescape

PATTERNS = {
    'a list of things we are not': r'\bNo [a-z]+(?: [a-z]+)?(?:,| and) no\b',
    'not X but Y': r"\b(?:not just|not only|isn't just|is not just|more than just)\b",
    'a question we answer ourselves': r'\b(?:The result|The best part|The catch)\?',
    'a long dash': '[\u2014\u2013]',
    'filler words': r'\b(?:seamless|unlock|elevate|unforgettable|passionate|curated|vibrant|nestled|experience the)\b',
    'an exclamation mark': '!',
    'the lines Dan threw out': r'No office|sales team|is the two of us',
}
# The public site sells nothing (Dan, 10 Dec 2026).
SELLING = ('book now', 'buy', 'price', 'package', 'deal', '\u20ac', 'what it costs')


def main_html(client, path):
    html = unescape(client.get(path).get_data(as_text=True))
    return re.search(r'<main\b.*?</main>', html, re.S).group(0)


def words(fragment):
    fragment = re.sub(r'<(script|style|svg)\b.*?</\1>', ' ', fragment, flags=re.S)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment)).strip()


def check_words(text, selling=True):
    for name, pattern in PATTERNS.items():
        found = re.findall(pattern, text, flags=re.I)
        assert not found, (name, found)
    if selling:
        for word in SELLING:
            assert word not in text.lower(), word


def check_lines(lines, most=2, longest=22):
    """Each line is at most `most` sentences, none longer than `longest` words."""
    for line in lines:
        sentences = [s for s in re.split(r'(?<=[.?])\s+', line) if s]
        assert len(sentences) <= most, line
        assert all(len(s.split()) <= longest for s in sentences), line


def titles(fragment):
    """The page's h1 and h2 texts, in order."""
    return [words(h) for h in re.findall(r'<h[12]\b[^>]*>(.*?)</h[12]>', fragment, re.S)]
