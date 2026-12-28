from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

MAX_WHATSAPP_BYTES = 10 * 1024 * 1024  # 10 MB

# Normalize invisible WhatsApp formatting characters (LRM, RLM, narrow NBSP, NBSP, BOM, ZWSP)
_INVISIBLE_CHARS = {
    "\ufeff": "",
    "\u200e": "",
    "\u200f": "",
    "\u202a": "",
    "\u202b": "",
    "\u202c": "",
    "\u202d": "",
    "\u202e": "",
    "\u200b": "",
    "\u202f": " ",
    "\u00a0": " ",
}
_TRANS_TABLE = str.maketrans(_INVISIBLE_CHARS)

# Supported WhatsApp message header patterns:
# 1. iOS bracketed: [12/01/2026, 10:30:45 AM] Sender: message
#    Also handles [2026-01-12 10:30:45] and [12.01.26, 14:30]
_IOS_RE = re.compile(
    r"^\[(?P<date>\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}),?\s+"
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?)\]\s+"
    r"(?P<body>.*)$"
)

# 2. Android / Desktop dash-separated: 12/01/2026, 10:30 am - Sender: message
#    Also handles 12/1/26, 14:30 - ... , 2026-01-12, 10:30 – ... , 12.01.2026, 10:30 - ...
_ANDROID_RE = re.compile(
    r"^(?P<date>\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}),?\s+"
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?)\s*"
    r"[\-\u2013\u2014]\s+(?P<body>.*)$"
)

# Sender split: requires a colon followed by space or end-of-line, and sender cannot start with http
_SENDER_BODY_RE = re.compile(r"^(?P<sender>[^:\n]{1,120}):\s?(?P<text>.*)$")

_MEDIA_OMITTED_PATTERNS = (
    "<media omitted>",
    "image omitted",
    "video omitted",
    "audio omitted",
    "sticker omitted",
    "document omitted",
    "gif omitted",
    "contact card omitted",
    "media omitted",
)

_SYSTEM_PHRASES = (
    "messages and calls are end-to-end encrypted",
    "created group",
    "added you",
    "added ",
    "removed ",
    "left",
    "changed the subject",
    "changed this group's icon",
    "changed the group description",
    "security code changed",
    "this message was deleted",
    "you deleted this message",
    "waiting for this message",
    "pinned a message",
    "disappearing messages",
)


@dataclass
class ParsedWhatsAppMessage:
    seq: int
    sender: Optional[str]
    timestamp_raw: str
    date_label: str
    time_label: str
    sent_at: Optional[datetime]
    content: str
    is_system_message: bool = False
    is_media_omitted: bool = False
    line_number: int = 1


@dataclass
class ParsedWhatsAppChat:
    original_filename: str
    detected_format: str  # ios_bracketed | android_dash | mixed
    date_order: str  # ymd | dmy | mdy
    original_content: str
    normalized_text: str
    content_hash: str
    senders: List[str] = field(default_factory=list)
    messages: List[ParsedWhatsAppMessage] = field(default_factory=list)
    message_count: int = 0
    system_message_count: int = 0
    first_message_at: Optional[datetime] = None
    last_message_at: Optional[datetime] = None
    first_timestamp: Optional[str] = None
    last_timestamp: Optional[str] = None
    warnings: List[str] = field(default_factory=list)


