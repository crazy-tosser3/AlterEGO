import base64
import io
import json
from fractions import Fraction
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen
from http.server import BaseHTTPRequestHandler, HTTPServer

import av
import numpy as np
from faster_whisper import WhisperModel

MAX_BYTES = 20 * 1024 * 1024
MAX_SECONDS = 180

INPUT_OPTIONS = {'protocol_whitelist': '', 'format_whitelist':
                 'ogg,mp3,mov,aac,wav,flac,matroska,asf,amr'}


class TooLong(Exception):
    pass


def transcribe(data):
    with av.open(io.BytesIO(data), options=INPUT_OPTIONS) as container:
        if not container.streams.audio:
            return ''
        resampler = av.AudioResampler(format='s16', layout='mono', rate=16000)
        frames, samples = [], 0
        for frame in container.decode(audio=0):
            for chunk in resampler.resample(frame):
                samples += chunk.samples
                if samples > 16000 * MAX_SECONDS:
                    raise TooLong
                frames.append(chunk.to_ndarray().flatten())
        for chunk in resampler.resample(None):
            frames.append(chunk.to_ndarray().flatten())
    if not frames:
        return ''
    waveform = np.concatenate(frames).astype('float32') / 32768
    segments, _ = model.transcribe(waveform, beam_size=1, vad_filter=True)
    return ' '.join(s.text.strip() for s in segments).strip()


def storyboard(data):
    tiles = []
    with av.open(io.BytesIO(data), options=INPUT_OPTIONS) as container:
        if not container.streams.video:
            return ''
        stream = container.streams.video[0]
        if stream.codec_context.width * stream.codec_context.height > 4096 * 2160:
            return ''
        duration = stream.duration or 0
        if duration * stream.time_base > MAX_SECONDS:
            raise TooLong
        for percent in ([10, 50, 90] if duration else [0]):
            target = (stream.start_time or 0) + duration * percent // 100
            if duration:
                container.seek(target, stream=stream, backward=True)
            frame = None
            for i, frame in enumerate(container.decode(stream)):
                if frame.pts is None or frame.pts >= target or i >= 150:
                    break
            if frame is None:
                continue
            scale = min(448 / max(frame.width, frame.height), 1)
            width = max(2, int(frame.width * scale) // 2 * 2)
            height = max(2, int(frame.height * scale) // 2 * 2)
            tile = frame.reformat(width=width, height=height, format='rgb24').to_ndarray()
            tiles.append(np.rot90(tile, round(frame.rotation / 90)))
    if not tiles:
        return ''
    strip = av.VideoFrame.from_ndarray(np.hstack(tiles), format='rgb24')
    encoder = av.CodecContext.create('mjpeg', 'w')
    encoder.width, encoder.height = strip.width, strip.height
    encoder.pix_fmt = 'yuvj420p'
    encoder.time_base = Fraction(1, 1)
    packet = encoder.encode(strip)[0]
    return base64.b64encode(bytes(packet)).decode('ascii')


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/health':
            body = b'{"status":"ok"}'
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path not in ('/transcribe', '/video'):
            return self.send_error(404)
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_BYTES:
            return self.send_error(413)
        self.connection.settimeout(15)
        data = self.rfile.read(length)
        result = {'text': ''}
        try:
            result['text'] = transcribe(data)
        except TooLong:
            return self.send_error(413)
        except Exception as exc:
            self.log_error('Speech failed: %s', type(exc).__name__)
            if self.path != '/video':
                return self.send_error(422)
        if self.path == '/video':
            try:
                result['jpeg'] = storyboard(data)
            except TooLong:
                return self.send_error(413)
            except Exception as exc:
                self.log_error('Frame extraction failed: %s', type(exc).__name__)
        body = json.dumps(result).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    root = Path('/models/base-ebe41f70')
    root.mkdir(exist_ok=True)
    for name in ('config.json', 'tokenizer.json', 'vocabulary.txt', 'model.bin'):
        path = root / name
        if not path.exists():
            url = ('https://huggingface.co/Systran/faster-whisper-base/resolve/'
                   'ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66/' + name)
            tmp = path.with_suffix('.part')
            with urlopen(url, timeout=90) as src, tmp.open('wb') as dest:
                copyfileobj(src, dest)
            tmp.replace(path)
    model = WhisperModel(str(root), device='cpu', compute_type='int8', cpu_threads=4)
    print('Speech server ready', flush=True)
    HTTPServer(('0.0.0.0', 8000), Handler).serve_forever()
