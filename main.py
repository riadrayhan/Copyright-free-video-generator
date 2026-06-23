"""Command-line interface for the AI Video Blender.

Combines TWO videos into ONE professional, silent output (stacked):
    - your input video     -> TOP ~60%, fills the panel
    - generated/link video -> BOTTOM ~40%, fills the panel, with effects

The GUI (app.py) and this CLI share the same engine in video_engine.py.
"""

import argparse

import video_engine as engine


def confirm_usage_rights(skip_prompt: bool) -> None:
    if skip_prompt:
        return

    print("\nImportant: AI editing and audio removal do not erase copyright.")
    print(
        "Use this only with videos you own, public-domain videos, Creative Commons "
        "videos, or videos you have permission to modify and upload."
    )
    answer = input("Type YES to confirm you have the rights to use these videos: ").strip()
    if answer != "YES":
        raise PermissionError("Stopped because usage rights were not confirmed.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Stack your video (top ~60%, shown fully) over a generated/link video (bottom ~40%, with effect) into one silent video."
    )
    parser.add_argument("--input", help="Path to your input video (TOP ~60%).")
    parser.add_argument("--input-url", help="Link to download your input video instead of a file.")
    parser.add_argument("--generated", help="Path to the generated/link video (BOTTOM ~40%, with effect).")
    parser.add_argument("--generated-url", help="Link to download the generated video instead of a file.")
    parser.add_argument("--output", default="final_blended_video.mp4", help="Output MP4 path.")
    parser.add_argument("--layout", choices=["stack", "columns", "split", "pip"], default="stack", help="Composition layout (default: top/bottom stack).")
    parser.add_argument("--effect", choices=["cinematic", "none"], default="cinematic", help="Look for the generated layer.")
    parser.add_argument("--input-scale", type=float, default=0.4, help="Your video size as a fraction (PiP).")
    parser.add_argument("--gen-ratio", type=float, default=0.6, help="Top (generated) height fraction for stack, or width fraction for split.")
    parser.add_argument("--out-width", type=int, default=1280, help="Output width: 854, 1280, or 1920.")
    parser.add_argument("--position", choices=["br", "bl", "tr", "tl", "center"], default="br", help="PiP position.")
    parser.add_argument("--strength", type=float, default=1.5, help="Effect strength (1.0 normal, higher = stronger).")
    parser.add_argument("--music", help="Optional background music file (mp3/wav/m4a/aac...).")
    parser.add_argument("--no-polish", action="store_true", help="Disable the final professional polish.")
    parser.add_argument("--grain", action="store_true", help="Add subtle film grain.")
    parser.add_argument("--i-own-rights", action="store_true", help="Skip the interactive rights confirmation.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    confirm_usage_rights(args.i_own_rights)

    input_file = args.input
    if not input_file and args.input_url:
        input_file = engine.download_video(args.input_url, "downloaded_input.mp4", log=print)
    if not input_file:
        raise ValueError("Provide --input <file> or --input-url <link>.")

    generated_file = args.generated
    if not generated_file and args.generated_url:
        generated_file = engine.download_video(args.generated_url, "downloaded_generated.mp4", log=print)
    if not generated_file:
        raise ValueError("Provide --generated <file> or --generated-url <link>.")

    engine.generate_composed_video(
        input_path=input_file,
        generated_path=generated_file,
        output_path=args.output,
        layout=args.layout,
        input_scale=args.input_scale,
        gen_ratio=args.gen_ratio,
        effect=args.effect,
        polish=not args.no_polish,
        grain=args.grain,
        out_width=args.out_width,
        pip_position=args.position,
        effect_strength=args.strength,
        music_path=args.music,
        progress=lambda p: print(f"\rProgress: {p*100:5.1f}%", end="", flush=True),
        log=print,
    )
    print("\nDone. Review the rights/license before uploading to YouTube, Facebook, etc.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Error: {error}")
