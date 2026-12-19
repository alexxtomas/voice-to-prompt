#!/usr/bin/env bash
set -euo pipefail
out=${WORKFLOW_AUDIT_ARTIFACTS:?}
exec > >(tee "$out/speech.log") 2>&1
source .venv/bin/activate
export PYTHONPATH="$PWD"
cd "$(mktemp -d)"
base=https://huggingface.co/datasets/hf-internal-testing/dummy-audio-samples/resolve/main
curl -fsSL "$base/fleurs_en_us_test_0346.wav" -o sample.wav
curl -fsSL "$base/fleur_es_sample.wav" -o spanish.wav
ffmpeg -loglevel error -i spanish.wav -ar 16000 -ac 1 es.wav
python - <<'PY' > requests.bin
import wave, sys, json, numpy as np
for path, lang, style in [('sample.wav','auto','clean'),('sample.wav','en','clean'),('es.wav','auto','verbatim')]:
    with wave.open(path) as f:
        assert f.getframerate() == 16000 and f.getsampwidth() == 2 and f.getnchannels() == 1
        buf = (np.frombuffer(f.readframes(f.getnframes()), dtype='<i2').astype('float32') / 32768).tobytes()
    print(json.dumps(dict(bytes=len(buf),language=lang,style=style)),flush=True)
    sys.stdout.buffer.write(buf)
PY
model=${1:-nano}
python -m voice_to_prompt.engine "$model" --download </dev/null
HF_HUB_OFFLINE=1 python -m voice_to_prompt.engine "$model" <requests.bin | tee "$out/responses.jsonl"
test "$(grep -ic 'thermal behavior' "$out/responses.jsonl")" = 2
grep -iq 'tener sentido' "$out/responses.jsonl"
echo "PASS $model offline with auto, fixed English, and auto Spanish"
