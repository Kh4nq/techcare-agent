"""Vietnamese narration cache, ExMa-compatible Edge-TTS adapter, mastering & QA.

Recovered ExMa final voice profile (read-only verified):
  - Provider: Microsoft Edge Read Aloud (via edge-tts 7.4.2)
  - Voice:    vi-VN-NamMinhNeural (Nam Minh, Vietnamese male)
  - Rate:     -5%, boundary=WordBoundary, 48 kHz, -18 LUFS / -2 dBTP

Network TTS generation is strictly DISABLED unless both enable_tts=True AND
voice_profile["authorized_for_generation"] is True. Sends ONLY narration text
to edge-tts. Respects cue["tts_policy"] == "defer_until_final_eval".
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any


def cache_key_for_cue(cue: dict[str, Any], voice_profile: dict[str, Any]) -> str:
    payload = "|".join(
        [
            str(voice_profile.get("provider", "microsoft_edge_read_aloud")),
            str(voice_profile.get("voice_id", "vi-VN-NamMinhNeural")),
            str(voice_profile.get("rate", "-5%")),
            str(cue.get("spoken_text") or cue.get("display_text") or ""),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _probe_audio_duration(audio_path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        capture_output=True, text=True, encoding="utf-8",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe audio failed for {audio_path}: {proc.stderr.strip()}")
    return float(proc.stdout.strip())


def load_cached_cue_audio(
    cue: dict[str, Any],
    voice_profile: dict[str, Any],
    cache_dir: Path,
) -> dict[str, Any] | None:
    """Read-only lookup in .local/demo/audio_cache/. Returns None on cache miss."""
    tag = cache_key_for_cue(cue, voice_profile)
    cue_id = str(cue["id"])
    mp3_path = cache_dir / f"{cue_id}-{tag}.mp3"
    meta_path = cache_dir / f"{cue_id}-{tag}.json"
    if not mp3_path.is_file() or not meta_path.is_file():
        return None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    raw = mp3_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
        return None
    if meta.get("voice_id") != voice_profile.get("voice_id") or meta.get("rate") != voice_profile.get("rate"):
        return None
    return {
        "path": mp3_path,
        "meta": meta,
        "duration_sec": float(meta.get("duration_sec", 0.0)),
        "size_bytes": len(raw),
    }


def _import_edge_tts(voice_profile: dict[str, Any]):
    try:
        import edge_tts  # type: ignore[import-not-found]

        return edge_tts
    except ImportError:
        lib_hint = voice_profile.get("exma_lib_hint")
        if lib_hint and Path(lib_hint).is_dir():
            sys.path.insert(0, str(lib_hint))
            import edge_tts  # type: ignore[import-not-found]

            return edge_tts
        raise RuntimeError("edge-tts is not installed locally and exma_lib_hint is unavailable.")


async def _synth_one_edge_tts(
    edge_tts,
    cue: dict[str, Any],
    voice_profile: dict[str, Any],
    cache_dir: Path,
) -> dict[str, Any]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    tag = cache_key_for_cue(cue, voice_profile)
    cue_id = str(cue["id"])
    mp3_path = cache_dir / f"{cue_id}-{tag}.mp3"
    meta_path = cache_dir / f"{cue_id}-{tag}.json"
    spoken = str(cue.get("spoken_text") or cue.get("display_text") or "").strip()
    voice_id = str(voice_profile["voice_id"])
    rate = str(voice_profile.get("rate", "-5%"))
    max_retries = int(voice_profile.get("max_retries", 3))
    recv_timeout = int(voice_profile.get("receive_timeout_sec", 45))
    total_timeout = float(voice_profile.get("asyncio_timeout_sec", 85))

    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        buf = bytearray()
        marks: list[list[Any]] = []
        try:
            comm = edge_tts.Communicate(
                spoken,
                voice_id,
                rate=rate,
                receive_timeout=recv_timeout,
                boundary=str(voice_profile.get("boundary", "WordBoundary")),
            )
            async with asyncio.timeout(total_timeout):
                async for part in comm.stream():
                    if part["type"] == "audio":
                        buf.extend(part["data"])
                    elif part["type"] == "WordBoundary":
                        marks.append([part["text"], part["offset"] / 1e7, part["duration"] / 1e7])
            if len(buf) < 4000:
                raise RuntimeError(f"Suspiciously small TTS buffer ({len(buf)} bytes)")
            mp3_path.write_bytes(buf)
            dur = _probe_audio_duration(mp3_path)
            meta = {
                "cue_id": cue_id,
                "cache_key": tag,
                "provider": voice_profile.get("provider"),
                "voice_id": voice_id,
                "rate": rate,
                "spoken_text": spoken,
                "display_text": cue.get("display_text"),
                "duration_sec": round(dur, 3),
                "word_marks": marks,
                "sha256": hashlib.sha256(buf).hexdigest(),
            }
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
            print(f"  [TTS OK] {cue_id}: {dur:.2f}s ({len(marks)} words, {len(buf)} bytes)", flush=True)
            return {"path": mp3_path, "meta": meta, "duration_sec": dur, "size_bytes": len(buf)}
        except Exception as exc:
            last_exc = exc
            print(f"  [TTS RETRY {attempt}/{max_retries}] {cue_id}: {type(exc).__name__}", flush=True)
            if attempt < max_retries:
                await asyncio.sleep(4 * attempt)
    raise RuntimeError(f"Edge-TTS failed for cue {cue_id} after {max_retries} attempts: {last_exc}")


async def _batch_synth_edge_tts(
    edge_tts,
    missing: list[dict[str, Any]],
    voice_profile: dict[str, Any],
    cache_dir: Path,
) -> dict[str, dict[str, Any]]:
    """Synthesize multiple missing cues in ONE Edge-TTS WebSocket call and slice by WordBoundary.

    Dramatically reduces Microsoft Edge Read Aloud 1006 connection drops compared to
    opening a separate WebSocket per cue. Uses the same normalized offset matching as ExMa align.py.
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    voice_id = str(voice_profile["voice_id"])
    rate = str(voice_profile.get("rate", "-5%"))
    max_retries = max(5, int(voice_profile.get("max_retries", 5)))
    combined = "  \n\n  ".join(str(c.get("spoken_text") or c.get("display_text") or "").strip() for c in missing)

    def _norm(text: str) -> str:
        return re.sub(r"\W", "", text.lower())

    audio_bytes: bytes | None = None
    marks: list[list[Any]] = []
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        buf = bytearray()
        marks = []
        try:
            comm = edge_tts.Communicate(
                combined,
                voice_id,
                rate=rate,
                receive_timeout=60,
                boundary=str(voice_profile.get("boundary", "WordBoundary")),
            )
            async with asyncio.timeout(120):
                async for part in comm.stream():
                    if part["type"] == "audio":
                        buf.extend(part["data"])
                    elif part["type"] == "WordBoundary":
                        marks.append([part["text"], part["offset"] / 1e7, part["duration"] / 1e7])
            if len(buf) > 20000 and marks:
                audio_bytes = bytes(buf)
                print(f"  [TTS BATCH OK] {len(missing)} cues in 1 call ({len(audio_bytes)} bytes, {len(marks)} words)", flush=True)
                break
            raise RuntimeError(f"Short batch response ({len(buf)} bytes, {len(marks)} marks)")
        except Exception as exc:
            last_exc = exc
            print(f"  [TTS BATCH RETRY {attempt}/{max_retries}] {type(exc).__name__}", flush=True)
            if attempt < max_retries:
                await asyncio.sleep(5 * attempt)

    if audio_bytes is None:
        raise RuntimeError(f"Batched Edge-TTS failed after {max_retries} attempts: {last_exc}")

    batch_mp3 = cache_dir / "_batch_tmp.mp3"
    batch_mp3.write_bytes(audio_bytes)
    try:
        cum = [0]
        for w in marks:
            cum.append(cum[-1] + len(_norm(w[0])))
        expected_norm = "".join(_norm(str(c.get("spoken_text") or c.get("display_text") or "")) for c in missing)
        actual_norm = "".join(_norm(w[0]) for w in marks)
        if expected_norm != actual_norm:
            raise RuntimeError(f"WordBoundary mismatch ({len(expected_norm)} vs {len(actual_norm)})")

        out: dict[str, dict[str, Any]] = {}
        pos = 0
        for idx, cue in enumerate(missing):
            spoken = str(cue.get("spoken_text") or cue.get("display_text") or "").strip()
            c_len = len(_norm(spoken))
            w_start = cum.index(pos)
            w_end = cum.index(pos + c_len)
            pos += c_len
            t0 = max(0.0, marks[w_start][1] - 0.08)
            t1 = marks[w_end - 1][1] + marks[w_end - 1][2] + 0.14
            if idx < len(missing) - 1:
                next_t0 = marks[w_end][1]
                t1 = min(t1, max(marks[w_end - 1][1] + marks[w_end - 1][2] + 0.04, next_t0 - 0.05))
            dur = max(0.5, t1 - t0)
            tag = cache_key_for_cue(cue, voice_profile)
            cue_id = str(cue["id"])
            mp3_path = cache_dir / f"{cue_id}-{tag}.mp3"
            meta_path = cache_dir / f"{cue_id}-{tag}.json"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-v", "error",
                    "-ss", f"{t0:.3f}", "-i", str(batch_mp3), "-t", f"{dur:.3f}",
                    "-c:a", "libmp3lame", "-b:a", "48k",
                    str(mp3_path),
                ],
                check=True,
            )
            raw = mp3_path.read_bytes()
            actual_dur = _probe_audio_duration(mp3_path)
            local_marks = [[m[0], round(m[1] - t0, 3), round(m[2], 3)] for m in marks[w_start:w_end]]
            meta = {
                "cue_id": cue_id,
                "cache_key": tag,
                "provider": voice_profile.get("provider"),
                "voice_id": voice_id,
                "rate": rate,
                "spoken_text": spoken,
                "display_text": cue.get("display_text"),
                "duration_sec": round(actual_dur, 3),
                "word_marks": local_marks,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "source": "batched_word_boundary",
            }
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
            print(f"  [TTS SLICED] {cue_id}: {actual_dur:.2f}s ({len(local_marks)} words)", flush=True)
            out[cue_id] = {"path": mp3_path, "meta": meta, "duration_sec": actual_dur, "size_bytes": len(raw)}
        return out
    finally:
        batch_mp3.unlink(missing_ok=True)


