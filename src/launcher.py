"""Open the local app, reusing an existing server when possible."""
import json
import os
import threading
import webbrowser
from urllib.request import urlopen

from .webapp import main


def launch():
    host = os.environ.get("LEGAL_REVIEW_HOST", "127.0.0.1")
    port = int(os.environ.get("LEGAL_REVIEW_PORT", "8000"))
    url = f"http://{host}:{port}"
    try:
        with urlopen(url + "/api/status", timeout=2) as response:
            json.loads(response.read())
        print("Ứng dụng đang chạy: " + url)
        webbrowser.open(url)
        return
    except Exception:
        pass
    print("Đang mở " + url + " — giữ cửa sổ này để ứng dụng tiếp tục chạy.")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        main()
    except KeyboardInterrupt:
        print("\nĐã dừng ứng dụng.")


if __name__ == "__main__":
    launch()