def _decode_bytes(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _clean_line(line: str) -> str:
    return line.translate(_TRANS_TABLE).rstrip("\r\n")


def _compute_hash(messages: List[ParsedWhatsAppMessage], fallback_text: str) -> str:
    if messages:
        canonical = "\n".join(
            "{}|{}|{}|{}".format(
                m.date_label,
                m.time_label,
                m.sender or "",
                re.sub(r"\s+", " ", m.content).strip(),
            )
            for m in messages
        )
    else:
        canonical = re.sub(r"\s+", " ", fallback_text).strip()
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _split_date_parts(date_str: str) -> Optional[Tuple[int, int, int, bool]]:
    """Return (a, b, c, is_year_first) from a numeric date string."""
    parts = re.split(r"[/.\-]", date_str.strip())
    if len(parts) != 3:
        return None
    try:
        a, b, c = int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return None
    is_year_first = len(parts[0]) == 4 or a > 31
    return a, b, c, is_year_first


def _infer_date_order(raw_dates: List[str]) -> str:
    """Infer whether numeric dates in the export use YMD, DMY, or MDY."""
    year_first = 0
    dmy_votes = 0
    mdy_votes = 0
    for d in raw_dates:
        parsed = _split_date_parts(d)
        if not parsed:
            continue
        a, b, _c, is_yf = parsed
        if is_yf:
            year_first += 1
        else:
            if a > 12 and b <= 12:
                dmy_votes += 1
            elif b > 12 and a <= 12:
                mdy_votes += 1

    if year_first > 0 and year_first >= max(dmy_votes, mdy_votes):
        return "ymd"
    if mdy_votes > dmy_votes:
        return "mdy"
    return "dmy"


def _parse_datetime(date_str: str, time_str: str, date_order: str) -> Optional[datetime]:
    parsed = _split_date_parts(date_str)
    if not parsed:
        return None
    a, b, c, is_yf = parsed
    if is_yf or date_order == "ymd":
        year, month, day = a, b, c
    elif date_order == "mdy":
        month, day, year = a, b, c
    else:
        day, month, year = a, b, c

    if year < 100:
        year += 2000

    # Parse time (12h or 24h, optional seconds)
    t_clean = re.sub(r"\s+", " ", time_str.strip()).upper()
    has_ampm = t_clean.endswith("AM") or t_clean.endswith("PM")
    is_pm = t_clean.endswith("PM")
    t_core = re.sub(r"\s*(AM|PM)$", "", t_clean).strip()
    t_parts = t_core.split(":")
    try:
        hour = int(t_parts[0])
        minute = int(t_parts[1])
        second = int(t_parts[2]) if len(t_parts) > 2 else 0
    except (ValueError, IndexError):
        return None

    if has_ampm:
        if hour == 12:
            hour = 0
        if is_pm:
            hour += 12

    try:
        return datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
    except ValueError:
        return None


def _is_media_omitted(text: str) -> bool:
    low = text.strip().lower().strip("\u200e<>")
    if low in {"media omitted", "image omitted", "video omitted", "audio omitted", "sticker omitted", "document omitted", "gif omitted", "contact card omitted"}:
        return True
    raw_low = text.strip().lower()
    return any(raw_low == p for p in _MEDIA_OMITTED_PATTERNS)


def _is_system_body(sender: Optional[str], content: str) -> bool:
    if sender is None:
        return True
    low = content.lower()
    if sender.lower() in {"system", "whatsapp"}:
        return True
    if any(p in low for p in ("messages and calls are end-to-end encrypted", "changed this group's icon", "security code changed")):
        return True
    return False


def _match_header(line: str) -> Optional[Tuple[str, str, str, str]]:
    """Return (format_tag, date_str, time_str, body) if line starts a new WhatsApp message."""
    m = _IOS_RE.match(line)
    if m:
        return "ios_bracketed", m.group("date"), m.group("time"), m.group("body")
    m = _ANDROID_RE.match(line)
    if m:
        return "android_dash", m.group("date"), m.group("time"), m.group("body")
    return None


def parse_whatsapp_chat(file_name: str, data: bytes) -> ParsedWhatsAppChat:
    """Parse an exported WhatsApp .txt file supporting Android, iOS, multi-line & international formats."""
    safe_name = Path(file_name or "whatsapp-chat.txt").name
    ext = Path(safe_name).suffix.lower()
    if ext != ".txt":
        raise ValueError(
            f"Unsupported WhatsApp export format '{ext or 'unknown'}'. "
            "Please export the chat without media as a .txt file."
        )
    if not data:
        raise ValueError("The uploaded WhatsApp export file is empty.")
    if len(data) > MAX_WHATSAPP_BYTES:
        raise ValueError("WhatsApp export exceeds the 10 MB upload limit.")

    # Reject obvious binary files (e.g. renamed ZIP/PNG/audio)
    if b"\x00" in data[:2048]:
        decoded_probe = data[:4]
        if decoded_probe not in (b"\xff\xfe", b"\xfe\xff"):
            raise ValueError("Uploaded file appears to be binary, not a plain-text WhatsApp export.")

    raw_text = _decode_bytes(data)
    lines = [_clean_line(ln) for ln in raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]

    raw_entries: List[dict] = []
    formats_seen: set[str] = set()
    raw_dates: List[str] = []

    current: Optional[dict] = None
    for line_no, line in enumerate(lines, start=1):
        if not line.strip() and current is None:
            continue
        header = _match_header(line.strip())
        if header:
            if current is not None:
                raw_entries.append(current)
            fmt_tag, date_str, time_str, body = header
            formats_seen.add(fmt_tag)
            raw_dates.append(date_str)
            current = {
                "date_label": date_str.strip(),
                "time_label": re.sub(r"\s+", " ", time_str.strip()),
                "body_lines": [body],
                "line_number": line_no,
            }
        elif current is not None:
            # Multi-line continuation of the active message
            current["body_lines"].append(line)

    if current is not None:
        raw_entries.append(current)

    if not raw_entries:
        raise ValueError(
            "No valid WhatsApp messages were detected in this file. "
            "Make sure it is an exported WhatsApp .txt chat log (Android or iOS format)."
        )

    date_order = _infer_date_order(raw_dates)
    warnings: List[str] = []
    if len(formats_seen) > 1:
        detected_format = "mixed"
        warnings.append("Mixed Android and iOS timestamp formats detected in the file.")
    else:
        detected_format = next(iter(formats_seen))

    messages: List[ParsedWhatsAppMessage] = []
    senders: List[str] = []
    system_count = 0
    empty_skipped = 0
    media_count = 0

    for entry in raw_entries:
        full_body = "\n".join(entry["body_lines"]).strip()
        if not full_body:
            empty_skipped += 1
            continue

        # Parse sender from the first line if present
        first_line = entry["body_lines"][0].strip()
        rest_lines = entry["body_lines"][1:]

        sender: Optional[str] = None
        content = full_body
        m_sender = _SENDER_BODY_RE.match(first_line)
        if m_sender:
            cand = m_sender.group("sender").strip()
            # Guard against system messages containing URLs or colons like "Messages and calls..."
            cand_low = cand.lower()
            if (
                cand
                and cand_low not in {"http", "https"}
                and not any(p in first_line.lower() for p in _SYSTEM_PHRASES[:1])
            ):
                sender = cand
                first_text = m_sender.group("text").strip()
                combined = [first_text] if first_text else []
                combined.extend(rest_lines)
                content = "\n".join(combined).strip()

        if not content:
            empty_skipped += 1
            continue

        is_sys = _is_system_body(sender, content)
        is_media = _is_media_omitted(content)
        if is_media:
            media_count += 1
        if is_sys:
            system_count += 1
        elif sender and sender not in senders:
            senders.append(sender)

        ts_raw = f"{entry['date_label']}, {entry['time_label']}"
        sent_at = _parse_datetime(entry["date_label"], entry["time_label"], date_order)

        messages.append(
            ParsedWhatsAppMessage(
                seq=len(messages) + 1,
                sender=None if is_sys and sender is None else sender,
                timestamp_raw=ts_raw,
                date_label=entry["date_label"],
                time_label=entry["time_label"],
                sent_at=sent_at,
                content=content,
                is_system_message=is_sys,
                is_media_omitted=is_media,
                line_number=entry["line_number"],
            )
        )

    if not messages:
        raise ValueError("The WhatsApp export contained only empty messages.")

    if empty_skipped > 0:
        warnings.append(f"Skipped {empty_skipped} empty message line(s).")
    if media_count > 0:
        warnings.append(f"{media_count} media-omitted placeholder(s) retained for context.")

    # Format normalized transcript preserving exact date/time and sender for AI analysis & quote verification
    normalized_lines: List[str] = []
    for m in messages:
        if m.is_system_message:
            normalized_lines.append(f"[{m.timestamp_raw}] [System]: {m.content}")
        else:
            normalized_lines.append(f"[{m.timestamp_raw}] {m.sender or 'Unknown'}: {m.content}")
    normalized_text = "\n".join(normalized_lines)

    dated = [m.sent_at for m in messages if m.sent_at is not None]
    return ParsedWhatsAppChat(
        original_filename=safe_name,
        detected_format=detected_format,
        date_order=date_order,
        original_content=raw_text.strip(),
        normalized_text=normalized_text,
        content_hash=_compute_hash(messages, normalized_text),
        senders=senders,
        messages=messages,
        message_count=len(messages),
        system_message_count=system_count,
        first_message_at=min(dated) if dated else None,
        last_message_at=max(dated) if dated else None,
        first_timestamp=messages[0].timestamp_raw,
        last_timestamp=messages[-1].timestamp_raw,
        warnings=warnings,
    )
