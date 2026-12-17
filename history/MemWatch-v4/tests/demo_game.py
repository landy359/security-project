"""Optional validation game. Controls only its own allocation and packaged plugins."""

import ctypes
import mmap
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from minesweeper import run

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
    box = tk.Toplevel(root)
    box.title("기능 검증 · 지뢰찾기")
    panel = ttk.Frame(box, padding=14)
    panel.grid()
    plugin, memory = Plugin(), Workload()
    status = ttk.Label(panel)
    status.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

    def show():
        code_state = "정상" if plugin.version == 1 else "변조 상태"
        status.configure(
            text=f"추가 RSS 부하 {len(memory.blocks)/4:g} MiB / 64 MiB   ·   코드 {code_state}"
        )

    def change(count):
        memory.add(count) if count else memory.reset()
        show()

    def switch(version):
        plugin.select(version)
        show()

    for i, count in enumerate((1, 4, 8, 16, 32)):
        ttk.Button(panel, text=f"+{count / 4:g} MiB", command=lambda n=count: change(n)).grid(
            row=1 + i // 3, column=i % 3, sticky="ew", padx=2, pady=2
        )
    ttk.Button(panel, text="메모리 해제", command=lambda: change(0)).grid(
        row=2, column=2, sticky="ew", padx=2, pady=2
    )
    ttk.Button(panel, text="코드 변조", command=lambda: switch(2)).grid(
        row=3, column=0, sticky="ew", padx=2, pady=(8, 2)
    )
    ttk.Button(panel, text="복원", command=lambda: switch(1)).grid(
        row=3, column=1, sticky="ew", padx=2, pady=(8, 2)
    )
    buttons = [w for w in panel.winfo_children() if isinstance(w, ttk.Button)]

    def unlock():
        for button in buttons:
            button.state(["!disabled"])
        show()

    if os.environ.get("MEMWATCH_PRACTICE") == "1":
        for button in buttons:
            button.state(["disabled"])
        status.configure(text="자동 측정 중 · 기준 저장 후 사용할 수 있어요")
    else:
        show()
    return unlock


if __name__ == "__main__":
    run(controls)
