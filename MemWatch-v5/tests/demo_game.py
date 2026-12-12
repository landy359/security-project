"""Optional validation game. Controls only its own allocation and packaged plugins."""

import ctypes
import mmap
import os
from pathlib import Path
import tkinter as tk

from minesweeper import BLUE, INK, MUTED, run, ui_size

BUILD = Path(__file__).resolve().parent / "build"


class Plugin:
    def __init__(self):
        self.loader = ctypes.CDLL(None)
        self.loader.dlopen.argtypes = [ctypes.c_char_p, ctypes.c_int]
        self.loader.dlopen.restype = ctypes.c_void_p
        self.loader.dlclose.argtypes = [ctypes.c_void_p]
        self.loader.dlclose.restype = ctypes.c_int
        self.handle = None
        self.version = None
        self.select(1)

    def select(self, version):
        if version not in (1, 2):
            raise ValueError("정의되지 않은 시연 버전")
        if self.version == version:
            return
        path = BUILD / f"v{version}" / "libboard.so"
        handle = self.loader.dlopen(os.fsencode(path), os.RTLD_NOW | os.RTLD_LOCAL)
        if not handle:
            raise OSError(
                "시연 모듈을 열 수 없습니다. python3 -m tests.build_demo 를 먼저 실행하세요."
            )
        if self.handle and self.loader.dlclose(self.handle) != 0:
            self.loader.dlclose(handle)
            raise OSError("기존 모듈을 해제하지 못했습니다.")
        self.handle, self.version = handle, version


class Workload:
    step = 256 * 1024
    max_blocks = 256

    def __init__(self):
        self.blocks = []

    def add(self, count):
        for _ in range(min(count, self.max_blocks - len(self.blocks))):
            block = mmap.mmap(
                -1,
                self.step,
                flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS,
                prot=mmap.PROT_READ | mmap.PROT_WRITE,
            )
            for p in range(0, self.step, mmap.PAGESIZE):
                block[p] = 1
            self.blocks.append(block)

    def reset(self):
        while self.blocks:
            self.blocks.pop().close()


def controls(root):
    """Keep the demo controls beside the game so recovery is always available."""
    px = ui_size(root)
    panel = tk.Frame(root, bg="white", padx=px(16), pady=px(14))
    panel.grid(row=0, column=1, sticky="ns", pady=px(14), padx=(0, px(14)))
    plugin, memory = Plugin(), Workload()
    automatic = os.environ.get("MEMWATCH_PRACTICE") == "1"
    locked = automatic or os.environ.get("MEMWATCH_CONTROLS_LOCKED") == "1"

    def label(text, size=13, color=MUTED, bold=False, gap=0):
        font = ("Sans", -px(size), "bold" if bold else "normal")
        item = tk.Label(panel, text=text, font=font, bg="white", fg=color,
                        anchor="w", justify="left")
        item.pack(fill="x", pady=(px(gap) if gap else 0, 0))
        return item

    def button(parent, title, action):
        return tk.Button(
            parent, text=title, command=action, bg="#eaf0ff", fg=BLUE,
            font=("Sans", -px(13), "bold"), disabledforeground="#8a9ab6",
            activebackground="#ccdaff", activeforeground=BLUE,
            bd=0, highlightthickness=0, padx=px(5), pady=px(10),
        )

    label("시연 도구", 20, INK, True)
    hint = label("", 13, gap=4)
    label("메모리 추가", 15, INK, True, gap=18)
    usage = label("", 14, BLUE, True, gap=4)
    grid = tk.Frame(panel, bg="white")
    grid.pack(fill="x", pady=(px(9), px(12)))
    for col in range(3):
        grid.columnconfigure(col, minsize=px(88), weight=1, uniform="sizes")
    loads = []
    for i, count in enumerate((1, 4, 8, 16, 32)):
        item = button(grid, f"+{count / 4:g} MiB", lambda n=count: change(n))
        item.grid(row=i // 3, column=i % 3, sticky="ew", padx=px(2), pady=px(2))
        loads.append(item)
    release = button(grid, "메모리 해제", lambda: change(0))
    release.grid(row=1, column=2, sticky="ew", padx=px(2), pady=px(2))
    tk.Frame(panel, height=1, bg="#dfe6f3").pack(fill="x")
    code = label("", 15, INK, True, gap=16)
    actions = tk.Frame(panel, bg="white")
    actions.pack(fill="x", pady=px(9))
    alter = button(actions, "코드 변조", lambda: switch(2))
    restore = button(actions, "복원", lambda: switch(1))
    for item in (alter, restore):
        item.pack(side="left", expand=True, fill="x", padx=px(2))
    note = label("", 13, gap=4)

    def show():
        changed = plugin.version == 2
        blocks = len(memory.blocks)
        usage.configure(text=f"추가한 용량  {blocks/4:g} / 64 MiB")
        code.configure(text="시연 코드  ·  변조됨" if changed else "시연 코드  ·  정상",
                       fg="#bb3042" if changed else "#087654")
        for item in loads:
            item.configure(state="disabled" if locked or blocks >= memory.max_blocks else "normal")
        release.configure(state="disabled" if locked or not blocks else "normal")
        alter.configure(state="disabled" if locked or changed else "normal")
        restore.configure(state="disabled" if locked or not changed else "normal",
                          bg=BLUE if changed else "#eaf0ff", fg="white" if changed else BLUE)
        if locked:
            hint.configure(text="자동 측정 · 도구 잠김" if automatic else "직접 플레이 · 도구 잠김")
            note.configure(text="대시보드에서 정상 기준을\n저장하면 사용할 수 있어요.")
        elif changed:
            hint.configure(text="시연 모듈이 변경됐어요.")
            note.configure(text="동결되면 대시보드에서 강제 재개 후\n10초 안에 복원을 누르세요.")
        else:
            hint.configure(text="감시 중에 사용하세요.")
            note.configure(text="메모리와 코드를 하나씩 바꾸고\n대시보드에서 결과를 확인하세요.")

    def change(count):
        if count:
            memory.add(count)
        else:
            memory.reset()
        show()

    def switch(version):
        plugin.select(version)
        show()

    def unlock():
        nonlocal locked
        locked = False
        show()

    root.bind("<<Review>>", lambda _: hint.configure(text="저장 대기 · 도구 잠김"))
    show()
    return unlock


if __name__ == "__main__":
    run(controls)
