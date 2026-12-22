"""Isolated live avatar prototype. Never import or launch the production server."""
import ast
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import threading
import time
import uuid

import httpx
from flask import Flask, send_from_directory
from flask_sock import Sock
from websockets.sync.client import connect

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAX_SECONDS = 90
LIMIT = threading.Lock()
app = Flask(__name__, static_folder=None)
app.config['SOCK_SERVER_OPTIONS'] = {'max_message_size': 32768, 'ping_interval': 15}
sock = Sock(app)


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def room_token(key, secret, room, identity, publish):
    now = int(time.time())
    claims = dict(iss=key, sub=identity, nbf=now-5, exp=now+300,
                  video=dict(room=room, roomJoin=True, canPublish=publish,
                             canSubscribe=not publish, canPublishData=False))
    unsigned = '.'.join(b64url(json.dumps(x, separators=(',', ':')).encode())
                        for x in ({'alg': 'HS256', 'typ': 'JWT'}, claims))
    return unsigned + '.' + b64url(hmac.new(secret.encode(), unsigned.encode(), hashlib.sha256).digest())


def original_prompt():
    # Read the existing prompt without importing production code or opening its database.
    tree = ast.parse((ROOT / 'server.py').read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and
                t.id == 'SYSTEM_PROMPT' for t in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError('Production Nova prompt was not found')


def send(ws, data):
    ws.send(json.dumps(data, separators=(',', ':')))


def poll(ws, timeout=0.01):
    try:
        raw = ws.recv(timeout=timeout)
    except TimeoutError:
        return None
    return json.loads(raw)


@app.get('/')
def home():
    return send_from_directory(HERE, 'index.html')


@app.get('/mic-worklet.js')
def worklet():
    return send_from_directory(HERE, 'mic-worklet.js')


@app.get('/portrait')
def portrait():
    return send_from_directory(ROOT / 'static', 'nova-portrait.webp')


@sock.route('/lab')
def lab(browser):
    # Authenticate before allocating any billable resources. Never expose API keys.
    try:
        raw = browser.receive(timeout=10)
        auth = json.loads(raw or '{}')
        password = os.environ.get('NOVA_LAB_PASSWORD', '')
        if len(password) < 16 or not hmac.compare_digest(str(auth.get('password', '')), password):
            send(browser, {'type': 'error', 'message': 'Incorrect lab password or lab not configured.'})
            return
    except Exception:
        return
    if not LIMIT.acquire(blocking=False):
        send(browser, {'type': 'error', 'message': 'A test call is already running.'})
        return
    lemon = openai = None
    try:
        required = ['LEMONSLICE_API_KEY', 'LIVEKIT_URL', 'LIVEKIT_API_KEY',
                    'LIVEKIT_API_SECRET', 'OPENAI_API_KEY']
        if any(not os.getenv(key) for key in required):
            send(browser, {'type': 'error', 'message': 'Missing test service credentials.'})
            return
        if not os.environ['LIVEKIT_URL'].startswith('wss://'):
            raise ValueError('LiveKit URL must use wss')
        room = 'nova-lab-' + uuid.uuid4().hex
        key, secret = os.environ['LIVEKIT_API_KEY'], os.environ['LIVEKIT_API_SECRET']
        url = os.environ['LIVEKIT_URL']
        image = base64.b64encode((ROOT / 'static' / 'nova-portrait.webp').read_bytes()).decode()
        payload = {
            'transport_type': 'websocket-livekit', 'agent_image_base64': image,
            'edit_image': False, 'idle_timeout': 45, 'audio_sample_rate': 24000,
            'agent_prompt': 'Friendly attentive futuristic automotive assistant speaking naturally.',
            'livekit_properties': {'livekit_url': url, 'livekit_token':
                                    room_token(key, secret, room, 'avatar', True)}
        }
        deadline = time.monotonic() + MAX_SECONDS
        send(browser, {'type': 'status', 'message': 'Starting private avatar session…'})
        response = httpx.post('https://lemonslice.com/api/liveai/sessions',
            headers={'X-API-Key': os.environ['LEMONSLICE_API_KEY']}, json=payload, timeout=20)
        response.raise_for_status()
        address = response.json()['websocket_address']
        if not address.startswith('wss://'):
            raise ValueError('Invalid avatar transport')
        lemon = connect(address, open_timeout=12, close_timeout=1)
        send(browser, {'type': 'room', 'url': url,
                       'token': room_token(key, secret, room, 'viewer', False)})
        ready = json.loads(browser.receive(timeout=20) or '{}')
        if ready.get('type') != 'ready' or time.monotonic() >= deadline:
            return
        openai = connect('wss://api.openai.com/v1/realtime?model=gpt-realtime',
            additional_headers={'Authorization': 'Bearer ' + os.environ['OPENAI_API_KEY']},
            open_timeout=10, close_timeout=1)
        send(openai, {'type': 'session.update', 'session': {
            'type': 'realtime', 'instructions': original_prompt() +
                '\nThis is an isolated video prototype. Be concise; no live inventory or saved vehicles.',
            'output_modalities': ['audio'], 'max_output_tokens': 350,
            'audio': {'input': {'format': {'type': 'audio/pcm', 'rate': 24000},
                                'turn_detection': None},
                      'output': {'format': {'type': 'audio/pcm', 'rate': 24000},
                                 'voice': 'marin'}}}})
        while time.monotonic() < deadline:
            event = poll(openai, .1)
            if event and event.get('type') == 'session.updated':
                break
            if event and event.get('type') == 'error':
                raise RuntimeError('Voice configuration rejected')
        else:
            return
        send(openai, {'type': 'response.create', 'response': {
            'instructions': 'Greet Jimmy as Nova and invite him to ask an automotive question.'}})
        speaking = True
        recording = False
        received_bytes = 0
        playback_pending = False
        send(browser, {'type': 'status', 'message': 'Nova is speaking…'})
        while time.monotonic() < deadline:
            raw = browser.receive(timeout=.025)
            if raw is not None:
                message = json.loads(raw)
                kind = message.get('type')
                if kind == 'stop':
                    break
                if kind == 'begin' and not speaking and not recording:
                    recording = True
                    received_bytes = 0
                    send(browser, {'type': 'recording'})
                elif kind == 'audio' and recording:
                    chunk = message.get('audio', '')
                    pcm = base64.b64decode(chunk, validate=True)
                    if len(pcm) > 9600 or len(pcm) % 2:
                        raise ValueError('Invalid microphone audio')
                    received_bytes += len(pcm)
                    if received_bytes > 48000 * 20:
                        raise ValueError('Microphone turn exceeded 20 seconds')
                    send(openai, {'type': 'input_audio_buffer.append', 'audio': chunk})
                elif kind == 'end' and recording:
                    recording = False
                    if received_bytes < 4800:
                        send(openai, {'type': 'input_audio_buffer.clear'})
                        send(browser, {'type': 'listen'})
                    else:
                        speaking = True
                        send(openai, {'type': 'input_audio_buffer.commit'})
                        send(openai, {'type': 'response.create'})
                        send(browser, {'type': 'status', 'message': 'Nova is thinking…'})
            # Drain available model audio, preserving order, before waiting for the browser.
            for _ in range(20):
                event = poll(openai, 0)
                if not event:
                    break
                kind = event.get('type')
                if kind == 'response.output_audio.delta':
                    playback_pending = True
                    send(lemon, {'command': 'audio', 'audio': event['delta'],
                                 'sampleRate': 24000, 'encoding': 'PCM16'})
                elif kind == 'response.output_audio.done':
                    send(lemon, {'command': 'audio_end'})
                elif kind == 'response.done':
                    if not playback_pending:
                        speaking = False
                        send(browser, {'type': 'listen'})
                elif kind == 'error':
                    raise RuntimeError('Voice provider error')
            for _ in range(10):
                event = poll(lemon, 0)
                if not event:
                    break
                if event.get('command') == 'playback_finished':
                    playback_pending = False
                    speaking = False
                    send(browser, {'type': 'listen'})
        send(browser, {'type': 'ended', 'message': 'Test call ended. Maximum 90 seconds.'})
    except Exception as exc:
        # Avoid logging credentials, audio, provider URLs or conversation contents.
        app.logger.warning('Avatar lab ended: %s', type(exc).__name__)
        try:
            send(browser, {'type': 'error', 'message': 'Test connection failed. Check provider configuration and logs.'})
        except Exception:
            pass
    finally:
        if lemon is not None:
            try:
                send(lemon, {'command': 'terminate'})
            except Exception:
                pass
            try:
                lemon.close()
            except Exception:
                pass
        if openai is not None:
            try:
                openai.close()
            except Exception:
                pass
        LIMIT.release()


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=8765, threaded=True, debug=False)
