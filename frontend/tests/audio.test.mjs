import test from "node:test";
import assert from "node:assert/strict";
import { VoiceAudio } from "../src/audio.ts";

test("stop releases a microphone granted after navigation", async (t) => {
  let grant,
    requested,
    stopped = 0;
  const requestStarted = new Promise((resolve) => {
    requested = resolve;
  });
  const track = {
    stop() {
      stopped++;
    },
  };
  t.mock.method(globalThis, "fetch", () => {
    throw Error("unexpected network request");
  });
  const originalWindow = Object.getOwnPropertyDescriptor(globalThis, "window");
  const originalNavigator = Object.getOwnPropertyDescriptor(
    globalThis,
    "navigator",
  );
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { isSecureContext: true },
  });
  Object.defineProperty(globalThis, "navigator", {
    configurable: true,
    value: {
      mediaDevices: {
        getUserMedia() {
          requested();
          return new Promise((resolve) => {
            grant = resolve;
          });
        },
      },
    },
  });
  t.after(() => {
    if (originalWindow)
      Object.defineProperty(globalThis, "window", originalWindow);
    else delete globalThis.window;
    if (originalNavigator)
      Object.defineProperty(globalThis, "navigator", originalNavigator);
    else delete globalThis.navigator;
  });
  const audio = new VoiceAudio();
  audio.unlock = async () => {};
  const capture = audio.capture(() =>
    assert.fail("late stream produced audio"),
  );
  await requestStarted;
  audio.stop();
  grant({ getTracks: () => [track] });
  await assert.rejects(capture, { name: "AbortError" });
  assert.equal(stopped, 1);
  assert.equal(audio.stream, null);
});

test("a truncated PCM response stops already scheduled playback", async (t) => {
  let stops = 0;
  const audio = new VoiceAudio();
  audio.unlock = async () => {};
  audio.context = {
    currentTime: 0,
    destination: {},
    createBuffer: () => ({
      duration: 1,
      getChannelData: () => new Float32Array(1),
    }),
    createBufferSource: () => ({
      connect() {},
      start() {},
      stop() {
        stops++;
      },
    }),
  };
  t.mock.method(
    globalThis,
    "fetch",
    async () => new Response(new Uint8Array([0, 0, 1])),
  );
  await assert.rejects(
    audio.play("/speech", new AbortController().signal),
    /interrupted/,
  );
  assert.equal(stops, 1);
  assert.deepEqual(audio.speakers, []);
});
test("finishing inside the chunk callback cannot send the last PCM block twice", async (t) => {
  const audio = new VoiceAudio();
  const node = { connect() {}, disconnect() {} };
  t.mock.getter(globalThis, "navigator", () => ({
    mediaDevices: { getUserMedia: async () => ({ getTracks: () => [] }) },
  }));
  const oldWindow = Object.getOwnPropertyDescriptor(globalThis, "window");
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { isSecureContext: true },
  });
  t.after(() => {
    if (oldWindow) Object.defineProperty(globalThis, "window", oldWindow);
    else delete globalThis.window;
  });
  audio.unlock = async () => {};
  audio.context = {
    sampleRate: 16000,
    audioWorklet: {
      async addModule() {
        throw new Error("Module unavailable");
      },
    },
    createGain: () => ({ gain: {}, connect() {} }),
    createMediaStreamSource: () => node,
    createScriptProcessor: () => node,
    close: async () => {},
  };
  let count = 0;
  await audio.capture((bytes) => {
    count++;
    assert.equal(bytes.byteLength, 4094);
    assert.equal(audio.drain(), null);
  });
  audio.muted = false;
  node.onaudioprocess({
    inputBuffer: { getChannelData: () => new Float32Array(2048) },
  });
  assert.equal(count, 1);
  audio.stop();
});
