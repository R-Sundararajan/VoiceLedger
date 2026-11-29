// Continuous linear resampling preserves fractional positions across input blocks.
export class PCMResampler {
  constructor(sourceRate, targetRate = 16000) {
    this.ratio = sourceRate / targetRate;
    this.pending = [];
    this.position = 0;
  }
  process(input) {
    this.pending.push(...input);
    const output = [];
    while (this.position + 1 < this.pending.length) {
      const i = Math.floor(this.position),
        part = this.position - i;
      const sample = this.pending[i] * (1 - part) + this.pending[i + 1] * part;
      output.push(Math.round(Math.max(-1, Math.min(1, sample)) * 32767));
      this.position += this.ratio;
    }
    const consumed = Math.min(Math.floor(this.position), this.pending.length);
    this.pending.splice(0, consumed);
    this.position -= consumed;
    const bytes = new ArrayBuffer(output.length * 2),
      view = new DataView(bytes);
    output.forEach((value, i) => view.setInt16(i * 2, value, true));
    return bytes;
  }
}
