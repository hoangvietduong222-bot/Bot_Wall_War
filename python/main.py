"""Bot WallWar - template Python. Chạy: python main.py --token TOKEN_CUA_DOI

Không cần sửa file này (trừ khi muốn điền sẵn TOKEN/SERVER). Chiến thuật viết trong strategy.py.
"""
import argparse
import tkinter as tk

from api import Api
from gui import App
from runner import Bot

SERVER = "https://procon-server.2nghin0tram16.workers.dev"
TOKEN = "team_SBdFm3jnXEUooOHaPbROLtpm9qgMBnZyqA-A0c5uFAY"  # dán token của đội vào đây, hoặc chạy với --token


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default=SERVER)
    ap.add_argument("--token", default=TOKEN)
    ap.add_argument("--match", type=int, default=None, help="chỉ chơi ván có id này")
    a = ap.parse_args()
    if not a.token:
        ap.error("thiếu token: sửa TOKEN trong main.py hoặc chạy với --token")
    bot = Bot(Api(a.server, a.token), a.match)
    bot.start()
    root = tk.Tk()
    App(root, bot)
    root.mainloop()


if __name__ == "__main__":
    main()
