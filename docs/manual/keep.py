#!/usr/bin/env python3
"""Put a run of the pictures in the repository: keep.py RUN

RUN holds it/ and en/ as shots.py, web_shots.mjs and desktop.sh leave them. They
become pictures/<lang>/*.webp and one marks.json per language; pictures that the
manual does not use are left out. From there build.py needs no BC-250.
"""
import concurrent.futures
import glob
import json
import os
import shutil
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def shrink(job):
    source, target = job
    im = Image.open(source).convert("RGB")
    im.save(target, quality=86, method=6)
    return os.path.getsize(target)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    used = set()

    def look(x):
        if isinstance(x, dict):
            used.update([x["shot"]] if "shot" in x else [])
            x = list(x.values())
        for y in x if isinstance(x, list) else ():
            look(y)
    with open(os.path.join(HERE, "guide.json"), encoding="utf-8") as f:
        look(json.load(f))
    jobs = []
    for lang in ("it", "en"):
        run, out = os.path.join(sys.argv[1], lang), os.path.join(HERE, "pictures", lang)
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out)
        marks = {}
        for name in glob.glob(os.path.join(run, "marks-*.json")):
            with open(name, encoding="utf-8") as f:
                marks.update(json.load(f))
        marks = {k: {"size": v["size"], "marks": v["marks"]} for k, v in marks.items() if k in used}
        with open(os.path.join(out, "marks.json"), "w", encoding="utf-8") as f:
            json.dump(marks, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
        jobs += [(os.path.join(run, n + ".png"), os.path.join(out, n + ".webp")) for n in sorted(used)]
    with concurrent.futures.ProcessPoolExecutor() as pool:
        sizes = list(pool.map(shrink, jobs))
    print("%d pictures, %d KB" % (len(sizes), sum(sizes) // 1024))
