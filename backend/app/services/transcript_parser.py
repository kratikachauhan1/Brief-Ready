from __future__ import annotations

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
from xml.etree import ElementTree as ET

ALLOWED_EXTENSIONS = {".txt", ".docx", ".vtt"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

_VTT_TS_RE = re.compile(
    r"^(?:(\d{1,2}):)?(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})\.(\d{3})"
)
_VTT_VOICE_RE = re.compile(r"^<v(?:\.[^>\s]+)*\s+([^>]+)>(.*?)(?:</v>)?$", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_BRACKET_SPEAKER_RE = re.compile(
    r"^\[(?P<ts>\d{1,2}:\d{2}(?::\d{2})?(?:\.\d{1,3})?(?:\s*[A-Z]{2,4})?)\]\s*(?P<speaker>[^:\n]{1,80}):\s*(?P<text>.+)$"
)
_PLAIN_SPEAKER_RE = re.compile(
    r"^(?P<speaker>[A-Za-z][A-Za-z0-9 .,'()-]{0,59}):\s+(?P<text>.+)$"
)
_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@dataclass
class TranscriptEntry:
    text: str
    speaker: Optional[str] = None
    timestamp_label: Optional[str] = None


@dataclass
class ParsedTranscript:
    file_name: str
    file_format: str  # txt | docx | vtt
    original_text: str
    normalized_text: str
    content_hash: str
    speakers: List[str] = field(default_factory=list)
    entries: List[TranscriptEntry] = field(default_factory=list)
    has_timestamps: bool = False
    entry_count: int = 0


def _decode_bytes(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _compute_hash(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _format_vtt_ts(hours: Optional[str], minutes: str, seconds: str) -> str:
    h = int(hours) if hours else 0
    return f"{h:02d}:{int(minutes):02d}:{int(seconds):02d}"


def _extract_speaker_and_ts_from_line(line: str) -> TranscriptEntry:
    clean = line.strip()
    m_br = _BRACKET_SPEAKER_RE.match(clean)
    if m_br:
        return TranscriptEntry(
            text=m_br.group("text").strip(),
            speaker=m_br.group("speaker").strip(),
            timestamp_label=m_br.group("ts").strip(),
        )
    m_sp = _PLAIN_SPEAKER_RE.match(clean)
    if m_sp:
        candidate = m_sp.group("speaker").strip()
        # Avoid false positives on URLs, headers like "Note", "Date", "Meeting".
        if candidate.lower() not in {"http", "https", "note", "date", "time", "meeting", "topic", "subject", "agenda"}:
            return TranscriptEntry(
                text=m_sp.group("text").strip(),
                speaker=candidate,
                timestamp_label=None,
            )
    return TranscriptEntry(text=clean)


def _parse_plain_text(raw_text: str, file_name: str, file_format: str) -> ParsedTranscript:
    lines = [ln.rstrip() for ln in raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    non_empty = [ln.strip() for ln in lines if ln.strip()]
    if not non_empty:
        raise ValueError(f"The uploaded {file_format.upper()} file contains no readable transcript text.")

    entries: List[TranscriptEntry] = []
    speakers: List[str] = []
    has_ts = False

    for ln in non_empty:
        entry = _extract_speaker_and_ts_from_line(ln)
        if entry.speaker and entry.speaker not in speakers:
            speakers.append(entry.speaker)
        if entry.timestamp_label:
            has_ts = True
        entries.append(entry)

    original = "\n".join(non_empty)
    return ParsedTranscript(
        file_name=file_name,
        file_format=file_format,
        original_text=original,
        normalized_text=original,
        content_hash=_compute_hash(original),
        speakers=speakers,
        entries=entries,
        has_timestamps=has_ts,
        entry_count=len(entries),
    )


def _parse_docx_bytes(data: bytes, file_name: str) -> ParsedTranscript:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid DOCX file: archive could not be read.") from exc

    with zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError("Invalid DOCX file: missing word/document.xml.")
        xml_bytes = zf.read("word/document.xml")

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ValueError("Invalid DOCX file: document XML could not be parsed.") from exc

    paragraphs: List[str] = []
    for p in root.iter(f"{_W_NS}p"):
        parts: List[str] = []
        for elem in p.iter():
            if elem.tag == f"{_W_NS}t" and elem.text:
                parts.append(elem.text)
            elif elem.tag == f"{_W_NS}tab":
                parts.append(" ")
            elif elem.tag == f"{_W_NS}br":
                parts.append("\n")
        para_text = "".join(parts).strip()
        if para_text:
            for sub_line in para_text.split("\n"):
                cleaned = sub_line.strip()
                if cleaned:
                    paragraphs.append(cleaned)

    if not paragraphs:
        raise ValueError("The uploaded DOCX file contains no readable transcript text.")

    return _parse_plain_text("\n".join(paragraphs), file_name=file_name, file_format="docx")


def _parse_vtt_bytes(data: bytes, file_name: str) -> ParsedTranscript:
    raw = _decode_bytes(data).replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n{2,}", raw.strip())
    if not blocks:
        raise ValueError("The uploaded VTT file is empty.")

    entries: List[TranscriptEntry] = []
    speakers: List[str] = []
    formatted_lines: List[str] = []
    has_ts = False

    for block in blocks:
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        first_upper = lines[0].upper()
        if first_upper.startswith("WEBVTT") or first_upper.startswith("NOTE") or first_upper.startswith("STYLE") or first_upper.startswith("REGION"):
            continue

        # Find the cue timing line (skip optional numeric cue identifier)
        ts_idx = None
        ts_label = None
        for idx, ln in enumerate(lines):
            m_ts = _VTT_TS_RE.match(ln)
            if m_ts:
                ts_idx = idx
                ts_label = _format_vtt_ts(m_ts.group(1), m_ts.group(2), m_ts.group(3))
                break

        if ts_idx is None:
            continue

        payload_lines = lines[ts_idx + 1 :]
        if not payload_lines:
            continue

        joined = " ".join(payload_lines).strip()
        speaker: Optional[str] = None
        text = joined

        m_voice = _VTT_VOICE_RE.match(joined)
        if m_voice:
            speaker = m_voice.group(1).strip()
            text = _HTML_TAG_RE.sub("", m_voice.group(2)).strip()
        else:
            stripped = _HTML_TAG_RE.sub("", joined).strip()
            extracted = _extract_speaker_and_ts_from_line(stripped)
            speaker = extracted.speaker
            text = extracted.text

        if not text:
            continue

        has_ts = True
        if speaker and speaker not in speakers:
            speakers.append(speaker)
        entries.append(TranscriptEntry(text=text, speaker=speaker, timestamp_label=ts_label))
        if speaker:
            formatted_lines.append(f"[{ts_label}] {speaker}: {text}")
        else:
            formatted_lines.append(f"[{ts_label}] {text}")

    if not entries:
        raise ValueError("No valid WebVTT transcript cues were found in the uploaded .vtt file.")

    normalized_text = "\n".join(formatted_lines)
    return ParsedTranscript(
        file_name=file_name,
        file_format="vtt",
        original_text=raw.strip(),
        normalized_text=normalized_text,
        content_hash=_compute_hash(normalized_text),
        speakers=speakers,
        entries=entries,
        has_timestamps=has_ts,
        entry_count=len(entries),
    )


def parse_transcript_file(file_name: str, data: bytes) -> ParsedTranscript:
    """Parse an uploaded .txt, .docx, or .vtt transcript file safely."""
    safe_name = Path(file_name or "transcript.txt").name
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. "
            "Only .txt, .docx, and .vtt transcript files are supported "
            "(audio uploads and WhatsApp exports are not supported)."
        )

    if not data:
        raise ValueError("Uploaded file is empty.")

    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Transcript file exceeds the 5 MB upload limit.")

    if ext == ".txt":
        return _parse_plain_text(_decode_bytes(data), file_name=safe_name, file_format="txt")
    if ext == ".docx":
        return _parse_docx_bytes(data, file_name=safe_name)
    return _parse_vtt_bytes(data, file_name=safe_name)
