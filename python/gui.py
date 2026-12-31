"""Không cần sửa file này: giao diện tkinter vẽ sân."""

import tkinter as tk
from tkinter import ttk

from model import CASTLE, POND, scores

MINE, OPP = "#1f6feb", "#d1242f"


class App:
    def __init__(self, root, bot):
        self.root, self.bot = root, bot
        root.title("Bot WallWar - Python")
        root.geometry("760x820")
        top = ttk.Frame(root)
        top.pack(fill="x", padx=8, pady=6)
        self.combo = ttk.Combobox(top, state="readonly", width=40)
        self.combo.pack(side="left")
        self.info = ttk.Label(top)
        self.info.pack(side="left", padx=10)
        self.cv = tk.Canvas(root, bg="white", highlightthickness=0)
        self.cv.pack(fill="both", expand=True, padx=8)
        self.status = ttk.Label(root, anchor="w")
        self.status.pack(fill="x", padx=8, pady=4)
        self.tick()

    def tick(self):
        games = list(self.bot.games.values())
        names = [f"Ván #{g['info']['id']} vs {g['info'].get('opponent', '')}"
                 f"{' (đi trước)' if g['info']['first'] else ''}" for g in games]
        if list(self.combo["values"]) != names:
            self.combo["values"] = names
        if names and self.combo.current() < 0:
            self.combo.current(0)
        i = self.combo.current()
        if 0 <= i < len(games):
            self.draw(games[i])
        self.status["text"] = self.bot.msg
        self.root.after(300, self.tick)

    def draw(self, g):
        info, b, cv = g["info"], g["board"], self.cv
        me, opp = scores(info, b)
        self.info["text"] = f"Lượt {g['turn']}/{info['turns']} · {g['status']} · Điểm {me} - {opp} · {g['log']}"
        cv.delete("all")
        w, h = b["width"], b["height"]
        size = max(4, min(cv.winfo_width() / w, cv.winfo_height() / h))
        for y in range(h):
            for x in range(w):
                x0, y0 = x * size, y * size
                t = b["territories"][y][x] if b.get("territories") else 0
                fill = {0: "white", 1: "#cfe0fb", 2: "#f8d0d3", 3: "#e3d3f5"}[t]
                if b["structures"][y][x] == POND:
                    fill = "#8ec5d6"
                cv.create_rectangle(x0, y0, x0 + size, y0 + size, fill=fill, outline="#bbb")
                wall = b["walls"][y][x] if b.get("walls") else 0
                if wall:
                    p = size * 0.12
                    cv.create_rectangle(x0 + p, y0 + p, x0 + size - p, y0 + size - p, fill=MINE if wall == 1 else OPP, outline="")
                if b["structures"][y][x] == CASTLE:
                    cv.create_text(x0 + size / 2, y0 + size / 2, text="♜", fill="#b8860b", font=("Segoe UI Symbol", int(size * 0.55)))
                m = b["masons"][y][x]
                if m:
                    p = size * 0.18
                    cv.create_oval(x0 + p, y0 + p, x0 + size - p, y0 + size - p, fill=MINE if m > 0 else OPP, outline="white", width=2)
                    cv.create_text(x0 + size / 2, y0 + size / 2, text=str(abs(m)), fill="white", font=("Segoe UI", int(size * 0.3), "bold"))
