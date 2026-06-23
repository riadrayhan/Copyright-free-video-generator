"""Desktop GUI for the AI Video Blender (packaged as a Windows .exe).

Combines TWO videos into ONE professional, silent output, stacked top/bottom:
  - Top  ~60%: generated / link video, with cinematic effect
  - Bottom ~40%: your input video

Background audio/music is removed automatically (OpenCV writes video only).
"""

import os
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import video_engine as engine

VIDEO_TYPES = [("Video files", "*.mp4 *.mov *.mkv *.avi *.webm"), ("All files", "*.*")]

# (label, value) options shown as rows of radio buttons.
EFFECTS = [("Cinematic (fast, pro look)", "cinematic"), ("None", "none")]
QUALITY = [("Fast 480p", 854), ("HD 720p", 1280), ("Full HD 1080p", 1920)]
STRENGTH = [("Low", 0.7), ("Medium", 1.0), ("High", 1.5), ("Very high", 2.2)]


class VideoBlenderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AI Video Blender - Pro")
        self.geometry("740x840")
        self.resizable(False, False)
        try:
            self.iconbitmap(engine.resource_path("app.ico"))
        except Exception:
            pass

        self.input_path = tk.StringVar()
        self.input_url = tk.StringVar()
        self.gen_path = tk.StringVar()
        self.gen_url = tk.StringVar()
        self.music_path = tk.StringVar()
        self.output_path = tk.StringVar(
            value=os.path.join(engine.app_dir(), "final_blended_video.mp4")
        )
        self.top_pct = tk.IntVar(value=60)
        self.effect = tk.StringVar(value="cinematic")
        self.quality = tk.IntVar(value=1280)
        self.strength = tk.DoubleVar(value=1.5)
        self.polish = tk.BooleanVar(value=True)
        self.grain = tk.BooleanVar(value=False)
        self.confirm_rights = tk.BooleanVar(value=False)

        self._worker = None
        self._cancel = False
        self._build_ui()

    # ---------- UI ----------
    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}

        tk.Label(self, text="AI Video Blender - Pro", font=("Segoe UI", 16, "bold")).pack(
            anchor="w", padx=12, pady=(12, 0)
        )
        tk.Label(
            self,
            text="One video, stacked: top ~60% your video + bottom ~40% generated/link (with effect). Both fill the screen.",
            fg="#555",
        ).pack(anchor="w", padx=12)

        # Top video (60%) = your input, fills the panel (no black space)
        box1 = tk.LabelFrame(self, text="1) Top video ~60%  (your input video)")
        box1.pack(fill="x", **pad)
        self._file_row(box1, self.input_path)
        self._url_row(box1, self.input_url)

        # Bottom video (40%) = generated / link, with effect
        box2 = tk.LabelFrame(self, text="2) Bottom video ~40%  (generated / link, with effect)")
        box2.pack(fill="x", **pad)
        self._file_row(box2, self.gen_path)
        self._url_row(box2, self.gen_url)

        # Optional background music (mp3/wav/m4a...)
        boxm = tk.LabelFrame(self, text="3) Background music (optional - mp3/wav/m4a/aac...)")
        boxm.pack(fill="x", **pad)
        mrow = tk.Frame(boxm)
        mrow.pack(fill="x", padx=8, pady=6)
        tk.Entry(mrow, textvariable=self.music_path).pack(side="left", fill="x", expand=True)
        tk.Button(mrow, text="Browse", command=self._pick_music).pack(side="left", padx=6)
        tk.Button(mrow, text="Clear", command=lambda: self.music_path.set("")).pack(side="left")

        # Settings (all options shown as rows)
        box3 = tk.LabelFrame(self, text="4) Style & quality")
        box3.pack(fill="x", **pad)
        self._radio_row(box3, "Effect", self.effect, EFFECTS)
        self._radio_row(box3, "Quality", self.quality, QUALITY)
        self._radio_row(box3, "Effect strength", self.strength, STRENGTH)

        srow = tk.Frame(box3)
        srow.pack(fill="x", padx=8, pady=6)
        tk.Label(srow, text="Top video size %", width=14, anchor="w").pack(side="left")
        tk.Scale(srow, from_=40, to=75, orient="horizontal", variable=self.top_pct, length=240).pack(
            side="left", padx=6
        )
        tk.Checkbutton(srow, text="Pro polish", variable=self.polish).pack(side="left", padx=8)
        tk.Checkbutton(srow, text="Film grain", variable=self.grain).pack(side="left")

        orow = tk.Frame(box3)
        orow.pack(fill="x", padx=8, pady=6)
        tk.Label(orow, text="Output:").pack(side="left")
        tk.Entry(orow, textvariable=self.output_path).pack(side="left", fill="x", expand=True, padx=6)
        tk.Button(orow, text="Save as", command=self._pick_output).pack(side="left")

        tk.Checkbutton(
            self,
            text="I confirm I have the rights/permission/license to use these videos and upload the result.",
            variable=self.confirm_rights,
            wraplength=680,
            justify="left",
        ).pack(anchor="w", padx=12, pady=(2, 4))

        actions = tk.Frame(self)
        actions.pack(fill="x", padx=12, pady=4)
        self.generate_btn = tk.Button(
            actions, text="Generate Video", command=self._on_generate,
            bg="#2d7d46", fg="white", font=("Segoe UI", 11, "bold"),
        )
        self.generate_btn.pack(side="left")
        self.cancel_btn = tk.Button(actions, text="Cancel", command=self._on_cancel, state="disabled")
        self.cancel_btn.pack(side="left", padx=8)

        self.progress = ttk.Progressbar(self, maximum=1.0)
        self.progress.pack(fill="x", padx=12, pady=6)

        self.log_box = tk.Text(self, height=8, state="disabled", bg="#111", fg="#ddd")
        self.log_box.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _file_row(self, parent, var):
        row = tk.Frame(parent)
        row.pack(fill="x", padx=8, pady=(6, 2))
        tk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
        tk.Button(row, text="Browse", command=lambda: self._pick_file(var)).pack(side="left", padx=6)

    def _url_row(self, parent, var):
        row = tk.Frame(parent)
        row.pack(fill="x", padx=8, pady=(0, 8))
        tk.Label(row, text="or link:").pack(side="left")
        tk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=6)

    def _radio_row(self, parent, label, var, options):
        row = tk.Frame(parent)
        row.pack(fill="x", padx=8, pady=4)
        tk.Label(row, text=label, width=14, anchor="w").pack(side="left")
        for text, val in options:
            tk.Radiobutton(row, text=text, variable=var, value=val).pack(side="left", padx=4)

    # ---------- helpers ----------
    def _pick_file(self, var):
        path = filedialog.askopenfilename(filetypes=VIDEO_TYPES)
        if path:
            var.set(path)

    def _pick_output(self):
        path = filedialog.asksaveasfilename(defaultextension=".mp4", filetypes=[("MP4 video", "*.mp4")])
        if path:
            self.output_path.set(path)

    def _pick_music(self):
        path = filedialog.askopenfilename(
            filetypes=[("Audio", "*.mp3 *.wav *.m4a *.aac *.ogg *.flac"), ("All files", "*.*")]
        )
        if path:
            self.music_path.set(path)

    def _log(self, msg):
        def append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", msg + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

        self.after(0, append)

    def _set_progress(self, value):
        self.after(0, lambda: self.progress.configure(value=value))

    # ---------- actions ----------
    def _on_generate(self):
        if self._worker and self._worker.is_alive():
            return
        if not self.confirm_rights.get():
            messagebox.showwarning("Confirm rights", "Please confirm you have the rights to use these videos.")
            return
        if not self.input_path.get() and not self.input_url.get():
            messagebox.showwarning("Missing input", "Choose your top (input) video file or enter a link.")
            return
        if not self.gen_path.get() and not self.gen_url.get():
            messagebox.showwarning("Missing input", "Choose the bottom (generated/link) video file or enter a link.")
            return

        self._cancel = False
        self.generate_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self._set_progress(0)
        self._worker = threading.Thread(target=self._run_pipeline, daemon=True)
        self._worker.start()

    def _on_cancel(self):
        self._cancel = True
        self._log("Cancelling...")

    def _resolve_source(self, file_var, url_var, dl_name):
        path = file_var.get().strip()
        if path:
            return path
        url = url_var.get().strip()
        if url:
            return engine.download_video(url, os.path.join(engine.app_dir(), dl_name), log=self._log)
        raise ValueError("No file or link provided.")

    def _run_pipeline(self):
        try:
            gen_file = self._resolve_source(self.gen_path, self.gen_url, "downloaded_generated.mp4")
            input_file = self._resolve_source(self.input_path, self.input_url, "downloaded_input.mp4")

            engine.generate_composed_video(
                input_path=input_file,
                generated_path=gen_file,
                output_path=self.output_path.get().strip(),
                layout="stack",
                gen_ratio=self.top_pct.get() / 100.0,
                effect=self.effect.get(),
                polish=self.polish.get(),
                grain=self.grain.get(),
                out_width=self.quality.get(),
                effect_strength=self.strength.get(),
                music_path=self.music_path.get().strip() or None,
                progress=self._set_progress,
                log=self._log,
                should_cancel=lambda: self._cancel,
            )
            self._log("All done. Review rights/license before uploading.")
            self.after(0, lambda: messagebox.showinfo("Finished", f"Saved:\n{self.output_path.get()}"))
        except Exception as error:
            self._log("ERROR: " + str(error))
            self._log(traceback.format_exc())
            self.after(0, lambda: messagebox.showerror("Error", str(error)))
        finally:
            self.after(0, lambda: self.generate_btn.configure(state="normal"))
            self.after(0, lambda: self.cancel_btn.configure(state="disabled"))


def main():
    VideoBlenderApp().mainloop()


if __name__ == "__main__":
    main()
