"""textstat — text file statistics.

Counts lines, words, characters, sentences and paragraphs, estimates
reading time, and lists the most frequent words. Pure standard library.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

__version__ = "1.0.0"

DEFAULT_WPM = 200
DEFAULT_TOP = 5

# Small built-in stopword list: the most common English function words.
# Top-words output skips these unless ``include_stopwords`` is set.
STOPWORDS = frozenset(
    """
    a an the and or but if then else when at by for with about against
    between into through during before after above below to from up down
    in out on off over under again further once here there all any both
    each few more most other some such no nor not only own same so than
    too very can will just should now is am are was were be been being
    have has had having do does did doing would could shall may might
    i you he she it we they me him her us them my your his its our their
    this that these those as of
    """.split()
)

_WORD_RE = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*|\d+(?:\.\d+)?")
_SENTENCE_RE = re.compile(r"[.!?]+(?=\s|$)")
_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")


def tokenize(text: str) -> list[str]:
    """Split text into words (letters, contractions, hyphenated words, numbers)."""
    return _WORD_RE.findall(text)


def count_sentences(text: str) -> int:
    """Count sentence terminators (. ! ?) that end a sentence."""
    return len(_SENTENCE_RE.findall(text))


def count_paragraphs(text: str) -> int:
    """Count blank-line-separated blocks of non-empty text."""
    if not text.strip():
        return 0
    return len([p for p in _PARAGRAPH_SPLIT_RE.split(text) if p.strip()])


def top_words(words: list[str], n: int, include_stopwords: bool = False) -> list[dict]:
    """Most frequent words, lowercased; ties broken alphabetically."""
    lowered = [w.lower() for w in words]
    if not include_stopwords:
        lowered = [w for w in lowered if w not in STOPWORDS]
    counts = Counter(lowered)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"word": w, "count": c} for w, c in ranked[:n]]


def format_duration(total_seconds: float) -> str:
    """Format seconds as 'Xm Ys' or 'Zs'."""
    seconds = int(round(total_seconds))
    minutes, secs = divmod(seconds, 60)
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def analyze_text(text: str, *, wpm: int = DEFAULT_WPM, top: int = DEFAULT_TOP,
                 include_stopwords: bool = False) -> dict:
    """Compute statistics for a string of text."""
    words = tokenize(text)
    lines = text.splitlines()
    chars = len(text)
    chars_no_space = len(re.sub(r"\s", "", text))
    word_count = len(words)
    avg_len = round(sum(len(w) for w in words) / word_count, 1) if words else 0.0
    longest = max(words, key=len) if words else ""
    reading_seconds = (word_count / wpm * 60) if wpm > 0 else 0.0
    return {
        "lines": len(lines),
        "blank_lines": sum(1 for line in lines if not line.strip()),
        "words": word_count,
        "characters": chars,
        "characters_no_spaces": chars_no_space,
        "sentences": count_sentences(text),
        "paragraphs": count_paragraphs(text),
        "average_word_length": avg_len,
        "longest_word": longest,
        "reading_time_seconds": round(reading_seconds, 1),
        "reading_time": format_duration(reading_seconds),
        "top_words": top_words(words, top, include_stopwords) if top > 0 else [],
    }


def analyze_file(path: Path, **kwargs) -> dict:
    """Read a UTF-8 text file and return its statistics (plus byte size)."""
    data = path.read_bytes()
    text = data.decode("utf-8")
    result = {"file": str(path), "bytes": len(data)}
    result.update(analyze_text(text, **kwargs))
    return result


def collect_paths(inputs: list[str], recursive: bool) -> tuple[list[Path], list[str]]:
    """Expand CLI inputs into files; returns (files, errors)."""
    files: list[Path] = []
    errors: list[str] = []
    for raw in inputs:
        path = Path(raw)
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            if recursive:
                files.extend(sorted(p for p in path.rglob("*") if p.is_file()))
            else:
                errors.append(f"{raw}: is a directory (use --recursive to scan it)")
        else:
            errors.append(f"{raw}: no such file or directory")
    return files, errors


def format_human(result: dict) -> str:
    """Render one file's statistics as readable text."""
    lines = [f"{result['file']}:"]
    lines.append(f"  lines: {result['lines']} ({result['blank_lines']} blank)")
    lines.append(f"  words: {result['words']}")
    lines.append(
        f"  characters: {result['characters']} "
        f"({result['characters_no_spaces']} excluding whitespace)"
    )
    lines.append(f"  sentences: {result['sentences']}")
    lines.append(f"  paragraphs: {result['paragraphs']}")
    lines.append(f"  average word length: {result['average_word_length']}")
    if result["longest_word"]:
        lines.append(f"  longest word: {result['longest_word']}")
    lines.append(f"  reading time: {result['reading_time']} (@ {DEFAULT_WPM} wpm)")
    if result["top_words"]:
        top = ", ".join(f"{t['word']} ({t['count']})" for t in result["top_words"])
        lines.append(f"  top words: {top}")
    return "\n".join(lines)


