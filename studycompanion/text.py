"""Text helpers: OCR clean-up/reflow, word tokens and speakable chunks."""
from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass

_WORD = re.compile(r"\S+")
_SENT_END = re.compile(r"[.!?…]['\")\]]*$")
_LIST_START = re.compile(r"^\s*([-•*–·]|\d+[.)]|[a-zA-Z][.)])\s+")


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    text: str


def tokenize(text: str) -> list[Token]:
    return [Token(m.start(), m.end(), m.group()) for m in _WORD.finditer(text)]


def token_at(tokens: list[Token], pos: int) -> int:
    """Index of the token containing (or just before) character offset pos."""
    if not tokens:
        return -1
    starts = [t.start for t in tokens]
    i = bisect_right(starts, pos) - 1
    return max(0, min(i, len(tokens) - 1))


def chunks(tokens: list[Token], start_index: int, max_chars: int = 240) -> list[tuple[int, int]]:
    """Group tokens from start_index into sentence-sized (first, last) index ranges.

    Short sentences keep TTS engines responsive and make jumps/rate changes cheap.
    """
    out: list[tuple[int, int]] = []
    i = max(0, start_index)
    n = len(tokens)
    while i < n:
        first = i
        length = 0
        while i < n:
            length += len(tokens[i].text) + 1
            end_sentence = bool(_SENT_END.search(tokens[i].text))
            i += 1
            if end_sentence and length > 25:
                break
            if length >= max_chars:
                break
        out.append((first, i - 1))
    return out


def _is_heading(line: str) -> bool:
    """Short, unpunctuated, mostly capitalised lines ("The Water Cycle", "CHAPTER 2")."""
    words = line.split()
    if not words or len(words) > 8 or len(line) > 60 or re.search(r"[.,;:!?\-]$", line):
        return False
    caps = sum(1 for w in words if w[:1].isupper() or w[:1].isdigit())
    small = {"a", "an", "the", "of", "and", "or", "in", "on", "to", "for", "with", "at", "by"}
    return caps + sum(1 for w in words if w.lower() in small) >= len(words) and caps >= max(1, len(words) // 2)


def reflow(raw: str) -> str:
    """Turn OCR line soup into readable paragraphs.

    - joins words hyphenated across a line break ("care-\\nfully" -> "carefully")
    - joins wrapped lines inside a paragraph
    - keeps blank-line paragraph breaks, headings and list items
    """
    text = raw.replace("\r\n", "\n").replace("\r", "\n").replace("­", "")
    text = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
    text = re.sub(r"[ \t]+", " ", text)
    paragraphs = re.split(r"\n\s*\n", text)
    out: list[str] = []
    for para in paragraphs:
        lines = [ln.strip() for ln in para.split("\n") if ln.strip()]
        if not lines:
            continue
        buf = ""
        prev_line = ""
        for ln in lines:
            if not buf:
                buf = ln
                prev_line = ln
                continue
            if _LIST_START.match(ln) or (_is_heading(prev_line) and ln[:1].isupper()):
                out.append(buf)
                buf = ln
            elif re.search(r"[A-Za-z]-$", buf):
                last_word = buf.rsplit(" ", 1)[-1]
                if ln[:1].islower() and last_word.count("-") == 1:
                    buf = buf[:-1] + ln          # care-/fully -> carefully
                else:
                    buf = buf + ln               # state-of-the-/art, well-/Known keep the hyphen
            else:
                buf = f"{buf} {ln}"
            prev_line = ln
        out.append(buf)
    result = "\n\n".join(out)
    result = re.sub(r" +([,.;:!?])", r"\1", result)
    return result.strip()
