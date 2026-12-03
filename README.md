# textstat

Word, line, character, sentence and paragraph counts for text files —
plus a reading-time estimate and the most frequent words. Pure Python
standard library, no dependencies.

## Install

```sh
pip install .
```

## Usage

```sh
textstat essay.txt
textstat chapter1.txt chapter2.txt
textstat notes/ --recursive
textstat essay.txt --json
textstat essay.txt --top 10 --all-words
```

Example output:

```text
essay.txt:
  lines: 42 (3 blank)
  words: 812
  characters: 5120 (4231 excluding whitespace)
  sentences: 57
  paragraphs: 9
  average word length: 4.7
  longest word: straightforward
  reading time: 4m 4s (@ 200 wpm)
  top words: essay (12), example (9), data (8), analysis (7), result (6)
```

With several files, a `TOTAL` block is printed at the end (top words are
per-file only, never merged). `--json` emits one object per file instead,
with a `TOTAL` object appended when there is more than one file.

## Options

| Flag | Meaning |
| ---- | ------- |
| `--json` | Machine-readable JSON output |
| `--recursive`, `-r` | Scan directories recursively |
| `--top N` | Number of top words to show (0 hides them; default 5) |
| `--all-words` | Include stopwords (the, and, of, ...) in top words |
| `--wpm N` | Reading speed in words per minute (default 200) |

Exit code is 1 if any file cannot be read (missing, a directory without
`--recursive`, or not valid UTF-8); the other files are still analysed.
Exit code 2 means a usage error.

## How counting works

- **Words** are letter sequences (contractions and hyphenated words count
  as one), plus numbers such as `3.14`.
- **Sentences** end at `.`, `!` or `?` followed by whitespace or
  end-of-text, so `3.14` does not count as a sentence break and `...`
  counts once.
- **Paragraphs** are blocks of text separated by blank lines.
- **Top words** are case-insensitive and skip a small built-in list of
  common English stopwords unless `--all-words` is given; ties are broken
  alphabetically so output is deterministic.
