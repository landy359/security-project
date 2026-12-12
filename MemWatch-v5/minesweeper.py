"""6×6 지뢰찾기. 감시 서버와 독립적으로 실행할 수도 있다."""

import os
import random
import tkinter as tk


class Board:
    size, count = 6, 6

    def __init__(self):
        self.cells = [(r, c) for r in range(self.size) for c in range(self.size)]
        self.mines = None
        self.opened, self.flagged = set(), set()
        self.result = None

    def neighbors(self, cell):
        r, c = cell
        return [
            (i, j)
            for i in range(max(0, r - 1), min(self.size, r + 2))
            for j in range(max(0, c - 1), min(self.size, c + 2))
            if (i, j) != cell
        ]

    def number(self, cell):
        return len(set(self.neighbors(cell)) & self.mines)

    def flag(self, cell):
        if self.result or cell in self.opened:
            return
        if cell in self.flagged:
            self.flagged.remove(cell)
        elif len(self.flagged) < self.count:
            self.flagged.add(cell)

    def open(self, cell):
        if self.result or cell in self.flagged or cell in self.opened:
            return
        if self.mines is None:
            self.mines = set(random.sample([p for p in self.cells if p != cell], self.count))
        if cell in self.mines:
            self.result = "패배"
            return
        pending = [cell]
        while pending:
            p = pending.pop()
            if p in self.opened or p in self.flagged:
                continue
            self.opened.add(p)
            if self.number(p) == 0:
                pending.extend(self.neighbors(p))
        if len(self.opened) == len(self.cells) - self.count:
            self.result = "승리"


BLUE = "#3859ed"
INK = "#17223b"
MUTED = "#53647c"


def ui_size(root):
    # Webtop can expose a high-DPI display even when the browser occupies half a screen.
    scale = min(1.8, root.winfo_screenwidth() / 740, root.winfo_screenheight() / 580)
    return lambda n: max(1, round(n * scale))


