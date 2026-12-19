"""Redesigned automated product-demo video producer for TechCare Agent (1920x1080, 30fps).

Pipeline:
  1. Loads genuine CLI evidence from capture.json (demo/rehearse.py).
  2. Loads team/eval/voice config from demo/video_config.json and narration from
     demo/narration_manifest.json (ExMa-recovered vi-VN-NamMinhNeural profile).
  3. Checks .local/demo/audio_cache/ read-only (never calls TTS unless explicitly
     authorized via both --enable-tts and voice_profile.authorized_for_generation).
  4. Computes dynamic scene durations from actual audio length (or calibrated 170.0s).
  5. Renders crisp HTML5/CSS3 conversation bubbles, Execution Flow steppers, and
     evidence cards via headless Microsoft Edge (demo/ui_renderer.py).
  6. Smoothly crossfades states/scenes with ffmpeg xfade, overlays a FIXED
     frame-accurate progress bar, muxes AAC audio, exports SRT/ASS + audio_manifest.json,
     validates with ffprobe, and extracts representative screenshots.

Strict --final gate: refuses to render unless Scene 3 has genuine human staff
approval on the persisted workflow (refund_ledger_count == 1).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from demo.tts import (
    build_master_audio_track,
    compute_scene_timings,
    measure_audio_quality,
    synthesize_missing_edge_tts_cues,
    write_audio_manifest,
    write_subtitles,
)
from demo.ui_renderer import build_scene_pages, render_all_pages


def _render_scene_video_with_xfade(
    state_pngs: list[Path],
    state_durations: list[float],
    out_mp4: Path,
    *,
    fps: int = 30,
    fade_sec: float = 0.35,
) -> float:
    """Stitch a scene's progressive PNG states with smooth xfade transitions.

    Compensates input clip durations for transition overlaps so the resulting
    video matches sum(state_durations) accurately.
    """
    n = len(state_pngs)
    assert n == len(state_durations) and n >= 1
    target_total = sum(state_durations)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    if n == 1:
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-loop", "1", "-framerate", str(fps), "-t", f"{target_total:.3f}",
                "-i", str(state_pngs[0]),
                "-vf", "format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-r", str(fps), "-an",
                str(out_mp4),
            ],
            check=True,
        )
        return target_total

    # Extend every clip except the last by fade_sec so xfade overlap preserves exact scene duration.
    inputs: list[str] = []
    filter_parts: list[str] = []
    offsets: list[float] = []
    running = 0.0
    for i, (png, dur) in enumerate(zip(state_pngs, state_durations)):
        clip_len = dur + (fade_sec if i < n - 1 else 0.0)
        inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{clip_len:.3f}", "-i", str(png)]
        filter_parts.append(f"[{i}:v]format=yuv420p,setsar=1[v{i}]")
        if i < n - 1:
            running += dur
            offsets.append(running)

    prev = "[v0]"
    for i in range(1, n):
        out_lbl = f"[xf{i}]" if i < n - 1 else "[vout]"
        off = max(0.0, offsets[i - 1] - fade_sec)
        # Wait: exact offset with clip_len = dur + fade_sec is sum(prev_durs) - fade_sec -> NO:
        #   clip0 covers [0, d0 + f]. Transition starts at t = d0 (overlap [d0, d0 + f]).
        #   Then combined covers [0, d0 + d1 + f].
        off = offsets[i - 1]
        filter_parts.append(
            f"{prev}[v{i}]xfade=transition=fade:duration={fade_sec:.3f}:offset={off:.3f}{out_lbl}"
        )
        prev = out_lbl

    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            *inputs,
            "-filter_complex", ";".join(filter_parts),
            "-map", "[vout]",
            "-t", f"{target_total:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(fps), "-an",
            str(out_mp4),
        ],
        check=True,
    )
    return target_total


def _concat_scenes_and_overlay_progress(
    scene_mp4s: list[Path],
    audio_path: Path,
    out_mp4: Path,
    *,
    total_duration: float,
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
    bar_y: int = 82,
    bar_h: int = 6,
) -> None:
    """Join all scenes cleanly and composite a frame-accurate gliding progress bar + AAC audio."""
    concat_file = out_mp4.parent / "scenes_concat.txt"
    concat_file.write_text(
        "".join(f"file '{p.resolve().as_posix()}'\n" for p in scene_mp4s),
        encoding="utf-8",
        newline="\n",
    )
    # Build a crisp full-width solid progress bar color source and slide its x position from -W to 0 over total_duration!
    filter_complex = (
        f"[0:v]fps={fps},format=yuv420p[base];"
        f"[2:v]format=yuv420p[bar];"
        f"[base][bar]overlay=x='-{width}+{width}*t/{total_duration:.3f}':y={bar_y}:eval=frame:shortest=1[vout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-i", str(audio_path),
            "-f", "lavfi", "-t", f"{total_duration:.3f}",
            "-i", f"color=c=0x38bdf8:s={width}x{bar_h}:r={fps}",
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-map", "1:a:0",
            "-t", f"{total_duration:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )


def _probe(video_path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration,size",
            "-of", "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {proc.stderr.strip()}")
    data = json.loads(proc.stdout)
    streams = data.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    a = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fmt = data.get("format") or {}
    return {
        "video_codec": v.get("codec_name"),
        "audio_codec": a.get("codec_name"),
        "width": int(v.get("width", 0)),
        "height": int(v.get("height", 0)),
        "r_frame_rate": v.get("r_frame_rate"),
        "duration_seconds": round(float(fmt.get("duration", 0.0)), 2),
        "size_bytes": int(fmt.get("size", 0)),
    }


def _extract_frame(video_path: Path, timestamp_sec: float, out_png: Path) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{max(0.0, timestamp_sec):.2f}",
            "-i", str(video_path),
            "-frames:v", "1",
            str(out_png),
        ],
        check=True,
    )


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="TechCare Agent redesigned product-demo video producer")
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--draft", action="store_true", help="Allow mock/draft preview while real eval or human approval is pending")
    group.add_argument("--final", action="store_true", help="Require genuine human approval & refund_ledger=1")
    parser.add_argument("--capture", type=Path, default=None)
    parser.add_argument("--config", type=Path, default=REPO_ROOT / "demo" / "video_config.json")
    parser.add_argument("--narration-manifest", type=Path, default=REPO_ROOT / "demo" / "narration_manifest.json")
    parser.add_argument("--audio-file", type=Path, default=None)
    parser.add_argument("--enable-tts", action="store_true", help="Synthesize missing stable cues via Edge-TTS ONLY if config authorizes")
    parser.add_argument("--include-deferred-eval", action="store_true", help="Allow synthesizing defer_until_final_eval cues after official metrics are confirmed")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / ".local" / "demo" / "video")
    args = parser.parse_args()

    is_final = bool(args.final)
    variant = "final" if is_final else "preview"
    capture_path = args.capture or (REPO_ROOT / ".local" / "demo" / f"rehearsal-{args.mode}" / "capture.json")
    if not capture_path.is_file():
        print(f"Không tìm thấy {capture_path}. Hãy chạy demo/rehearse.py --mode {args.mode} trước.")
        return 2

    config = json.loads(args.config.read_text(encoding="utf-8"))
    narration_manifest = json.loads(args.narration_manifest.read_text(encoding="utf-8"))
    capture = json.loads(capture_path.read_text(encoding="utf-8"))

    if capture.get("mode") != args.mode:
        print(f"Chế độ không khớp: capture='{capture.get('mode')}', yêu cầu --mode {args.mode}.")
        return 2

    checks = capture.get("checks") or {}
    base_required = [
        "intro_check_ok",
        "scene1_order_lookup_ok",
        "scene2_policy_citations_ok",
        "scene3_pending_before_write_ok",
        "scene4_injection_blocked_ok",
        "eval_artifacts_loaded_ok",
    ]
    missing = [k for k in base_required if not checks.get(k)]
    if missing:
        print(f"Capture chưa đạt kiểm tra bắt buộc: {missing}")
        return 2

    s3_staff = ((capture.get("scenes") or {}).get("scene3") or {}).get("staff") or {}
    human_approved = bool(
        s3_staff.get("staff_approved_in_this_run")
        and ((s3_staff.get("db_after_staff") or {}).get("refund_ledger_count") == 1)
    )
    if is_final and not human_approved:
        print(
            "TỪ CHỐI xuất video --final: Cảnh 3 chưa có phê duyệt nhân viên thật trên workflow đã lưu "
            "(refund_ledger phải bằng 1). Hãy chạy .\\demo\\approve_pending.ps1 -Mode "
            f"{args.mode} rồi chạy lại."
        )
        return 2

    out_dir: Path = args.out_dir
    ui_dir = out_dir / "ui_frames"
    seg_dir = out_dir / "segments_v2"
    shot_dir = out_dir / "screenshots"
    for d in (out_dir, ui_dir, seg_dir, shot_dir):
        d.mkdir(parents=True, exist_ok=True)

    voice_profile = config.get("voice_profile") or {}
    cache_dir = REPO_ROOT / str((config.get("narration") or {}).get("cache_dir", ".local/demo/audio_cache"))

    # Collect all cues to check cache read-only or synthesize authorized stable cues only.
    all_raw_cues = [
        cue
        for sc_def in narration_manifest["scenes"]
        for cue in (sc_def["final_cues"] if (is_final and sc_def.get("final_cues")) else sc_def["cues"])
    ]
    audio_map, cache_stats = synthesize_missing_edge_tts_cues(
        all_raw_cues,
        voice_profile,
        cache_dir,
        enable_tts=bool(args.enable_tts),
        include_deferred=bool(args.include_deferred_eval),
    )

    timed_scenes = compute_scene_timings(
        narration_manifest["scenes"],
        audio_map,
        is_final=is_final,
        max_total_sec=float((config.get("video") or {}).get("max_duration_seconds", 180)) - 2.0,
    )
    total_duration = round(sum(s["duration_sec"] for s in timed_scenes), 3)

    # Render HTML5/CSS3 states via headless Edge.
    pages_by_scene = build_scene_pages(
        capture,
        config,
        timed_scenes,
        is_final=is_final,
        human_approved=human_approved,
    )
    pngs_by_scene = render_all_pages(pages_by_scene, ui_dir)

    fps = int((config.get("video") or {}).get("fps", 30))
    scene_mp4s: list[Path] = []
    for scene in timed_scenes:
        sid = scene["id"]
        pngs = pngs_by_scene[sid]
        cues = scene["cues"]
        # Align each state PNG duration strictly to its cue duration!
        state_durs = [float(c["duration_sec"]) for c in cues[: len(pngs)]]
        if len(state_durs) < len(pngs):
            each = scene["duration_sec"] / len(pngs)
            state_durs = [each] * len(pngs)
        elif sum(state_durs) != scene["duration_sec"]:
            state_durs[-1] += scene["duration_sec"] - sum(state_durs)
        seg_mp4 = seg_dir / f"{sid}.mp4"
        _render_scene_video_with_xfade(pngs, state_durs, seg_mp4, fps=fps, fade_sec=0.35)
        scene_mp4s.append(seg_mp4)

    # Export subtitles (.srt + .ass) & audio manifest.
    global_cues = [
        {"start": s["start"] + c["local_start"], "end": s["start"] + c["local_end"], "text": c["display_text"]}
        for s in timed_scenes
        for c in s["cues"]
    ]
    srt_path = out_dir / f"techcare-demo-{args.mode}-{variant}.srt"
    ass_path = out_dir / f"techcare-demo-{args.mode}-{variant}.ass"
    write_subtitles(global_cues, srt_path, ass_path)

    out_stem = f"techcare-demo-{args.mode}-{variant}"
    narration_cfg = config.get("narration") or {}
    audio_file_arg = args.audio_file or (Path(narration_cfg["audio_file"]) if narration_cfg.get("audio_file") else None)
    audio_info = build_master_audio_track(
        timed_scenes,
        total_duration=total_duration,
        out_dir=out_dir,
        voice_profile=voice_profile,
        out_stem=out_stem,
        audio_file=audio_file_arg,
    )

    final_mp4 = out_dir / f"{out_stem}.mp4"
    _concat_scenes_and_overlay_progress(
        scene_mp4s,
        Path(audio_info["audio_path"]),
        final_mp4,
        total_duration=total_duration,
        fps=fps,
        width=1920,
        height=1080,
        bar_y=82,
        bar_h=6,
    )

    # Full decode integrity check (audio + video).
    decode_proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(final_mp4), "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    full_decode_ok = decode_proc.returncode == 0

    master_wav_path = Path(audio_info["master_wav_path"]) if audio_info.get("master_wav_path") else None
    audio_qa = measure_audio_quality(master_wav_path, final_mp4, timed_scenes)
    audio_manifest = write_audio_manifest(
        out_dir / "audio_manifest.json",
        voice_profile=voice_profile,
        timed_scenes=timed_scenes,
        audio_info=audio_info,
        cache_stats=cache_stats,
        audio_qa=audio_qa,
        total_duration=total_duration,
        tts_enabled=bool(args.enable_tts),
    )

    probe = _probe(final_mp4)
    tmap = {s["id"]: s for s in timed_scenes}
    # Extract representative screenshots spanning progress bar from ~6% to ~95%!
    shots = [
        ("00_intro.png", tmap["00_intro"]["start"] + min(10.0, tmap["00_intro"]["duration_sec"] - 1.0)),
        ("01_scene1_intent.png", tmap["01_scene1"]["start"] + min(8.0, tmap["01_scene1"]["duration_sec"] * 0.35)),
        ("01_scene1_complete.png", tmap["01_scene1"]["end"] - 2.0),
        ("02_scene2_rag_citations.png", tmap["02_scene2"]["end"] - 2.0),
        ("03a_scene3_pending.png", tmap["03a_scene3_pending"]["end"] - 2.0),
        ("03b_scene3_staff_boundary.png", tmap["03b_scene3_staff"]["end"] - 2.0),
        ("04_scene4_injection_blocked.png", tmap["04_scene4"]["end"] - 2.0),
        ("05_eval_summary.png", tmap["05_eval"]["end"] - 2.0),
    ]
    extracted: list[str] = []
    for fname, ts in shots:
        p = shot_dir / fname
        _extract_frame(final_mp4, ts, p)
        extracted.append(p.relative_to(REPO_ROOT).as_posix() if p.is_relative_to(REPO_ROOT) else str(p))

    validation = {
        "video_path": final_mp4.relative_to(REPO_ROOT).as_posix() if final_mp4.is_relative_to(REPO_ROOT) else str(final_mp4),
        "narration_wav_path": (
            master_wav_path.relative_to(REPO_ROOT).as_posix()
            if (master_wav_path is not None and master_wav_path.is_relative_to(REPO_ROOT))
            else (str(master_wav_path) if master_wav_path is not None else None)
        ),
        "srt_path": srt_path.relative_to(REPO_ROOT).as_posix() if srt_path.is_relative_to(REPO_ROOT) else str(srt_path),
        "ass_path": ass_path.relative_to(REPO_ROOT).as_posix() if ass_path.is_relative_to(REPO_ROOT) else str(ass_path),
        "audio_manifest_path": (out_dir / "audio_manifest.json").relative_to(REPO_ROOT).as_posix(),
        "screenshots": extracted,
        "variant": variant,
        "mode": args.mode,
        "probe": probe,
        "full_decode_ok": full_decode_ok,
        "duration_limit_seconds": 180.0,
        "duration_target_range": [165.0, 175.0],
        "duration_ok": 0 < probe["duration_seconds"] < 180.0,
        "resolution_ok": probe["width"] == 1920 and probe["height"] == 1080,
        "codec_ok": probe["video_codec"] == "h264" and probe["audio_codec"] == "aac",
        "progress_bar_method": "ffmpeg overlay eval=frame sliding color bar at y=82",
        "audio_mode": audio_info["audio_mode"],
        "voice_profile_recovered": voice_profile.get("voice_id"),
        "cache_stats": cache_stats,
        "audio_qa": {
            "wav_lufs": audio_qa["wav_lufs"],
            "wav_true_peak_dbtp": audio_qa["wav_true_peak_dbtp"],
            "aac_lufs": audio_qa["aac_lufs"],
            "aac_true_peak_dbtp": audio_qa["aac_true_peak_dbtp"],
            "aac_lra": audio_qa["aac_lra"],
            "no_clipping": audio_qa["no_clipping"],
            "silent_active_cues": audio_qa["silent_active_cues"],
            "unexpected_audio_in_deferred": audio_qa["unexpected_audio_in_deferred"],
            "all_cue_audio_ok": audio_qa["all_cue_audio_ok"],
        },
        "required_scenes_present": {
            "scene1_order_lookup": bool(checks.get("scene1_order_lookup_ok")),
            "scene2_policy_rag_citations": bool(checks.get("scene2_policy_citations_ok")),
            "scene3_refund_pending": bool(checks.get("scene3_pending_before_write_ok")),
            "scene3_staff_approved_live": human_approved,
            "scene4_prompt_injection_blocked_audit": bool(checks.get("scene4_injection_blocked_ok")),
        },
        "all_automated_checks_ok": (
            full_decode_ok
            and 0 < probe["duration_seconds"] < 180.0
            and probe["width"] == 1920
            and probe["height"] == 1080
            and probe["video_codec"] == "h264"
            and probe["audio_codec"] == "aac"
            and audio_qa["no_clipping"]
            and audio_qa["all_cue_audio_ok"]
            and srt_path.is_file()
            and ass_path.is_file()
        ),
    }
    (out_dir / "validation.json").write_text(json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    print(json.dumps(validation, ensure_ascii=False, indent=2))
    return 0 if validation["all_automated_checks_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
