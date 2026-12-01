#!/usr/bin/env python3
"""Run Community-1 on the host; the Flatpak never needs model credentials."""
import argparse
import json
import os
import tempfile
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer

MODEL = 'pyannote/speaker-diarization-community-1'
REVISION = '3533c8cf8e369892e6b79ff1bf80f7b0286a54ee'
MAX_BYTES = 2 * 3600 * 16000 * 2 + 4096


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-dir', help='Use an already downloaded Community-1 snapshot')
    args = parser.parse_args()
    os.environ['PYANNOTE_METRICS_ENABLED'] = '0'
    import numpy as np
    import torch
    from huggingface_hub.errors import GatedRepoError
    from pyannote.audio import Pipeline
    from silero_vad import load_silero_vad

    torch.set_num_threads(4)
    try:
        pipeline = (Pipeline.from_pretrained(args.model_dir) if args.model_dir else
                    Pipeline.from_pretrained(MODEL, revision=REVISION))
    except GatedRepoError:
        parser.error('Accept the Community-1 model terms and run hf auth login on this host.')
    if pipeline is None:
        parser.error('Could not load Community-1. Accept its terms and run hf auth login.')
    pipeline.to(torch.device('cpu'))
    vad = load_silero_vad(onnx=True)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def reply(self, status, value):
            body = json.dumps(value).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.reply(200, {'status': 'ok'}) if self.path == '/health' else self.send_error(404)

        def do_POST(self):
            if self.path == '/vad':
                return self.detect_speech()
            if self.path != '/diarize':
                return self.send_error(404)
            if self.headers.get('Host') != '127.0.0.1:8181' or self.headers.get('Origin'):
                return self.send_error(403)
            if self.headers.get_content_type() != 'audio/wav':
                return self.send_error(415)
            try:
                length = int(self.headers.get('Content-Length', 0))
            except ValueError:
                return self.send_error(400)
            if not 0 < length <= MAX_BYTES:
                return self.send_error(413)
            try:
                with tempfile.TemporaryFile() as audio:
                    remaining = length
                    while remaining:
                        block = self.rfile.read(min(remaining, 1024 * 1024))
                        if not block:
                            return self.send_error(400, 'Incomplete recording')
                        audio.write(block)
                        remaining -= len(block)
                    audio.seek(0)
                    with wave.open(audio, 'rb') as wav:
                        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
                            return self.send_error(400, 'Expected 16 kHz mono PCM16 WAV')
                        if not 0 < wav.getnframes() <= 2 * 3600 * 16000:
                            return self.send_error(400, 'Expected audio up to two hours')
                        pcm = wav.readframes(wav.getnframes())
                    waveform = torch.from_numpy(np.frombuffer(pcm, dtype='<i2').astype(np.float32)).unsqueeze(0)
                    waveform.div_(32768)
                result = pipeline({'waveform': waveform, 'sample_rate': 16000})
            except (wave.Error, EOFError, ValueError):
                return self.send_error(400, 'Invalid audio')
            except Exception:
                self.log_error('Diarization failed; see worker traceback')
                import traceback
                traceback.print_exc()
                return self.send_error(500, 'Diarization failed')
            self.reply(200, {'turns': [{'start': span.start, 'end': span.end, 'speaker': speaker}
                                       for span, _, speaker in result.exclusive_speaker_diarization.itertracks(yield_label=True)]})

        def detect_speech(self):
            if self.headers.get('Host') != '127.0.0.1:8181' or self.headers.get('Origin'):
                return self.send_error(403)
            if self.headers.get_content_type() != 'application/octet-stream':
                return self.send_error(415)
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 40960 or length % 1024:
                    return self.send_error(400, 'Expected up to 40 PCM16 frames of 512 samples')
                pcm = self.rfile.read(length)
                if len(pcm) != length:
                    return self.send_error(400, 'Incomplete PCM')
            except (ValueError, TimeoutError):
                return self.send_error(400, 'Invalid PCM')
            samples = torch.from_numpy(np.frombuffer(pcm, dtype='<i2').astype(np.float32)).div_(32768)
            vad.reset_states()
            self.reply(200, {'speech': [vad(frame, 16000).item() >= 0.5 for frame in samples.split(512)]})

    with HTTPServer(('127.0.0.1', 8181), Handler) as server:
        print('Pyannote ready at http://127.0.0.1:8181', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    main()