class GameWindow:
    def __init__(self, root):
        self.root = root
        self.automatic = os.environ.get("MEMWATCH_PRACTICE") == "1"
        self.last_cell = None
        self.activity = "준비 중"
        root.title("지뢰찾기 · 6 × 6")
        root.configure(bg="#f1f4fb")
        px = ui_size(root)
        wrapper = tk.Frame(root, bg="white", padx=px(16), pady=px(14))
        wrapper.grid(row=0, column=0, padx=px(14), pady=px(14), sticky="ns")
        title = tk.Frame(wrapper, bg="white")
        title.pack(fill="x")
        tk.Label(title, text="지뢰찾기", font=("Sans", -px(20), "bold"),
                 bg="white", fg=INK).pack(side="left")
        self.status = tk.Label(title, font=("Sans", -px(14), "bold"),
                               bg="white", fg=BLUE)
        self.status.pack(side="right")
        self.hint = tk.Label(wrapper, font=("Sans", -px(13)), bg="white",
                             fg=MUTED, anchor="w")
        self.hint.pack(fill="x", pady=(px(4), px(9)))
        field = tk.Frame(wrapper, bg="white")
        field.pack()
        self.board = Board()
        self.buttons = {}
        for i in range(self.board.size):
            field.columnconfigure(i, minsize=px(54))
            field.rowconfigure(i, minsize=px(54))
        for p in self.board.cells:
            button = tk.Button(
                field, width=1, height=1, bd=0, relief="flat",
                font=("Sans", -px(18), "bold"), highlightthickness=px(1),
                highlightcolor=BLUE, activebackground="#bacdff",
                state="disabled" if self.automatic else "normal",
                command=lambda p=p: self.click(p),
            )
            button.grid(row=p[0], column=p[1], padx=px(1), pady=px(1), sticky="nsew")
            button.bind("<Button-3>", lambda ev, p=p: self.flag_click(p))
            button.bind("<Control-Button-1>", lambda ev, p=p: self.flag_click(p))
            self.buttons[p] = button
        footer = tk.Frame(wrapper, bg="white")
        footer.pack(fill="x", pady=(px(10), 0))
        tk.Label(footer, text=f"PID {os.getpid()}", fg=MUTED, bg="white",
                 font=("Sans", -px(12))).pack(side="left")
        self.reset = tk.Button(
            footer, text="새 게임", command=self.new,
            font=("Sans", -px(13), "bold"), bg=BLUE, fg="white",
            bd=0, highlightthickness=0, padx=px(15), pady=px(7),
            disabledforeground="#ccd6ff", activebackground="#2441c7",
            activeforeground="white", state="disabled" if self.automatic else "normal",
        )
        self.reset.pack(side="right")
        self.render()

    def unlock(self):
        self.automatic = False
        self.last_cell = None
        self.reset.configure(state="normal")
        for button in self.buttons.values():
            button.configure(state="normal")
        self.render()

    def new(self):
        self.board = Board()
        self.last_cell = None
        self.activity = "새 게임"
        self.render()

    def flag_click(self, p):
        # Mouse bindings run even on a disabled Tk button.
        if self.automatic:
            return "break"
        return self.click(p, flag=True)

    def click(self, p, flag=False):
        self.last_cell = p
        if flag:
            self.board.flag(p)
            self.activity = "깃발 표시" if p in self.board.flagged else "깃발 해제"
        else:
            self.board.open(p)
            self.activity = "칸 열기"
        self.render()
        return "break"

    def render(self):
        board = self.board
        self.status.configure(text=f"{board.result or '6 × 6'}   ·   남은 깃발 {board.count-len(board.flagged)}")
        hint = "왼쪽 클릭으로 열기   ·   오른쪽 클릭으로 깃발"
        if self.automatic:
            hint = f"자동 플레이 중   ·   {self.activity}"
        elif board.result:
            hint = f"{board.result}   ·   새 게임으로 다시 시작하세요."
        self.hint.configure(text=hint, fg=BLUE if self.automatic else MUTED)
        for p, button in self.buttons.items():
            value, bg, fg = "", "#e3eafd", INK
            if board.result and p in board.mines:
                value, bg, fg = "●", "#fee1e2", "#bc3445"
            elif p in board.flagged:
                value, bg, fg = "⚑", "#fff0cf", "#985108"
            elif p in board.opened:
                value, bg, fg = str(board.number(p) or ""), "#f7f9fe", "#2951c6"
            selected = self.automatic and p == self.last_cell
            button.configure(text=value, foreground=fg, disabledforeground=fg,
                             background="#cbd9ff" if selected else bg,
                             highlightbackground=BLUE if selected else "#d4def5")


def run(extra=None):
    root = tk.Tk()
    from practice import attach

    game = GameWindow(root)
    unlock_extra = extra(root) if extra else None

    def unlock():
        game.unlock()
        if unlock_extra:
            unlock_extra()

    def open_safe():
        board = game.board
        if board.result:
            game.new()
            board = game.board
        cell = next(p for p in board.cells if p not in board.opened
                    and p not in board.flagged and p not in (board.mines or set()))
        game.click(cell)

    steps = [
        ("깃발 표시", lambda: game.click((0, 0), flag=True)),
        ("깃발 해제", lambda: game.click((0, 0), flag=True)),
        ("첫 칸 열기", open_safe),
        ("주변 칸 열기", open_safe),
        ("다음 칸 열기", open_safe),
        ("새 게임", game.new),
    ]
    def review():
        game.hint.configure(text="측정 완료 · 대시보드에서 결과를 확인하세요", fg=BLUE)
        if unlock_extra:
            root.event_generate("<<Review>>")

    attach(root, steps, unlock, review)
    root.update_idletasks()
    x = max(0, (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2)
    y = max(30, (root.winfo_screenheight() - root.winfo_reqheight()) // 2)
    root.geometry(f"+{x}+{y}")
    fd = os.environ.pop("MEMWATCH_READY_FD", None)
    if fd is not None:
        with os.fdopen(int(fd), "wb") as ready:
            ready.write(b"1")
    root.mainloop()


if __name__ == "__main__":
    run()
