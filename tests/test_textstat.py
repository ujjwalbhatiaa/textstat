"""Tests for textstat."""

import json

import pytest

from textstat import (
    analyze_file,
    analyze_text,
    collect_paths,
    count_paragraphs,
    count_sentences,
    format_duration,
    main,
    tokenize,
    top_words,
)

SAMPLE = "Hello world. This is a test.\n\nSecond paragraph here!"


# --- tokenize -----------------------------------------------------------

def test_tokenize_simple():
    assert tokenize("one two three") == ["one", "two", "three"]


def test_tokenize_contractions_and_hyphens():
    assert tokenize("don't well-known state-of-the-art") == [
        "don't",
        "well-known",
        "state-of-the-art",
    ]


def test_tokenize_numbers():
    assert tokenize("version 3.14 and 42") == ["version", "3.14", "and", "42"]


def test_tokenize_empty():
    assert tokenize("") == []
    assert tokenize("   \n\t  ") == []


def test_tokenize_strips_punctuation():
    assert tokenize("(hello), [world]; 'quoted'!") == ["hello", "world", "quoted"]


# --- sentences / paragraphs ---------------------------------------------

def test_count_sentences_basic():
    assert count_sentences("One. Two! Three?") == 3


def test_count_sentences_ellipsis_counts_once():
    assert count_sentences("Wait... really?") == 2


def test_count_sentences_decimal_not_a_sentence():
    assert count_sentences("The value is 3.14 today") == 0


def test_count_sentences_no_terminator():
    assert count_sentences("no ending punctuation") == 0


def test_count_paragraphs_two_blocks():
    assert count_paragraphs("First block.\n\nSecond block.") == 2


def test_count_paragraphs_single_block():
    assert count_paragraphs("Just one block, no blank lines.") == 1


def test_count_paragraphs_empty():
    assert count_paragraphs("") == 0
    assert count_paragraphs("\n\n   \n") == 0


# --- top words ------------------------------------------------------------

def test_top_words_ranking():
    assert top_words(tokenize("cat dog cat bird dog cat"), 3) == [
        {"word": "cat", "count": 3},
        {"word": "dog", "count": 2},
        {"word": "bird", "count": 1},
    ]


def test_top_words_ties_alphabetical():
    assert top_words(tokenize("zebra apple mango"), 3) == [
        {"word": "apple", "count": 1},
        {"word": "mango", "count": 1},
        {"word": "zebra", "count": 1},
    ]


def test_top_words_skips_stopwords_by_default():
    result = top_words(tokenize("the cat and the dog"), 5)
    assert result == [{"word": "cat", "count": 1}, {"word": "dog", "count": 1}]


def test_top_words_all_words_includes_stopwords():
    result = top_words(tokenize("the cat and the dog"), 5, include_stopwords=True)
    assert result[0] == {"word": "the", "count": 2}


def test_top_words_zero_returns_empty():
    assert top_words(tokenize("cat cat"), 0) == []


# --- format_duration ------------------------------------------------------

def test_format_duration_seconds_only():
    assert format_duration(0) == "0s"
    assert format_duration(45) == "45s"


def test_format_duration_minutes():
    assert format_duration(90) == "1m 30s"
    assert format_duration(3661) == "61m 1s"


# --- analyze_text ---------------------------------------------------------

def test_analyze_text_sample():
    stats = analyze_text(SAMPLE)
    assert stats["lines"] == 3
    assert stats["blank_lines"] == 1
    assert stats["words"] == 9
    assert stats["characters"] == 52
    assert stats["characters_no_spaces"] == 43
    assert stats["sentences"] == 3
    assert stats["paragraphs"] == 2
    assert stats["average_word_length"] == 4.4
    assert stats["longest_word"] == "paragraph"
    assert stats["reading_time"] == "3s"
    # "here" is a stopword, so it is excluded from top words by default.
    assert stats["top_words"] == [
        {"word": "hello", "count": 1},
        {"word": "paragraph", "count": 1},
        {"word": "second", "count": 1},
        {"word": "test", "count": 1},
        {"word": "world", "count": 1},
    ]


def test_analyze_text_empty():
    stats = analyze_text("")
    assert stats == {
        "lines": 0,
        "blank_lines": 0,
        "words": 0,
        "characters": 0,
        "characters_no_spaces": 0,
        "sentences": 0,
        "paragraphs": 0,
        "average_word_length": 0.0,
        "longest_word": "",
        "reading_time_seconds": 0.0,
        "reading_time": "0s",
        "top_words": [],
    }


def test_analyze_text_reading_time_custom_wpm():
    stats = analyze_text("word " * 400, wpm=100)
    assert stats["reading_time"] == "4m 0s"
    assert stats["reading_time_seconds"] == 240.0


def test_analyze_text_top_zero():
    assert analyze_text("cat cat dog", top=0)["top_words"] == []


# --- analyze_file / collect_paths ------------------------------------------

def test_analyze_file_counts_bytes(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("hi there", encoding="utf-8")
    result = analyze_file(path)
    assert result["bytes"] == 8
    assert result["words"] == 2
    assert result["file"] == str(path)


def test_collect_paths_missing_and_directory(tmp_path):
    files, errors = collect_paths([str(tmp_path / "nope.txt"), str(tmp_path)], False)
    assert files == []
    assert len(errors) == 2


def test_collect_paths_recursive(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (sub / "b.txt").write_text("b", encoding="utf-8")
    files, errors = collect_paths([str(tmp_path)], recursive=True)
    assert {p.name for p in files} == {"a.txt", "b.txt"}
    assert errors == []


# --- CLI ------------------------------------------------------------------

def test_cli_human_output(tmp_path, capsys):
    path = tmp_path / "a.txt"
    path.write_text(SAMPLE, encoding="utf-8")
    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "words: 9" in out
    assert "sentences: 3" in out
    assert "paragraphs: 2" in out


def test_cli_json_output(tmp_path, capsys):
    path = tmp_path / "a.txt"
    path.write_text("cat dog cat", encoding="utf-8")
    assert main([str(path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["words"] == 3
    assert data[0]["top_words"] == [
        {"word": "cat", "count": 2},
        {"word": "dog", "count": 1},
    ]


def test_cli_multiple_files_prints_total(tmp_path, capsys):
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    first.write_text("one two", encoding="utf-8")
    second.write_text("three four five", encoding="utf-8")
    assert main([str(first), str(second)]) == 0
    out = capsys.readouterr().out
    assert "TOTAL:" in out
    assert "words: 5" in out


def test_cli_missing_file_exit_1(tmp_path, capsys):
    assert main([str(tmp_path / "ghost.txt")]) == 1
    assert "no such file" in capsys.readouterr().err


def test_cli_non_utf8_file_exit_1(tmp_path, capsys):
    path = tmp_path / "bad.bin"
    path.write_bytes(b"\xff\xfe\x00\x01")
    assert main([str(path)]) == 1


def test_cli_usage_error_exit_2(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--top", "-1", "somefile.txt"])
    assert excinfo.value.code == 2


def test_cli_top_zero_hides_top_words(tmp_path, capsys):
    path = tmp_path / "a.txt"
    path.write_text("cat dog cat", encoding="utf-8")
    assert main([str(path), "--top", "0"]) == 0
    assert "top words" not in capsys.readouterr().out
