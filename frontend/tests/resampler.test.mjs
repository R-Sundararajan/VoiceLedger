import { test } from "node:test";
import assert from "node:assert/strict";
import { PCMResampler } from "../src/resampler.mjs";
test("continuous 44.1 and 48 kHz streams produce 16 kHz output without block drift", () => {
  for (const rate of [44100, 48000]) {
    const resampler = new PCMResampler(rate);
    let bytes = 0;
    for (let i = 0; i < rate; i += 128) {
      const size = Math.min(128, rate - i);
      bytes += resampler.process(new Float32Array(size).fill(0.5)).byteLength;
    }
    assert.ok(Math.abs(bytes / 2 - 16000) <= 1);
  }
});
test("signed little-endian PCM is bounded and preserves negative signal", () => {
  const bytes = new PCMResampler(16000).process(
    new Float32Array([-2, -0.5, 0, 0.5, 2, 0]),
  );
  const view = new DataView(bytes);
  assert.equal(view.getInt16(0, true), -32767);
  assert.equal(view.getInt16(2, true), -16383);
  assert.equal(view.getInt16(8, true), 32767);
});
