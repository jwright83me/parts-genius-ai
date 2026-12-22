# Nova Avatar Lab (experimental, isolated branch)

This is a first-stage interaction prototype, not a photorealistic video generator or conscious AI. The face is Nova's original portrait, with localized 2D mouth and eye animation and subtle motion. The live renderer listens to the existing remote WebRTC audio stream and data-channel events; it does not transmit that audio elsewhere or change the actual audio playback, prompt, model, voice, tools, garage, membership, reservation or metering. Nothing is enabled by default.

## Preview without any service cost

From the repository root, run `python -m http.server 8765` and open http://localhost:8765/static/nova-avatar-lab.html. This is a silent, scripted conversation state demo. Click a sample prompt to see listening, thinking, speaking and reset; stop at any time and enable reduced motion. No microphone, analytics, database or API is used. Do not point a test server at production credentials.

## Existing voice integration (not a free preview)

Only in a separately approved, isolated test environment with test credentials, open `/?avatarLab=1` and use the existing Talk to Nova control. Existing paid OpenAI usage and membership budgets apply. The opt-in panel renders Nova from her original image; it samples the remote audio amplitude locally, receives lifecycle events, and shows the latest turn-end to audio-buffer-start timing. That metric is not perceived playback latency. The audio analyzer never connects to the speaker. Ending the call cleans up the analyzer; closing the panel disables only the renderer, not the existing call. On unsupported/suspended audio contexts, status remains available but mouth movement may not work. The demo uses synthetic mouth motion without actual audio; it is not phoneme-level lip sync. A real service must be evaluated before claiming Nora-level realism.

## Candidate technologies / cost planning (Dec 22, 2026)

- **Simli:** https://www.simli.com/pricing and https://www.simli.com/ — published free 50 minutes/month with template faces only; Hobby $10/month, 1,000 minutes and one custom avatar/month ($0.01/min at full utilization). Vendor claims approximately 150 ms added audio-to-video delay; not measured here. Audio-in/video-out design is the best initial candidate for preserving Marin and existing Nova brain. Confirm generated avatar license, accepted image requirements, processing of our synthetic portrait, audio format, billing including idle time, interruption, and deletion/retention. Nova's source image contains background/branding; a clean head-only portrait may be needed. No account or key created.
- **HeyGen LiveAvatar:** https://help.heygen.com/en/articles/10035615-how-to-get-started-with-liveavatar — free tier preset avatars, 10 Lite minutes, 2-minute session maximum; Essential $99/month for 1,100 Lite minutes ($0.09/min when fully used), custom 720p slot and $0.095/credit overage. Lite can use external intelligence/voice. Confirm synthetic portrait eligibility and measured delay.
- **Tavus CVI:** https://www.tavus.space/pricing — free 25 minutes stock faces, Starter $59/mo including 100 minutes and three custom avatars; integration and exact overage/voice preservation require verification. Good candidate if more expressive presence offsets rewiring cost. No measured comparative latency.
- **Local portrait:** no additional service fees and no audio transport; only a basic 2D motion preview, cannot match a real neural avatar.

At 30 avatar minutes/member/month the Simli Hobby effective included rate is $0.30; HeyGen Lite is $2.70, excluding existing OpenAI voice, hosting, payment fees and unused plan capacity. At 100 members using 30 minutes each, 3,000 minutes exceed both entry allotments; recalculate using the appropriate tier/overages, not the entry-rate illustration. Current Nova voice still consumes its separate metered budget. No plan activated.

## Next phase (approval required)
1. Try stock faces in a free sandbox with separate credentials, no customer audio or production data. Check consent and data-retention policies before external transfer.
2. Approve a fixed trial spend cap and clean Nova avatar image before creating any custom face. Keep rendering and audio transport behind the opt-in adapter; implement provider session tokens server-side, short lifetime and strict allowance, no vendor secret in browser.
3. Benchmark on mobile Safari and Chrome: end-of-speech to audible reply, first audible reply to synchronized first video frame, interruption-to-silence, p50/p95 across at least 20 turns, reconnects, audio-video drift, and actual billable session time. Targets (not measurements): under 1.5 seconds conversational median, under 300 ms added video median, under 500 ms interruption, no double playback, no leaked sessions.
4. Use feature flag default-off / rollback to static Nova and verify membership, voice usage, vehicle save and parts workflows. No deploy, merge or live test before approval.

## Verification in this change
`node --check static/nova-avatar-lab.js` and `node tests/avatar-lab.test.cjs` pass. The latter uses a mocked DOM, clock, Web Audio and canvas to verify default-off behavior, demo states/cancel, live event handling, timing and cleanup. A real browser visual test was attempted but the local Chromium installation is incomplete; neither actual audiovisual realism nor production integrations were live-tested. No provider calls or deployed changes were made.
