"""Standalone Tk image viewer used as an ordinary monitoring target."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

from ui_style import ui_size


class Viewer:
    def __init__(self, root, *, compact=False):
        self.root = root
        root.winfo_toplevel().title("이미지 뷰어 · 무결성 시연" if compact else "이미지 뷰어")
        self.original = self.preview = None
        self.name = ""
        self.automatic = os.environ.get("MEMWATCH_PRACTICE") == "1"
        self.tools = []
        px = ui_size(root)

        bar = tk.Frame(root, bg="white", padx=px(8), pady=px(10))
        bar.pack(fill="x")
        for label, action in (
            ("열기", self.open_file),
            ("예제" if compact else "예제 열기", self.example),
            ("원본", lambda: self.display(1)),
            ("확대" if compact else "2배 확대", lambda: self.display(2)),
            ("축소" if compact else "절반 크기", lambda: self.display(0.5)),
            ("닫기", self.clear),
        ):
            item = tk.Button(
                bar, text=label, command=action, bd=0, highlightthickness=0,
                font=("Sans", -px(13), "bold"), bg="#eef3ff", fg="#3859ed",
                activebackground="#cfdbff", disabledforeground="#7587a6",
                pady=px(8), padx=px(5),
            )
            item.pack(side="left", fill="x", expand=True, padx=px(2))
            self.tools.append(item)
        self.canvas = tk.Canvas(
            root, width=px(390 if compact else 640), height=px(365 if compact else 400),
            bg="#202b43", highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.center)
        footer = tk.Frame(root, bg="white", padx=px(10), pady=px(8))
        footer.pack(fill="x")
        self.mode = tk.Label(footer, font=("Sans", -px(13), "bold"), bg="white", fg="#3859ed")
        self.mode.pack(side="left", padx=px(5))
        self.status = tk.Label(footer, width=1, anchor="w", fg="#53647c", bg="white",
                               font=("Sans", -px(13)))
        self.status.pack(side="left", fill="x", expand=True)
        self.clear()

    def center(self, event):
        self.canvas.coords("image", event.width // 2, event.height // 2)

    def unlock(self):
        self.automatic = False
        if self.original is None:
            self.clear()
        else:
            self.update_tools()

    def update_tools(self):
        self.mode.configure(text="자동 측정 중" if self.automatic else "이미지 뷰어")
        for index, item in enumerate(self.tools):
            available = not self.automatic and (index < 2 or self.original is not None)
            item.configure(state="normal" if available else "disabled")

    def example(self):
        width, height = 320, 200
        rgb = bytes(
            value
            for y in range(height)
            for x in range(width)
            for value in (x * 255 // width, y * 255 // height, 140)
        )
        self.original = tk.PhotoImage(
            data=f"P6\n{width} {height}\n255\n".encode() + rgb, format="PPM"
        )
        self.name = "색상 그라데이션"
        self.display(1)

    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("이미지", "*.png *.gif *.ppm *.pgm")]
        )
        if not path:
            return
        try:
            image = tk.PhotoImage(file=path)
        except tk.TclError as exc:
            messagebox.showerror("이미지 열기 실패", str(exc))
            return
        self.original, self.name = image, Path(path).name
        self.display(1)

    def display(self, scale):
        if self.original is None:
            return
        if scale == 1:
            self.preview = self.original
        elif scale == 2:
            self.preview = self.original.zoom(2)
        else:
            self.preview = self.original.subsample(2)
        self.canvas.delete("all")
        self.canvas.create_image(self.canvas.winfo_width() // 2, self.canvas.winfo_height() // 2,
                                 image=self.preview, tags="image")
        self.update_tools()
        self.status.configure(
            text=f"{self.name} · {self.preview.width()} × {self.preview.height()} · {scale:.0%}"
        )

    def clear(self):
        self.canvas.delete("all")
        self.original = self.preview = None
        self.update_tools()
        self.status.configure(text="예제 동작 대기 중" if self.automatic else "이미지를 열거나 예제를 선택하세요.")


def run(extra=None):
    root = tk.Tk()
    from practice import attach

    host = root
    if extra:
        px = ui_size(root)
        root.configure(bg="#f1f4fb")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        host = tk.Frame(root)
        host.grid(row=0, column=0, sticky="nsew", padx=px(10), pady=px(14))
    viewer = Viewer(host, compact=bool(extra))
    unlock_extra = extra(root) if extra else None

    def unlock():
        viewer.unlock()
        if unlock_extra:
            unlock_extra()

    def review():
        viewer.mode.configure(text="측정 완료 · 저장 대기")
        if unlock_extra:
            root.event_generate("<<Review>>")


    attach(root, [
        ("예제 열기", viewer.example),
        ("이미지 확대", lambda: viewer.display(2)),
        ("이미지 축소", lambda: viewer.display(0.5)),
        ("원본 보기", lambda: viewer.display(1)),
        ("이미지 확대", lambda: viewer.display(2)),
        ("이미지 닫기", viewer.clear),
    ], unlock, review)
    root.update_idletasks()
    x = max(0, (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2)
    y = max(30, (root.winfo_screenheight() - root.winfo_reqheight()) // 2)
    root.geometry(f"+{x}+{y}")
    descriptor = os.environ.pop("MEMWATCH_READY_FD", None)
    if descriptor is not None:
        with os.fdopen(int(descriptor), "wb") as pipe:
            pipe.write(b"1")
    root.mainloop()


if __name__ == "__main__":
    run()
