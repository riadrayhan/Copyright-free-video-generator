"""Core video engine: AI transform + blend two videos into one silent output.

Uses OpenCV only (no MoviePy), so:
- Output has no audio track (background music/audio is removed automatically).
- Packaging to a standalone .exe with PyInstaller is reliable.
"""

import os
import subprocess
import sys
import urllib.request

import cv2
import numpy as np

# Use every CPU optimization OpenCV has available (faster processing).
cv2.setUseOptimized(True)
try:
    cv2.setNumThreads(max(1, os.cpu_count() or 1))
except Exception:
    pass

MODEL_URL = (
    "https://cs.stanford.edu/people/jcjohns/fast-neural-style/"
    "models/eccv16/starry_night.t7"
)
MODEL_FILE = "starry_night.t7"

_net_cache = {}


def app_dir() -> str:
    """Folder where the app/exe lives (for writable files like the model)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def resource_path(relative: str) -> str:
    """Path to a bundled resource. Works in dev and in a PyInstaller exe."""
    base = getattr(sys, "_MEIPASS", app_dir())
    return os.path.join(base, relative)


def get_model_path(log=None) -> str:
    """Return a usable model path, preferring a bundled copy, else download."""
    bundled = resource_path(MODEL_FILE)
    if os.path.exists(bundled):
        return bundled

    local = os.path.join(app_dir(), MODEL_FILE)
    if not os.path.exists(local):
        if log:
            log("Downloading free AI style-transfer model (first run only)...")
        urllib.request.urlretrieve(MODEL_URL, local)
        if log:
            log("Model downloaded.")
    return local


def load_style_net(log=None):
    """Load (and cache) the neural style-transfer network."""
    path = get_model_path(log=log)
    if path not in _net_cache:
        _net_cache[path] = cv2.dnn.readNetFromTorch(path)
    return _net_cache[path]


def stylize(frame_bgr, net):
    """Run AI neural style transfer on a single BGR frame."""
    height, width = frame_bgr.shape[:2]
    blob = cv2.dnn.blobFromImage(
        frame_bgr,
        1.0,
        (width, height),
        (103.939, 116.779, 123.680),
        swapRB=False,
        crop=False,
    )
    net.setInput(blob)
    out = net.forward().reshape(3, height, width)
    out[0] += 103.939
    out[1] += 116.779
    out[2] += 123.680
    out = out.transpose(1, 2, 0)
    return np.clip(out, 0, 255).astype("uint8")


def download_video(url: str, output_path: str, log=None) -> str:
    """Download a single-file MP4 from a link (no audio merge needed)."""
    import yt_dlp

    if os.path.exists(output_path):
        os.remove(output_path)

    ydl_opts = {
        "format": "best[ext=mp4]/best",
        "outtmpl": output_path,
        "noplaylist": True,
        "quiet": True,
    }
    if log:
        log(f"Downloading video from: {url}")
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
    if log:
        log("Download complete.")
    return output_path


def add_background_music(video_path: str, audio_path: str, output_path: str, log=None) -> str:
    """Mux a background music track onto a (silent) video using bundled FFmpeg.

    The audio loops if it is shorter than the video, and is trimmed to the video
    length so the music plays for the whole clip.
    """
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg, "-y",
        "-i", video_path,
        "-stream_loop", "-1", "-i", audio_path,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        output_path,
    ]
    if log:
        log("Adding background music with FFmpeg...")
    creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    result = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "ignore")[-500:]
        raise RuntimeError("FFmpeg failed to add music:\n" + detail)
    return output_path


# ----------------------------------------------------------------------
# Professional effects pipeline (fast, OpenCV-only)
# ----------------------------------------------------------------------
_vignette_cache = {}


def cinematic_grade(frame, strength=1.0):
    """Fast cinematic color grade: teal-orange, contrast and saturation.

    ``strength`` scales the intensity (1.0 = normal, 2.0+ = very strong).
    """
    out = frame.astype(np.float32)
    out[..., 2] *= 1.0 + 0.06 * strength  # lift reds/oranges (highlights)
    out[..., 0] *= 1.0 + 0.03 * strength  # lift blues (shadows) -> teal-orange
    out = np.clip(out, 0, 255).astype(np.uint8)
    out = cv2.convertScaleAbs(out, alpha=1.0 + 0.12 * strength, beta=-6 * strength)
    hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * (1.0 + 0.18 * strength), 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def sharpen(frame, amount=0.6):
    """Unsharp mask for a crisp, professional look."""
    blur = cv2.GaussianBlur(frame, (0, 0), 2.0)
    return cv2.addWeighted(frame, 1 + amount, blur, -amount, 0)


def _vignette_mask(height, width, strength):
    key = (height, width, round(strength, 2))
    if key not in _vignette_cache:
        kx = cv2.getGaussianKernel(width, width * 0.45)
        ky = cv2.getGaussianKernel(height, height * 0.45)
        mask = ky @ kx.T
        mask = mask / mask.max()
        mask = (1 - strength) + strength * mask
        _vignette_cache[key] = mask[..., None].astype(np.float32)
    return _vignette_cache[key]


def vignette(frame, strength=0.35):
    mask = _vignette_mask(frame.shape[0], frame.shape[1], strength)
    return (frame.astype(np.float32) * mask).clip(0, 255).astype(np.uint8)


def film_grain(frame, amount=5.0):
    noise = np.random.normal(0, amount, frame.shape).astype(np.float32)
    return np.clip(frame.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def apply_polish(frame, grain=False, strength=1.0):
    """Final cohesive professional polish over the composed frame."""
    out = sharpen(frame, min(1.2, 0.35 * strength))
    out = vignette(out, min(0.6, 0.30 * strength))
    if grain:
        out = film_grain(out, 4.0 * strength)
    return out


def apply_effect(frame, effect, net=None, fast_ai=True, strength=1.0):
    """Apply the chosen look to the generated layer."""
    if effect == "ai" and net is not None:
        height, width = frame.shape[:2]
        if fast_ai and width > 640:
            small = cv2.resize(frame, (640, int(height * 640 / width)), interpolation=cv2.INTER_AREA)
            styled = stylize(small, net)
            styled = cv2.resize(styled, (width, height), interpolation=cv2.INTER_LINEAR)
        else:
            styled = stylize(frame, net)
        # Extra grade so "more effect" also affects AI art.
        return cinematic_grade(styled, 0.5 * strength)
    if effect == "cinematic":
        return cinematic_grade(frame, strength)
    return frame


# ----------------------------------------------------------------------
# Composition helpers (spatial 40% / 60%, not transparency)
# ----------------------------------------------------------------------
def _fit_cover(frame, target_w, target_h):
    """Resize + center-crop so the frame fully covers target size (no bars)."""
    target_w = max(2, target_w)
    target_h = max(2, target_h)
    height, width = frame.shape[:2]
    scale = max(target_w / width, target_h / height)
    new_w, new_h = max(target_w, int(width * scale)), max(target_h, int(height * scale))
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    x0 = (new_w - target_w) // 2
    y0 = (new_h - target_h) // 2
    return resized[y0:y0 + target_h, x0:x0 + target_w]


def _fit_contain(frame, target_w, target_h, darken=0.55):
    """Fit the WHOLE frame inside the target (NO crop), with a blurred fill behind.

    The entire source frame is always visible; empty space is filled with a
    softly blurred, darkened copy so there are no harsh black bars.
    """
    target_w = max(2, target_w)
    target_h = max(2, target_h)
    height, width = frame.shape[:2]
    scale = min(target_w / width, target_h / height)
    new_w, new_h = max(1, int(round(width * scale))), max(1, int(round(height * scale)))
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    # Fast blurred background: blur at low resolution, then upscale.
    bg = _fit_cover(frame, target_w, target_h)
    small = cv2.resize(bg, (max(1, target_w // 6), max(1, target_h // 6)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 4)
    bg = cv2.resize(small, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
    bg = (bg.astype(np.float32) * darken).astype(np.uint8)
    x0 = (target_w - new_w) // 2
    y0 = (target_h - new_h) // 2
    bg[y0:y0 + new_h, x0:x0 + new_w] = resized
    return bg


def _rounded_mask(height, width, radius):
    mask = np.zeros((height, width), np.uint8)
    cv2.rectangle(mask, (radius, 0), (width - radius, height), 255, -1)
    cv2.rectangle(mask, (0, radius), (width, height - radius), 255, -1)
    for cx, cy in [(radius, radius), (width - radius, radius), (radius, height - radius), (width - radius, height - radius)]:
        cv2.circle(mask, (cx, cy), radius, 255, -1)
    return mask


def add_pip(background, overlay, scale=0.4, position="br", margin=28, border=3):
    """Place the input video as a rounded Picture-in-Picture with shadow + border."""
    H, W = background.shape[:2]
    ow = min(max(2, int(W * scale)), W - 2 * margin)
    oh = min(max(2, int(round(overlay.shape[0] * ow / overlay.shape[1]))), H - 2 * margin)
    small = cv2.resize(overlay, (ow, oh), interpolation=cv2.INTER_AREA)
    radius = max(2, int(min(ow, oh) * 0.08))
    rmask = _rounded_mask(oh, ow, radius)

    if position == "br":
        x, y = W - ow - margin, H - oh - margin
    elif position == "bl":
        x, y = margin, H - oh - margin
    elif position == "tr":
        x, y = W - ow - margin, margin
    elif position == "tl":
        x, y = margin, margin
    else:
        x, y = (W - ow) // 2, (H - oh) // 2

    out = background.copy()

    # Soft drop shadow.
    shadow = np.zeros((H, W), np.float32)
    off = 10
    ys, xs = y + off, x + off
    ys2, ye2 = max(0, ys), min(H, ys + oh)
    xs2, xe2 = max(0, xs), min(W, xs + ow)
    if ye2 > ys2 and xe2 > xs2:
        shadow[ys2:ye2, xs2:xe2] = rmask[ys2 - ys:ys2 - ys + (ye2 - ys2), xs2 - xs:xs2 - xs + (xe2 - xs2)] / 255.0
    shadow = cv2.GaussianBlur(shadow, (0, 0), 9) * 0.5
    out = (out.astype(np.float32) * (1 - shadow[..., None])).astype(np.uint8)

    # Composite the rounded PiP.
    alpha = (rmask / 255.0)[..., None].astype(np.float32)
    roi = out[y:y + oh, x:x + ow].astype(np.float32)
    out[y:y + oh, x:x + ow] = (small.astype(np.float32) * alpha + roi * (1 - alpha)).astype(np.uint8)

    # White rounded border.
    border_mask = rmask - cv2.erode(rmask, np.ones((border * 2, border * 2), np.uint8))
    bm = (border_mask / 255.0)[..., None].astype(np.float32)
    roi2 = out[y:y + oh, x:x + ow].astype(np.float32)
    out[y:y + oh, x:x + ow] = (np.array([245, 245, 245], np.float32) * bm + roi2 * (1 - bm)).astype(np.uint8)
    return out


def split_screen(generated, input_frame, gen_ratio, out_w, out_h, divider=3):
    """Side-by-side: generated layer (gen_ratio) | input video (the rest)."""
    lw = int(out_w * gen_ratio)
    rw = out_w - lw
    canvas = np.zeros((out_h, out_w, 3), np.uint8)
    canvas[:, :lw] = _fit_cover(generated, lw, out_h)
    canvas[:, lw:] = _fit_cover(input_frame, rw, out_h)
    if divider > 0:
        cv2.line(canvas, (lw, 0), (lw, out_h), (20, 20, 20), divider + 2)
        cv2.line(canvas, (lw, 0), (lw, out_h), (245, 245, 245), divider)
    return canvas


def generate_composed_video(
    input_path: str,
    generated_path: str,
    output_path: str,
    layout: str = "pip",
    input_scale: float = 0.4,
    gen_ratio: float = 0.6,
    effect: str = "cinematic",
    polish: bool = True,
    grain: bool = False,
    out_width: int = 1280,
    pip_position: str = "br",
    fast_ai: bool = True,
    effect_strength: float = 1.5,
    music_path: str = None,
    progress=None,
    log=None,
    should_cancel=None,
) -> str:
    """Combine two videos into ONE professional, silent output.

    - input_path: your video.
    - generated_path: the link/generated video (the layer with effects).
    - layout: ``columns`` (equal side-by-side, same width), ``stack``
      (top/bottom, same width), ``split`` (adjustable side-by-side), or
      ``pip`` (small inset).
    - effect: ``cinematic`` (fast pro grade), ``ai`` (style transfer), or ``none``.
    - effect_strength: 1.0 normal, higher = stronger look.
    - Output is written with OpenCV, so it has NO audio (music removed).
    """

    def emit(msg):
        if log:
            log(msg)

    gen_cap = cv2.VideoCapture(generated_path)
    if not gen_cap.isOpened():
        raise RuntimeError(f"Cannot open generated/link video: {generated_path}")
    in_cap = cv2.VideoCapture(input_path)
    if not in_cap.isOpened():
        gen_cap.release()
        raise RuntimeError(f"Cannot open input video: {input_path}")

    fps = gen_cap.get(cv2.CAP_PROP_FPS) or 24.0
    gw = int(gen_cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or out_width
    gh = int(gen_cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or int(out_width * 9 / 16)

    W = max(2, out_width)
    W -= W % 2
    if layout in ("split", "columns", "stack"):
        H = int(round(W * 9 / 16))
    else:  # pip
        H = int(round(gh * W / gw))
    H -= H % 2

    net = load_style_net(log=log) if effect == "ai" else None
    if effect == "ai":
        emit("AI art mode is slower. Cinematic mode is much faster.")

    # If music is added, render a silent temp file first, then mux audio into output.
    silent_target = output_path
    if music_path:
        silent_target = output_path + ".silent.mp4"

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(silent_target, fourcc, fps, (W, H))
    if not writer.isOpened():
        gen_cap.release()
        in_cap.release()
        raise RuntimeError("Cannot create output video file.")

    gcount = int(gen_cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    icount = int(in_cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    total = max(gcount, icount) or gcount or icount or 300

    emit(f"Rendering {W}x{H} | layout={layout} | effect={effect} | output is silent (audio removed).")
    written = 0
    try:
        while written < total:
            if should_cancel and should_cancel():
                emit("Cancelled by user.")
                break

            ok_g, gframe = gen_cap.read()
            if not ok_g:
                gen_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok_g, gframe = gen_cap.read()
                if not ok_g:
                    break

            ok_i, iframe = in_cap.read()
            if not ok_i:
                in_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok_i, iframe = in_cap.read()
                if not ok_i:
                    iframe = gframe.copy()

            if layout in ("split", "columns"):
                ratio = 0.5 if layout == "columns" else gen_ratio
                left_w = int(W * ratio)
                left_w -= left_w % 2
                left = apply_effect(_fit_cover(gframe, left_w, H), effect, net, fast_ai, effect_strength)
                right = _fit_cover(iframe, W - left_w, H)
                frame = np.zeros((H, W, 3), np.uint8)
                frame[:, :left_w] = left
                frame[:, left_w:] = right
                cv2.line(frame, (left_w, 0), (left_w, H), (20, 20, 20), 5)
                cv2.line(frame, (left_w, 0), (left_w, H), (245, 245, 245), 3)
            elif layout == "stack":
                top_h = int(round(H * gen_ratio))
                top_h -= top_h % 2
                bottom_h = H - top_h
                # Top = your input video, fills the whole panel (no black space).
                top = _fit_cover(iframe, W, top_h)
                # Bottom = generated / link video, fills the whole panel, with effect.
                bottom = apply_effect(_fit_cover(gframe, W, bottom_h), effect, net, fast_ai, effect_strength)
                frame = np.zeros((H, W, 3), np.uint8)
                frame[:top_h] = top
                frame[top_h:] = bottom
                cv2.line(frame, (0, top_h), (W, top_h), (20, 20, 20), 5)
                cv2.line(frame, (0, top_h), (W, top_h), (245, 245, 245), 3)
            else:  # pip
                background = apply_effect(_fit_cover(gframe, W, H), effect, net, fast_ai, effect_strength)
                frame = add_pip(background, iframe, scale=input_scale, position=pip_position)

            if polish:
                frame = apply_polish(frame, grain=grain, strength=effect_strength)

            writer.write(frame)
            written += 1
            if progress and total:
                progress(min(written / total, 1.0))
    finally:
        gen_cap.release()
        in_cap.release()
        writer.release()

    if music_path:
        emit("Adding background music...")
        try:
            add_background_music(silent_target, music_path, output_path, log=log)
        finally:
            if silent_target != output_path and os.path.exists(silent_target):
                try:
                    os.remove(silent_target)
                except OSError:
                    pass
        emit(f"Done. Saved video with background music: {output_path}")
    else:
        emit(f"Done. Saved professional silent video: {output_path}")
    return output_path


def generate_blended_video(main_path, second_path, output_path, generated_ratio=0.6,
                           max_width=720, apply_style=True, progress=None, log=None,
                           should_cancel=None):
    """Backward-compatible wrapper -> Picture-in-Picture composition."""
    return generate_composed_video(
        input_path=main_path,
        generated_path=second_path,
        output_path=output_path,
        layout="pip",
        input_scale=1.0 - generated_ratio,
        gen_ratio=generated_ratio,
        effect="ai" if apply_style else "cinematic",
        out_width=max(640, max_width * 2),
        progress=progress,
        log=log,
        should_cancel=should_cancel,
    )
