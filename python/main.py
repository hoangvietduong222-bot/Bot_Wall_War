"""WallWar desktop client. Supply WALLWAR_TOKEN via the environment."""
import argparse
import os

SERVER = "https://procon-server.2nghin0tram16.workers.dev"


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default=SERVER)
    ap.add_argument("--token", default=os.getenv("WALLWAR_TOKEN"),
                    help="Ghi đè WALLWAR_TOKEN (ưu tiên dùng biến môi trường)")
    ap.add_argument("--bot", choices=("v3", "v5", "v5.1", "v6", "v6.1", "v7", "v7.1", "v8", "v8.1", "v9", "v10", "v10.1", "v11", "v12", "v13"), default="v10")
    ap.add_argument("--match", type=int, help="Chỉ chơi ván có id này")
    args = ap.parse_args(argv)
    if not args.token or not args.token.strip():
        ap.error("Thiếu WALLWAR_TOKEN hoặc --token")
    if not args.token.isascii() or any(c.isspace() or not c.isprintable() for c in args.token):
        ap.error("Token không hợp lệ")
    return args


def main():
    args = parse_args()
    import tkinter as tk
    from api import Api
    from gui import App
    from runner import Bot

    bot = Bot(Api(args.server, args.token), args.match, version=args.bot)
    root = tk.Tk()
    App(root, bot)
    bot.start()
    root.mainloop()


if __name__ == "__main__":
    main()
