"""Run inside an isolated claims container alongside the capped Ollama service."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from threading import Event
import time

import requests
from PIL import Image, ImageDraw
from app.llm import ask_llm
from app.ocr import recognize


def main():
    image = Image.new("RGB", (4000, 5000), "white")
    draw = ImageDraw.Draw(image)
    for y in range(100, 4800, 180):
        draw.text((100, y), "Synthetic invoice room charges 1200", fill="black")
    started = Event()
    stop = Event()

    def ocr():
        pages = 0
        while not stop.is_set() or pages == 0:
            started.set()
            if not recognize(image).strip():
                raise RuntimeError("OCR produced no text")
            pages += 1
        return pages

    with ThreadPoolExecutor(1) as pool:
        job = pool.submit(ocr)
        started.wait()
        try:
            reply = ask_llm("4.1 Room rent limit. 6.1 Co-payment. Which clause covers room rent?",
                            "Select the clause about room rent.", clause_ids=["4.1", "6.1"])
            print("Cold inference response:", repr(reply), flush=True)
        finally:
            stop.set()
        print("Completed OCR pages:", job.result())
    if reply != "4.1":
        raise RuntimeError("Incorrect citation")
    url = os.getenv("LOCAL_OLLAMA_URL") or "http://127.0.0.1:11434"
    for _ in range(20):
        if not requests.get(url + "/api/ps", timeout=2).json()["models"]:
            break
        time.sleep(.5)
    else:
        raise RuntimeError("Model remained loaded")
    print("Model unloaded")
    peak = Path("/sys/fs/cgroup/memory.peak")
    if peak.exists():
        print("Claims cgroup peak bytes:", peak.read_text().strip())


if __name__ == "__main__":
    main()