def synthesize_missing_edge_tts_cues(
    cues: list[dict[str, Any]],
    voice_profile: dict[str, Any],
    cache_dir: Path,
    *,
    enable_tts: bool = False,
    include_deferred: bool = False,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Return (audio_map, cache_stats); respect deferral policy & authorization gate."""
    results: dict[str, dict[str, Any]] = {}
    missing: list[dict[str, Any]] = []
    deferred_ids: list[str] = []
    cache_hits = 0
    synthesized_now = 0

    for cue in cues:
        policy = str(cue.get("tts_policy", "stable"))
        if policy == "defer_until_final_eval" and not include_deferred:
            deferred_ids.append(str(cue["id"]))
            continue
        cached = load_cached_cue_audio(cue, voice_profile, cache_dir)
        if cached is not None:
            results[cue["id"]] = cached
            cache_hits += 1
        else:
            missing.append(cue)

    if missing and enable_tts and voice_profile.get("authorized_for_generation"):
        edge_tts = _import_edge_tts(voice_profile)
        if len(missing) > 1:
            batch_out = asyncio.run(_batch_synth_edge_tts(edge_tts, missing, voice_profile, cache_dir))
            for cid, payload in batch_out.items():
                results[cid] = payload
                synthesized_now += 1
        else:
            payload = asyncio.run(_synth_one_edge_tts(edge_tts, missing[0], voice_profile, cache_dir))
            results[missing[0]["id"]] = payload
            synthesized_now += 1

    cache_bytes = sum(v.get("size_bytes", 0) for v in results.values())
    stats = {
        "total_active_cues": len(cues),
        "cache_hits": cache_hits,
        "synthesized_now": synthesized_now,
        "deferred_skipped": len(deferred_ids),
        "deferred_cue_ids": deferred_ids,
        "still_missing": len(cues) - len(deferred_ids) - len(results),
        "cache_bytes": cache_bytes,
    }
    return results, stats


def compute_scene_timings(
    manifest_scenes: list[dict[str, Any]],
    audio_map: dict[str, dict[str, Any]],
    *,
    is_final: bool,
    max_total_sec: float = 178.0,
) -> list[dict[str, Any]]:
    """Compute natural scene/cue durations from real audio WITHOUT speedup compression."""
    def _build(lead_in: float, tail_pad: float, scene_pad: float) -> tuple[list[dict[str, Any]], float]:
        resolved: list[dict[str, Any]] = []
        cursor = 0.0
        for scene in manifest_scenes:
            raw_cues = (
                scene["final_cues"]
                if (is_final and scene.get("final_cues"))
                else scene["cues"]
            )
            min_dur = float(scene.get("min_duration_sec", 6.0))
            cues_timed: list[dict[str, Any]] = []
            local_t = 0.0
            has_real_audio = False
            for cue in raw_cues:
                cached = audio_map.get(cue["id"])
                if cached is not None and cached["duration_sec"] > 0:
                    c_dur = round(lead_in + cached["duration_sec"] + tail_pad, 3)
                    source = "cached_tts"
                    has_real_audio = True
                    raw_audio_dur = round(cached["duration_sec"], 3)
                else:
                    c_dur = float(cue["estimated_duration_sec"])
                    source = "deferred_silent" if cue.get("tts_policy") == "defer_until_final_eval" else "estimated"
                    raw_audio_dur = 0.0
                cues_timed.append(
                    {
                        **cue,
                        "local_start": round(local_t, 3),
                        "local_end": round(local_t + c_dur, 3),
                        "duration_sec": round(c_dur, 3),
                        "lead_in_sec": round(lead_in if has_real_audio else 0.0, 3),
                        "raw_audio_duration_sec": raw_audio_dur,
                        "audio_source": source,
                        "audio_path": str(cached["path"]) if cached is not None else None,
                    }
                )
                local_t += c_dur

            scene_dur = max(min_dur, round(local_t + (scene_pad if has_real_audio else 0.0), 3))
            if cues_timed and scene_dur > cues_timed[-1]["local_end"]:
                cues_timed[-1]["local_end"] = round(scene_dur, 3)
                cues_timed[-1]["duration_sec"] = round(scene_dur - cues_timed[-1]["local_start"], 3)

            resolved.append(
                {
                    "id": scene["id"],
                    "title": scene["title"],
                    "start": round(cursor, 3),
                    "end": round(cursor + scene_dur, 3),
                    "duration_sec": round(scene_dur, 3),
                    "has_real_audio": has_real_audio,
                    "cues": cues_timed,
                }
            )
            cursor += scene_dur
        return resolved, round(cursor, 3)

    # First try generous natural pacing; gently trim pause padding only if needed to stay <= max_total_sec.
    for lead_in, tail_pad, scene_pad in [
        (0.15, 0.35, 0.25),
        (0.12, 0.25, 0.15),
        (0.08, 0.15, 0.05),
        (0.05, 0.08, 0.0),
    ]:
        resolved, total = _build(lead_in, tail_pad, scene_pad)
        if total <= max_total_sec:
            return resolved
    return resolved


def _measure_loudnorm(audio_path: Path, target_i: float = -18.0, target_tp: float = -2.0, target_lra: float = 9.0) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-xerror", "-i", str(audio_path),
            "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    stderr = proc.stderr
    idx = stderr.rfind("{")
    if idx < 0:
        raise RuntimeError(f"Could not parse loudnorm JSON for {audio_path}")
    return json.JSONDecoder().raw_decode(stderr[idx:])[0]


def _decode_f32_mono(audio_path: Path, sample_rate: int = 48000) -> list[int]:
    """Decode any audio file to 48 kHz mono 16-bit signed PCM samples via ffmpeg."""
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-xerror",
            "-i", str(audio_path),
            "-ar", str(sample_rate), "-ac", "1",
            "-f", "s16le", "-",
        ]
    )
    count = len(raw) // 2
    return list(struct.unpack(f"<{count}h", raw[: count * 2]))


def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_ass_time(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100)))
    h, rem = divmod(cs_total, 360_000)
    m, rem = divmod(rem, 6_000)
    s, cs = divmod(rem, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass_text(text: str) -> str:
    return text.replace("\\", r"\\").replace("{", "(").replace("}", ")").replace("\r\n", r"\N").replace("\n", r"\N")


def write_subtitles(cues: list[dict[str, Any]], srt_path: Path, ass_path: Path) -> None:
    """Write synchronized UTF-8 SRT and styled 1920x1080 ASS subtitle files (LF endings)."""
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    ass_path.parent.mkdir(parents=True, exist_ok=True)

    srt_blocks: list[str] = []
    for idx, cue in enumerate(cues, start=1):
        start_s = float(cue["start"])
        end_s = float(cue["end"])
        text = str(cue["text"]).strip()
        srt_blocks.append(f"{idx}\n{_fmt_srt_time(start_s)} --> {_fmt_srt_time(end_s)}\n{text}\n")
    with srt_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(srt_blocks))

    ass_header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1920\n"
        "PlayResY: 1080\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Segoe UI,28,&H00F8FAFC,&H000000FF,&H00000000,&H99000000,"
        "0,0,0,0,100,100,0,0,1,2,1,2,64,64,34,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    ass_lines: list[str] = []
    for cue in cues:
        start_s = float(cue["start"])
        end_s = float(cue["end"])
        text = _escape_ass_text(str(cue["text"]).strip())
        ass_lines.append(
            f"Dialogue: 0,{_fmt_ass_time(start_s)},{_fmt_ass_time(end_s)},Default,,0,0,0,,{text}\n"
        )
    with ass_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(ass_header + "".join(ass_lines))


def build_master_audio_track(
    timed_scenes: list[dict[str, Any]],
    *,
    total_duration: float,
    out_dir: Path,
    voice_profile: dict[str, Any],
    out_stem: str = "techcare-demo-mock-preview",
    audio_file: Path | None = None,
) -> dict[str, Any]:
    """Assemble ExMa-mastered 48 kHz mono WAV + stereo AAC 192k narration track."""
    out_dir.mkdir(parents=True, exist_ok=True)
    master_wav = out_dir / f"{out_stem}-narration.wav"
    out_m4a = out_dir / "narration.m4a"
    sr = int(voice_profile.get("sample_rate_hz", 48000))
    lufs = float(voice_profile.get("loudness_target_lufs", -18.0))
    tp = float(voice_profile.get("true_peak_dbtp", -2.0))
    lra = float(voice_profile.get("lra", 9.0))
    bitrate = str(voice_profile.get("aac_bitrate", "192k"))

    if audio_file is not None:
        if not audio_file.is_file():
            raise FileNotFoundError(f"Narration audio file not found: {audio_file}")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(audio_file),
                "-af", f"apad=whole_dur={total_duration:.3f},loudnorm=I={lufs}:TP={tp}:LRA={lra}",
                "-t", f"{total_duration:.3f}",
                "-ar", str(sr), "-ac", "2", "-c:a", "aac", "-b:a", bitrate,
                str(out_m4a),
            ],
            check=True,
        )
        return {
            "audio_path": str(out_m4a),
            "master_wav_path": None,
            "audio_mode": "user_narration_file",
            "source_file": str(audio_file),
            "cached_cues_used": 0,
            "detail": f"Đã ghép file thuyết minh của người dùng ({audio_file.name}).",
        }

    cached_cues: list[dict[str, Any]] = [
        {**cue, "global_start": scene["start"] + cue["local_start"], "global_end": scene["start"] + cue["local_end"]}
        for scene in timed_scenes
        for cue in scene["cues"]
        if cue.get("audio_path") and Path(cue["audio_path"]).is_file()
    ]

    if cached_cues:
        # Pure-stdlib PCM16 mixing with ExMa constant-gain loudness matching (zero pumping/clipping!).
        total_samples = int(round(total_duration * sr))
        master_buf = [0] * total_samples
        fade_len = int(round(0.006 * sr))  # 6ms fade-in/out

        per_cue_levels: list[dict[str, Any]] = []
        for cue in cached_cues:
            c_path = Path(cue["audio_path"])
            m = _measure_loudnorm(c_path, target_i=lufs, target_tp=tp, target_lra=lra)
            in_i = float(m["input_i"])
            in_tp = float(m["input_tp"])
            gain_db = min(lufs - in_i, -2.3 - in_tp)
            scale = 10.0 ** (gain_db / 20.0)

            samples = _decode_f32_mono(c_path, sample_rate=sr)
            n = len(samples)
            lead_in = float(cue.get("lead_in_sec", 0.15))
            start_ix = max(0, int(round((cue["global_start"] + lead_in) * sr)))
            for i in range(n):
                pos = start_ix + i
                if pos >= total_samples:
                    break
                env = 1.0
                if i < fade_len:
                    env = i / fade_len
                elif i >= n - fade_len:
                    env = (n - 1 - i) / fade_len
                val = int(round(samples[i] * scale * env))
                mixed = master_buf[pos] + val
                master_buf[pos] = max(-32767, min(32767, mixed))
            per_cue_levels.append(
                {
                    "id": cue["id"],
                    "input_lufs": round(in_i, 2),
                    "input_tp": round(in_tp, 2),
                    "gain_db": round(gain_db, 2),
                }
            )

        with wave.open(str(master_wav), "wb") as wf:
            wf.setparams((1, 2, sr, 0, "NONE", "not compressed"))
            wf.writeframes(struct.pack(f"<{len(master_buf)}h", *master_buf))

        # Encode stereo AAC using ExMa's exact pan matrix (-3 dB equal power).
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(master_wav),
                "-af", "pan=stereo|c0=0.707107*c0|c1=0.707107*c0",
                "-ar", str(sr), "-c:a", "aac", "-b:a", bitrate,
                str(out_m4a),
            ],
            check=True,
        )
        return {
            "audio_path": str(out_m4a),
            "master_wav_path": str(master_wav),
            "audio_mode": "cached_edge_tts_nam_minh",
            "voice_id": voice_profile.get("voice_id"),
            "rate": voice_profile.get("rate"),
            "cached_cues_used": len(cached_cues),
            "per_cue_gain_db": per_cue_levels,
            "detail": (
                f"Đã ghép & chuẩn hóa {len(cached_cues)} câu thoại {voice_profile.get('voice_id')} "
                f"(rate={voice_profile.get('rate')}, 48 kHz, {lufs} LUFS / {tp} dBTP)."
            ),
        }

    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-t", f"{total_duration:.3f}",
            "-i", f"anullsrc=r={sr}:cl=stereo",
            "-c:a", "aac", "-b:a", "64k",
            str(out_m4a),
        ],
        check=True,
    )
    return {
        "audio_path": str(out_m4a),
        "master_wav_path": None,
        "audio_mode": "silent_preview_pending_tts_authorization",
        "voice_id": voice_profile.get("voice_id"),
        "cached_cues_used": 0,
        "detail": (
            f"Preview im lặng kèm phụ đề tiếng Việt (.srt/.ass). Hồ sơ giọng: {voice_profile.get('voice_id')}."
        ),
    }


def measure_audio_quality(
    master_wav: Path | None,
    final_mp4: Path,
    timed_scenes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verify loudness, true peak (no clipping), and per-cue speech presence / deferral silence."""
    aac_ln = _measure_loudnorm(final_mp4)
    qa: dict[str, Any] = {
        "aac_lufs": round(float(aac_ln["input_i"]), 2),
        "aac_true_peak_dbtp": round(float(aac_ln["input_tp"]), 2),
        "aac_lra": round(float(aac_ln["input_lra"]), 2),
        "wav_lufs": None,
        "wav_true_peak_dbtp": None,
        "no_clipping": float(aac_ln["input_tp"]) < -1.0,
        "per_cue_checks": [],
        "silent_active_cues": [],
        "unexpected_audio_in_deferred": [],
        "all_cue_audio_ok": True,
    }
    if master_wav is not None and master_wav.is_file():
        wav_ln = _measure_loudnorm(master_wav)
        qa["wav_lufs"] = round(float(wav_ln["input_i"]), 2)
        qa["wav_true_peak_dbtp"] = round(float(wav_ln["input_tp"]), 2)
        qa["no_clipping"] = qa["no_clipping"] and float(wav_ln["input_tp"]) < -1.0

        with wave.open(str(master_wav), "rb") as wf:
            sr = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
        samples = struct.unpack(f"<{len(raw) // 2}h", raw)

        for scene in timed_scenes:
            for cue in scene["cues"]:
                g0 = scene["start"] + cue["local_start"]
                g1 = scene["start"] + cue["local_end"]
                i0 = max(0, int(round(g0 * sr)))
                i1 = min(len(samples), int(round(g1 * sr)))
                seg = samples[i0:i1]
                if not seg:
                    rms_db = -120.0
                else:
                    mean_sq = sum(s * s for s in seg) / len(seg)
                    rms_db = 20.0 * math.log10(max(1e-9, math.sqrt(mean_sq) / 32768.0))
                expect_audio = cue["audio_source"] == "cached_tts"
                ok = (rms_db > -45.0) if expect_audio else (rms_db < -60.0)
                if not ok:
                    if expect_audio:
                        qa["silent_active_cues"].append(cue["id"])
                    else:
                        qa["unexpected_audio_in_deferred"].append(cue["id"])
                qa["per_cue_checks"].append(
                    {
                        "id": cue["id"],
                        "start": round(g0, 2),
                        "end": round(g1, 2),
                        "audio_source": cue["audio_source"],
                        "rms_db": round(rms_db, 2),
                        "ok": ok,
                    }
                )
        qa["all_cue_audio_ok"] = not qa["silent_active_cues"] and not qa["unexpected_audio_in_deferred"]
    return qa


def write_audio_manifest(
    path: Path,
    *,
    voice_profile: dict[str, Any],
    timed_scenes: list[dict[str, Any]],
    audio_info: dict[str, Any],
    cache_stats: dict[str, Any],
    audio_qa: dict[str, Any] | None,
    total_duration: float,
    tts_enabled: bool,
) -> dict[str, Any]:
    manifest = {
        "schema_version": "audio-manifest-v2",
        "voice_profile": voice_profile,
        "tts_generation_requested": tts_enabled,
        "tts_authorized": bool(voice_profile.get("authorized_for_generation")),
        "audio_mode": audio_info.get("audio_mode"),
        "master_wav_path": audio_info.get("master_wav_path"),
        "detail": audio_info.get("detail"),
        "total_duration_seconds": round(total_duration, 3),
        "cache_stats": cache_stats,
        "audio_qa": audio_qa,
        "scenes": [
            {
                "id": s["id"],
                "start": s["start"],
                "end": s["end"],
                "duration_sec": s["duration_sec"],
                "has_real_audio": s["has_real_audio"],
                "cues": [
                    {
                        "id": c["id"],
                        "stage_index": c.get("stage_index"),
                        "tts_policy": c.get("tts_policy", "stable"),
                        "local_start": c["local_start"],
                        "local_end": c["local_end"],
                        "duration_sec": c["duration_sec"],
                        "raw_audio_duration_sec": c.get("raw_audio_duration_sec", 0.0),
                        "audio_source": c["audio_source"],
                        "display_text": c["display_text"],
                        "spoken_text": c["spoken_text"],
                    }
                    for c in s["cues"]
                ],
            }
            for s in timed_scenes
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    return manifest
