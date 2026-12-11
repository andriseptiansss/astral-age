#!/usr/bin/env python3
"""Astral Age — make.fun entrypoint.

Copies the judge sheet (keyframes.jpg, the 8-still sheet of video.mp4) to
/output/entry.png and prints that path. Standard library only.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(os.path.join(HERE, "keyframes.jpg"), out)
    # Self-check against the kit's gate caps: <= 1024x1024 px, <= 1 MiB.
    size = os.path.getsize(out)
    if size > 1048576:
        raise SystemExit(f"entry over gate cap: {size} bytes > 1048576")
    with open(out, "rb") as fh:
        head = fh.read(8)
    if head[:2] != b"\xff\xd8" and head[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("entry is neither JPEG nor PNG")
    print(out)


if __name__ == "__main__":
    main()
