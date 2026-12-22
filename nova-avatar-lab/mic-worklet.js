// Convert microphone input into 100 ms PCM16, 24kHz mono packets.
class NovaMic extends AudioWorkletProcessor {
  constructor() {
    super();
    this.enabled = false;
    this.phase = 0;
    this.samples = [];
    this.port.onmessage = ({data}) => {
      if (data === 'start') {
        this.phase = 0; this.samples = []; this.enabled = true;
      } else if (data === 'stop') {
        this.enabled = false;
        this.flush();
        this.port.postMessage('end');
      }
    };
  }
  flush() {
    if (!this.samples.length) return;
    const pcm = Int16Array.from(this.samples);
    this.port.postMessage(pcm.buffer, [pcm.buffer]);
    this.samples = [];
  }
  process(inputs) {
    if (!this.enabled || !inputs[0]?.[0]) return true;
    for (const sample of inputs[0][0]) {
      this.phase += 24000;
      while (this.phase >= sampleRate) {
        this.phase -= sampleRate;
        this.samples.push(Math.round(Math.max(-1, Math.min(1, sample)) * 32767));
        if (this.samples.length >= 2400) this.flush();
      }
    }
    return true;
  }
}
registerProcessor('nova-mic', NovaMic);
