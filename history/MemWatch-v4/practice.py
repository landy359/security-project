"""Fixed local practice actions for the built-in Tk apps only."""
import os
import sys
import tkinter as tk


def attach(root, steps, unlock=lambda: None):
    if os.environ.pop("MEMWATCH_PRACTICE", "") != "1":
        return
    # Linux Tk can listen to the parent's pipe without another UI thread.
    # Only one step is outstanding. Acknowledge after the widgets have updated.
    index = 0

    def receive(stream, mask):
        nonlocal index
        command = stream.buffer.read(1)
        if command == b"D":
            root.tk.deletefilehandler(stream)
            unlock()
            return
        if command != b"S":
            root.destroy()
            return
        label, callback = steps[index % len(steps)]
        callback()
        root.update_idletasks()
        index += 1
        print(label, flush=True)

    root.tk.createfilehandler(sys.stdin, tk.READABLE, receive)