def _total(results: list[dict]) -> dict:
    """Aggregate per-file results into a TOTAL row (top words not merged)."""
    total = {
        "file": "TOTAL",
        "bytes": sum(r["bytes"] for r in results),
        "lines": sum(r["lines"] for r in results),
        "blank_lines": sum(r["blank_lines"] for r in results),
        "words": sum(r["words"] for r in results),
        "characters": sum(r["characters"] for r in results),
        "characters_no_spaces": sum(r["characters_no_spaces"] for r in results),
        "sentences": sum(r["sentences"] for r in results),
        "paragraphs": sum(r["paragraphs"] for r in results),
        "average_word_length": 0.0,
        "longest_word": "",
        "reading_time_seconds": 0.0,
        "reading_time": "",
        "top_words": [],
    }
    if total["words"]:
        total["average_word_length"] = round(
            sum(r["average_word_length"] * r["words"] for r in results) / total["words"], 1
        )
    longest = [r["longest_word"] for r in results if r["longest_word"]]
    if longest:
        total["longest_word"] = max(longest, key=len)
    total["reading_time_seconds"] = round(
        sum(r["reading_time_seconds"] for r in results), 1
    )
    total["reading_time"] = format_duration(total["reading_time_seconds"])
    return total


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns 0 on success, 1 if any file failed, 2 on usage error."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="textstat",
        description="Report word, line, character, sentence and paragraph counts "
        "for text files, with reading-time estimates and top words.",
    )
    parser.add_argument("paths", nargs="+", help="text files (or directories with --recursive)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--recursive", "-r", action="store_true",
                        help="scan directories recursively")
    parser.add_argument("--top", type=int, default=DEFAULT_TOP,
                        help="number of top words to show (0 to hide; default 5)")
    parser.add_argument("--all-words", action="store_true",
                        help="include stopwords in the top-words list")
    parser.add_argument("--wpm", type=int, default=DEFAULT_WPM,
                        help="reading speed in words per minute (default 200)")
    args = parser.parse_args(argv)

    if args.top < 0:
        parser.error("--top must be 0 or greater")
    if args.wpm <= 0:
        parser.error("--wpm must be greater than 0")

    files, errors = collect_paths(args.paths, args.recursive)
    results: list[dict] = []
    for path in files:
        try:
            results.append(
                analyze_file(path, wpm=args.wpm, top=args.top,
                             include_stopwords=args.all_words)
            )
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{path}: {exc}")

    if args.json:
        if len(results) > 1:
            results.append(_total(results))
        print(json.dumps(results, indent=2))
    else:
        for result in results:
            print(format_human(result))
        if len(results) > 1:
            print(format_human(_total(results)))

    for error in errors:
        print(f"textstat: error: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
