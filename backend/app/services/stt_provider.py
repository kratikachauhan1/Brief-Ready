from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional, Protocol
from urllib.parse import urlencode

import websockets

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class TranscriptSegment:
    """Normalized utterance emitted by any streaming STT provider."""

    channel: int  # 0 = remote participant(s) from Meet tab, 1 = freelancer microphone
    speaker: str
    text: str
    start_ms: int
    end_ms: int
    is_final: bool
    confidence: Optional[float] = None
    provider: str = "deepgram"


SegmentCallback = Callable[[TranscriptSegment], Awaitable[None]]
ErrorCallback = Callable[[str], Awaitable[None]]


class StreamingSTTProvider(Protocol):
    """Replaceable interface for real-time dual-channel transcription providers."""

    provider_name: str

    async def connect(self) -> None: ...
    async def send_audio(self, pcm16_stereo: bytes) -> None: ...
    async def keep_alive(self) -> None: ...
    async def close(self) -> None: ...


class DeepgramNova3Provider:
    """Deepgram Nova-3 real-time dual-channel WebSocket transcription adapter.

    Input format expected: 16 kHz, 16-bit signed little-endian PCM, 2 interleaved channels:
      - Channel 0 (left)  = Google Meet tab audio (remote client(s))
      - Channel 1 (right) = Freelancer microphone ("You")
    """

    provider_name = "deepgram"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "nova-3",
        language: str = "multi",
        sample_rate: int = 16000,
        channels: int = 2,
        on_segment: SegmentCallback,
        on_error: Optional[ErrorCallback] = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._language = language
        self._sample_rate = sample_rate
        self._channels = channels
        self._on_segment = on_segment
        self._on_error = on_error
        self._ws = None
        self._recv_task: Optional[asyncio.Task] = None
        self._closed = False

    def _build_url(self) -> str:
        params = {
            "model": self._model,
            "encoding": "linear16",
            "sample_rate": str(self._sample_rate),
            "channels": str(self._channels),
            "multichannel": "true",
            "diarize": "true",
            "smart_format": "true",
            "interim_results": "true",
            "endpointing": "300",
        }
        if self._language:
            params["language"] = self._language
        return f"wss://api.deepgram.com/v1/listen?{urlencode(params)}"

    async def connect(self) -> None:
        if not self._api_key:
            raise ValueError("DEEPGRAM_API_KEY is not configured on the backend.")
        url = self._build_url()
        headers = {"Authorization": f"Token {self._api_key}"}
        self._ws = await websockets.connect(
            url,
            additional_headers=headers,
            ping_interval=15,
            ping_timeout=15,
            max_size=2 * 1024 * 1024,
        )
        self._closed = False
        self._recv_task = asyncio.create_task(self._receive_loop())

    async def _receive_loop(self) -> None:
        try:
            assert self._ws is not None
            async for raw in self._ws:
                if isinstance(raw, bytes):
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                if data.get("type") != "Results":
                    if data.get("type") == "Error" and self._on_error:
                        await self._on_error(str(data.get("description") or data.get("message") or data))
                    continue

                ch_index = data.get("channel_index") or [0, 2]
                channel = int(ch_index[0]) if isinstance(ch_index, list) and ch_index else 0
                is_final = bool(data.get("is_final", False))

                alts = (data.get("channel") or {}).get("alternatives") or []
                if not alts:
                    continue
                best = alts[0]
                text = (best.get("transcript") or "").strip()
                if not text:
                    continue

                start_s = float(data.get("start") or 0.0)
                dur_s = float(data.get("duration") or 0.0)
                confidence = best.get("confidence")

                speaker = _resolve_speaker(channel, best.get("words") or [])
                await self._on_segment(
                    TranscriptSegment(
                        channel=channel,
                        speaker=speaker,
                        text=text,
                        start_ms=int(start_s * 1000),
                        end_ms=int((start_s + dur_s) * 1000),
                        is_final=is_final,
                        confidence=float(confidence) if confidence is not None else None,
                        provider=self.provider_name,
                    )
                )
        except asyncio.CancelledError:
            pass
        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as exc:
            logger.exception("Deepgram receive loop failed: %s", exc)
            if self._on_error and not self._closed:
                await self._on_error(f"STT stream error: {exc}")

    async def send_audio(self, pcm16_stereo: bytes) -> None:
        if self._ws is None or self._closed:
            return
        await self._ws.send(pcm16_stereo)

    async def keep_alive(self) -> None:
        if self._ws is None or self._closed:
            return
        await self._ws.send(json.dumps({"type": "KeepAlive"}))

    async def close(self) -> None:
        self._closed = True
        if self._ws is not None:
            try:
                await self._ws.send(json.dumps({"type": "CloseStream"}))
            except Exception:
                pass
            try:
                await asyncio.sleep(0.15)
                await self._ws.close()
            except Exception:
                pass
            self._ws = None
        if self._recv_task is not None:
            self._recv_task.cancel()
            try:
                await self._recv_task
            except asyncio.CancelledError:
                pass
            self._recv_task = None


def _resolve_speaker(channel: int, words: list[dict]) -> str:
    """Deterministic speaker label from separate audio channels (+ optional remote diarization)."""
    if channel == 1:
        return "You (Freelancer)"

    # Channel 0 = remote participant(s) from Google Meet tab
    speaker_ids = [w.get("speaker") for w in words if w.get("speaker") is not None]
    if speaker_ids:
        # Majority speaker id in this utterance
        top = max(set(speaker_ids), key=speaker_ids.count)
        return f"Client Speaker {int(top) + 1}" if int(top) > 0 else "Client"
    return "Client"


def create_stt_provider(
    *,
    on_segment: SegmentCallback,
    on_error: Optional[ErrorCallback] = None,
) -> StreamingSTTProvider:
    """Factory keeping transcription providers replaceable."""
    provider = settings.stt_provider or "deepgram"
    if provider == "deepgram":
        return DeepgramNova3Provider(
            api_key=settings.deepgram_api_key,
            model=settings.deepgram_model or "nova-3",
            language=settings.deepgram_language or "multi",
            on_segment=on_segment,
            on_error=on_error,
        )
    raise ValueError(f"Unsupported STT_PROVIDER '{provider}'. Supported: deepgram.")
