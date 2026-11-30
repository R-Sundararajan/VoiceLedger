import { PCMResampler } from "./resampler.mjs";

export class VoiceAudio {
  context: AudioContext | null = null;
  stream: MediaStream | null = null;
  node: AudioWorkletNode | ScriptProcessorNode | null = null;
  source: MediaStreamAudioSourceNode | null = null;
  muted = true;
  generation = 0;
  speakers: AudioBufferSourceNode[] = [];
  workletLoaded = false;
  drain: () => ArrayBuffer | null = () => null;

  async unlock() {
    const Audio =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext })
        .webkitAudioContext;
    if (!Audio)
      throw new Error(
        "This browser does not support Web Audio. Try a current browser or use text recovery.",
      );
    this.context ??= new Audio();
    await this.context.resume();
  }

  async capture(onChunk: (data: ArrayBuffer, rms: number) => void) {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia)
      throw new Error(
        "Microphone access requires localhost or trusted HTTPS. Open a secure address to speak.",
      );
    const generation = this.generation;
    await this.unlock();
    if (generation !== this.generation)
      throw new DOMException("Stopped", "AbortError");
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    if (generation !== this.generation) {
      stream.getTracks().forEach((track) => track.stop());
      throw new DOMException("Stopped", "AbortError");
    }
    this.stream = stream;
    const context = this.context!,
      resampler = new PCMResampler(context.sampleRate);
    let pending = new Uint8Array(),
      peak = 0;
    this.drain = () => {
      const buffer = pending.length ? pending.buffer : null;
      pending = new Uint8Array();
      peak = 0;
      return buffer;
    };
    const receive = (samples: Float32Array) => {
      if (this.muted) return;
      const rms = Math.sqrt(
        samples.reduce((sum, v) => sum + v * v, 0) / samples.length,
      );
      const chunk = new Uint8Array(resampler.process(samples));
      const joined = new Uint8Array(pending.length + chunk.length);
      joined.set(pending);
      joined.set(chunk, pending.length);
      pending = joined;
      peak = Math.max(peak, rms);
      if (pending.length >= 3200) {
        const bytes = pending.buffer;
        const chunkPeak = peak;
        pending = new Uint8Array();
        peak = 0;
        onChunk(bytes, chunkPeak);
      }
    };
    this.source = context.createMediaStreamSource(this.stream);
    const silent = context.createGain();
    silent.gain.value = 0;
    silent.connect(context.destination);
    if (context.audioWorklet) {
      try {
        if (!this.workletLoaded) {
          await context.audioWorklet.addModule("/capture-worklet.js");
          this.workletLoaded = true;
        }
        if (generation !== this.generation)
          throw new DOMException("Stopped", "AbortError");
        const node = new AudioWorkletNode(context, "voiceledger-capture");
        node.port.onmessage = (event) => receive(event.data);
        this.node = node;
      } catch (error) {
        if (generation !== this.generation || !context.createScriptProcessor)
          throw error;
        // Some browsers expose AudioWorklet but fail to load the processor module.
        // Capture the same microphone samples through the existing Web Audio path.
      }
    }
    if (!this.node) {
      const node = context.createScriptProcessor(2048, 1, 1);
      node.onaudioprocess = (event) =>
        receive(event.inputBuffer.getChannelData(0));
      this.node = node;
    }
    this.source.connect(this.node);
    this.node.connect(silent);
  }

  async play(url: string, signal: AbortSignal) {
    await this.unlock();
    const context = this.context!;
    const response = await fetch(url, { signal });
    if (!response.ok || !response.body)
      throw new Error(
        "Spoken response is unavailable. Your card is still available; retry or use text recovery.",
      );
    const rate = Number(response.headers.get("X-Audio-Sample-Rate") || 24000);
    const reader = response.body.getReader();
    let pending = new Uint8Array(),
      scheduled = context.currentTime + 0.12,
      last: AudioBufferSourceNode | null = null;
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        if (signal.aborted) throw new DOMException("Stopped", "AbortError");
        const bytes = new Uint8Array(pending.length + value.length);
        bytes.set(pending);
        bytes.set(value, pending.length);
        const even = bytes.length - (bytes.length % 2);
        pending = bytes.slice(even);
        if (!even) continue;
        const buffer = context.createBuffer(1, even / 2, rate),
          samples = buffer.getChannelData(0),
          view = new DataView(bytes.buffer);
        for (let i = 0; i < samples.length; i++)
          samples[i] = view.getInt16(i * 2, true) / 32768;
        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(context.destination);
        scheduled = Math.max(scheduled, context.currentTime + 0.03);
        source.start(scheduled);
        scheduled += buffer.duration;
        this.speakers.push(source);
        last = source;
      }
      if (pending.length)
        throw new Error(
          "The spoken response was interrupted. Review the card and retry playback.",
        );
      if (!last)
        throw new Error(
          "The synthesizer produced no audio. Please retry the spoken response.",
        );
      if (scheduled > context.currentTime)
        await new Promise<void>((resolve, reject) => {
          last!.onended = () => resolve();
          signal.addEventListener(
            "abort",
            () => reject(new DOMException("Stopped", "AbortError")),
            { once: true },
          );
        });
    } finally {
      reader.releaseLock();
      for (const source of this.speakers) {
        try {
          source.stop();
        } catch {
          /* Source already ended. */
        }
      }
      this.speakers = [];
    }
  }

  stop() {
    this.muted = true;
    this.drain = () => null;
    this.generation += 1;
    this.speakers.forEach((source) => {
      try {
        source.stop();
      } catch {
        /* Already ended. */
      }
    });
    this.speakers = [];
    this.node?.disconnect();
    this.source?.disconnect();
    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = null;
    this.node = null;
    this.source = null;
    if (this.context && this.context.state !== "closed")
      void this.context.close().catch(() => {});
    this.context = null;
    this.workletLoaded = false;
  }
}
