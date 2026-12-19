"""Fetch the same public FLEURS test utterances for each model."""
import json
from pathlib import Path
import subprocess
import sys
import tarfile

REVISION = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
BASE = f"https://huggingface.co/datasets/google/fleurs/resolve/{REVISION}/data"


def fetch(language, destination, count):
    url = f"{BASE}/{language}"
    table = subprocess.check_output(["curl", "-fsSL", f"{url}/test.tsv"]).decode()
    rows = {r[1]: r for r in (line.split("\t") for line in table.splitlines())}
    seen = set()
    with subprocess.Popen(["curl", "-fsSL", f"{url}/audio/test.tar.gz"], stdout=subprocess.PIPE) as stream:
        try:
            with tarfile.open(fileobj=stream.stdout, mode="r|gz") as archive:
                for item in archive:
                    name = Path(item.name).name
                    if not item.isfile() or name not in rows:
                        continue
                    uid, _, text, *_, samples, _ = rows[name]
                    if uid in seen or not 4 <= int(samples) / 16000 <= 15:
                        continue
                    seen.add(uid)
                    file = f"{language}-{name}"
                    (destination / file).write_bytes(archive.extractfile(item).read())
                    yield dict(file=file, language=language, reference=text)
                    if len(seen) == count:
                        return
        finally:
            stream.terminate()
    raise ValueError(f"Only {len(seen)} utterances available")


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True, parents=True)
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    en, es = [list(fetch(lang, folder, count)) for lang in ("en_us", "es_419")]
    clips = [clip for pair in zip(en, es) for clip in pair]
    (folder / "clips.json").write_text(json.dumps(clips, ensure_ascii=False))
