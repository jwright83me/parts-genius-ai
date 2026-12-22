# Nova live avatar lab — isolated prototype
Run this separate Flask entry point from the test branch only. It reads the existing
Nova portrait and automotive system prompt without importing the production server.
It does not use customer database, membership, Stripe, analytics, or existing deployment.

## Setup
Create separate test credentials for OpenAI, LemonSlice (active API subscription)
and LiveKit Cloud. Set these environment variables through your local shell or a
separate private test environment's secret manager, never commit values:
- OPENAI_API_KEY
- LEMONSLICE_API_KEY
- LIVEKIT_URL (wss://...)
- LIVEKIT_API_KEY
- LIVEKIT_API_SECRET
- NOVA_LAB_PASSWORD (random minimum 16 characters)

Install `python -m pip install -r nova-avatar-lab/requirements.txt` and run
`python nova-avatar-lab/server.py` from the checkout root. Visit
http://127.0.0.1:8765 in a modern browser. For a dedicated HTTPS test deployment,
use root directory checkout, build command `pip install -r nova-avatar-lab/requirements.txt`,
start command `gunicorn --chdir nova-avatar-lab --workers 1 --threads 4 --bind 0.0.0.0:$PORT server:app`.
Do NOT change the production Railway start command or reuse production service variables.
The lab is password-gated, limited to one active session per process, and closes
after 90 seconds; LemonSlice idle timeout is 45 seconds. Disable provider auto-top-up
and set spending limits in test accounts. Provider errors before socket creation may
leave a session until idle timeout. Use only private test data.

## Test
1. Open the lab and inspect the existing Nova portrait.
2. Enter the private lab password, start the test and allow the mic.
3. Confirm the video appears and Nova greets you with the existing Marin voice.
4. Tap Start talking, ask a short car question, tap Finish talking; watch for synchronized response.
5. End call, verify microphone released and provider session/usage ended.
6. Repeat with revoked provider key, mic denied, bad password, and a dropped connection.
7. Confirm the main branch, production site, Stripe and database remain untouched.

This first test uses push-to-talk, not full-duplex interruption. It forwards
OpenAI Realtime 24 kHz audio output to LemonSlice's WebSocket avatar and
subscribes to the synchronized output via a private LiveKit room. The model
has Nova's prompt and voice but no production tools, saved garage or parts lookup.
Video is generative, not a controllable 3D rig. No vendor call has been validated
until real test keys are supplied. Use headphones. Test mobile Safari separately.

Docs: https://lemonslice.com/docs/websocket
https://developers.openai.com/api/docs/guides/realtime-conversations
https://docs.livekit.io/home/get-started/authentication/
