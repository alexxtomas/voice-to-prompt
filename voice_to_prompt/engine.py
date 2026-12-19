"""One resident model, isolated from the desktop event loop.

stdin carries a JSON request line followed by the declared number of bytes of
16 kHz mono float32 audio. Responses are JSON lines. No audio files or sockets.
"""
import json
import os
import sys
import traceback

from .models import FILES, MODELS


def send(**fields):
    print(json.dumps(fields), flush=True)


def prepare(model, download, *, announce=True):
    from huggingface_hub import snapshot_download
    from tqdm.auto import tqdm

    class Progress(tqdm):
        def display(self, *args, **kwargs):
            if self.unit == "B" and self.n:
                send(progress=min(99, int(self.n * 100 / model.weight_bytes)))

    path = snapshot_download(
        model.repo, revision=model.revision, allow_patterns=list(FILES),
        local_files_only=not download, token=False, tqdm_class=Progress,
    )
    if not model.cached():
        raise RuntimeError("Incomplete model download. Please retry.")
    if announce:
        send(loading=True)
    return path


def mlx_backend(path):
    from mlx_audio.stt import load

    model = load(path)

    def transcribe(audio, language, style):
        return model.generate(audio, language=language, transcript_mode=style).text

    return transcribe


def cpu_backend(path, variant):
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    torch.set_num_threads(min(os.cpu_count() or 1, 6))
    processor = AutoProcessor.from_pretrained(path, local_files_only=True)
    dtype = torch.bfloat16 if variant == "full" else torch.float32
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        path, dtype=dtype, local_files_only=True,
    ).eval()

    @torch.inference_mode()
    def transcribe(audio, language, style):
        inputs = processor.apply_transcription_request(
            audio, language=None if language == "auto" else language, transcript_mode=style,
        ).to("cpu", dtype=dtype)
        tokens = model.generate(**inputs)
        return processor.decode(
            tokens, skip_special_tokens=True, audio_chunk_index=inputs["audio_chunk_index"],
        )[0]

    return transcribe


def run():
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    variant = sys.argv[1]
    path = prepare(MODELS[variant], "--download" in sys.argv)
    os.environ["HF_HUB_OFFLINE"] = "1"
    import numpy as np

    if sys.platform == "darwin":
        import mlx.core as mx

        transcribe = mlx_backend(path)
        send(ready="mlx")
    else:
        transcribe = cpu_backend(path, variant)
        send(ready="cpu")
    stream = sys.stdin.buffer
    for line in stream:
        request = json.loads(line)
        if sys.platform == "darwin" and "switch" in request:
            # Serialized with audio so a dictation started during the switch
            # can still be recorded and queued without restarting the worker.
            target = request["switch"]
            try:
                new_path = prepare(MODELS[target], False, announce=False)
                transcribe = None
                mx.clear_cache()
                transcribe = mlx_backend(new_path)
                variant, path = target, new_path
            except Exception:
                traceback.print_exc(file=sys.stderr)
            if transcribe is None:
                mx.clear_cache()
                transcribe = mlx_backend(path)
            send(switched=variant)
            continue
        audio = np.frombuffer(stream.read(request["bytes"]), dtype="<f4").copy()
        tag = {"partial": request["partial"]} if "partial" in request else {}
        try:
            text = transcribe(audio, request["language"], request["style"])
            send(text=text.strip(), **tag)
        except Exception as error:
            traceback.print_exc(file=sys.stderr)
            send(error=str(error), **tag)
        if sys.platform == "darwin" and "partial" not in request and mx.get_cache_memory() > 256 * 1024**2:
            # Keep the weights resident, release large scratch buffers after delivery.
            mx.clear_cache()


if __name__ == "__main__":
    try:
        run()
    except Exception as error:
        send(fatal=str(error))
        raise
