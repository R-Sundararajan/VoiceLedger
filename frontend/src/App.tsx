import { useEffect, useRef, useState } from "react";
import {
  ArrowDownLeft,
  ArrowRight,
  AudioLines,
  Check,
  CircleHelp,
  FileText,
  Keyboard,
  LoaderCircle,
  Mic,
  Square,
  Volume2,
  X,
  Wallet,
  BookOpen,
  SlidersHorizontal,
} from "lucide-react";
import { VoiceAudio } from "./audio";
import {
  ManualForm,
  LedgerList,
  InvoiceDetail,
  money,
  dateLabel,
  type Fields,
  type Data,
  type Detail,
  type Invoice,
} from "./LedgerViews";

type Draft = {
  id: string;
  version: number;
  state: string;
  data: Data;
  summary_token: string | null;
  totals: {
    outstanding_paise: number | null;
    margin_paise: number | null;
    net_cash_paise: number | null;
  };
};
type Record = Invoice;
type Integration = {
  provider: string;
  state: string;
  model?: string;
  percent?: number;
  file?: string;
};
type VoiceGuide = {
  label: string;
  job: string;
  correction: string;
  payment: string;
  confirm: string;
  cancel: string;
  repeat: string;
  dues: string;
};
function roleReady(boot: Bootstrap | null, role: string) {
  return ["ready", "configured"].includes(
    boot?.integrations?.[role]?.state || "",
  );
}
type Bootstrap = {
  public_demo: boolean;
  csrf_token?: string;
  draft: Draft | null;
  records: Record[];
  dues: Record[];
  integrations: { [key: string]: Integration };
  local?: { state: string; message?: string };
  language?: string;
  voice_languages?: { [code: string]: VoiceGuide };
  max_audio_seconds?: number;
  vad_silence_ms?: number;
};
type Result = {
  draft: Draft | null;
  operation?: { id: string; invoice_id?: string };
  dues?: Record[];
  response_text: string;
  response_kind: string;
  language: string;
  speech_id: string | null;
};
type Phase =
  | "idle"
  | "listening"
  | "processing"
  | "speaking"
  | "saving"
  | "saved"
  | "offline"
  | "error";
type VoiceTurn = {
  turn_id: string;
  draft_id: string | null;
  expected_version: number;
  language: string;
  summary_token?: string | null;
};
type SaveAttempt = {
  id: string;
  expected_version: number;
  summary_token: string;
  idempotency_key: string;
};
const pendingKey = "voiceledger.pending-confirmation";
function readAttempt(): SaveAttempt | null {
  try {
    return JSON.parse(sessionStorage.getItem(pendingKey) || "null");
  } catch {
    return null;
  }
}
function target(draft: Draft | null) {
  return { draft_id: draft?.id ?? null, expected_version: draft?.version ?? 0 };
}
const integrationLabels: { [state: string]: string } = {
  ready: "Ready",
  configured: "Configured",
  initializing: "Initializing",
  unavailable: "Unavailable",
  missing_key: "API key not set",
  disabled: "Disabled",
};
export default function App() {
  const [boot, setBoot] = useState<Bootstrap | null>(null),
    [draft, setDraft] = useState<Draft | null>(null);
  const [records, setRecords] = useState<Record[]>([]),
    [dues, setDues] = useState<Record[]>([]);
  const [voiceStep, setVoiceStep] = useState("");
  const [savedInvoiceId, setSavedInvoiceId] = useState<string | null>(null);
  const [tab, setTab] = useState("speak"),
    [phase, setPhase] = useState<Phase>("idle"),
    [language, setLanguage] = useState("ta-IN");
  const [text, setText] = useState(""),
    [entry, setEntry] = useState<"manual" | "message" | null>(null),
    [error, setError] = useState(""),
    [transcript, setTranscript] = useState("");
  const [response, setResponse] = useState(""),
    [showModels, setShowModels] = useState(false),
    [level, setLevel] = useState(0),
    [latest, setLatest] = useState<Result | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [attempt, setAttempt] = useState<SaveAttempt | null>(readAttempt);
  const messageField = useRef<HTMLTextAreaElement>(null);
  const mutation = useRef(false);
  const bootstrapRequest = useRef<Promise<Bootstrap> | null>(null);
  const audio = useRef(new VoiceAudio()),
    socket = useRef<WebSocket | null>(null),
    active = useRef(false),
    busy = useRef(false);
  const state = useRef({ draft, language, boot });
  const actionEpoch = useRef(0);
  state.current = { draft, language, boot };
  const silence = useRef({ start: 0, lastSpeech: 0, voiced: false }),
    cancelPlayback = useRef<AbortController | null>(null),
    pendingTurn = useRef<VoiceTurn | null>(null);
  const recording = useRef<{ chunks: ArrayBuffer[]; size: number } | null>(
    null,
  );
  const upload = useRef<AbortController | null>(null);
  const voiceSaveKey = useRef<string | null>(null);

  async function request(path: string, body?: object) {
    const result = await fetch(
      path,
      body
        ? {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": state.current.boot?.csrf_token || "",
            },
            body: JSON.stringify(body),
          }
        : undefined,
    );
    const data = await result.json().catch(() => null);
    if (!result.ok || data === null)
      throw Object.assign(
        new Error(
          data?.message || "The app could not respond. Try again shortly.",
        ),
        { status: result.status, code: data?.code },
      );
    return data;
  }
  async function refresh(epoch = actionEpoch.current) {
    const data = await request("/api/state");
    if (epoch !== actionEpoch.current) return;
    const previous = state.current.draft;
    if (
      previous?.id !== data.draft?.id ||
      previous?.version !== data.draft?.version
    ) {
      setLatest(null);
      setResponse("");
    }
    state.current.draft = data.draft;
    setDraft(data.draft);
    setRecords(data.records);
    setDues(data.dues);
  }
  async function bootstrap() {
    try {
      bootstrapRequest.current ??= request("/api/bootstrap");
      const data = await bootstrapRequest.current!;
      state.current.draft = data.draft;
      setBoot(data);
      setDraft(data.draft || null);
      setRecords(data.records || []);
      setDues(data.dues || []);
      const preferred = localStorage.getItem("voiceledger.input-language");
      if (preferred && data.voice_languages?.[preferred])
        setLanguage(preferred);
      else if (data.language) setLanguage(data.language);
      setPhase((old) => (old === "offline" ? "idle" : old));
    } catch (e) {
      setError((e as Error).message);
      setPhase(navigator.onLine ? "error" : "offline");
    } finally {
      bootstrapRequest.current = null;
    }
  }
  useEffect(() => {
    void bootstrap();
    const poll = setInterval(async () => {
      const current = state.current.boot;
      if (
        !current ||
        document.hidden ||
        !Object.values(current.integrations).some((i) => i.provider === "local")
      )
        return;
      try {
        const data = await request("/api/capabilities");
        setBoot((old) => (old ? { ...old, ...data } : old));
      } catch {
        /* Bootstrap or reconnection can recover. */
      }
    }, 6000);
    return () => {
      clearInterval(poll);
      stop();
    };
  }, []);
  useEffect(() => {
    const hidden = () => {
      if (document.hidden && (active.current || cancelPlayback.current)) {
        stop();
        setError(
          "The microphone paused because the app went into the background. Tap to resume.",
        );
      }
    };
    const offline = () => {
      stop();
      setPhase("offline");
      setError(
        "Connection lost. Reconnect and review the card before continuing.",
      );
    };
    const reconnect = () => {
      void bootstrap();
      setError(
        "Reconnected. Review the current draft or check your last save.",
      );
    };
    window.addEventListener("online", reconnect);
    window.addEventListener("pagehide", stop);
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("offline", offline);
    return () => {
      window.removeEventListener("online", reconnect);
      window.removeEventListener("pagehide", stop);
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("offline", offline);
    };
  }, []);

  const missingInterpreterKey =
    boot?.integrations?.nlu?.state === "missing_key";
  const missingVoiceInputKey =
    boot?.integrations?.stt?.state === "missing_key" || missingInterpreterKey;
  const connected = boot !== null;
  useEffect(() => {
    if (connected && missingVoiceInputKey) setEntry("manual");
  }, [connected, missingVoiceInputKey]);

  const inputReady = roleReady(boot, "stt") && roleReady(boot, "nlu");
  const guide = boot?.voice_languages?.[language];
  const working = ["processing", "speaking", "saving"].includes(phase);
  const blocked = working || !!attempt || !boot;
  const saved = savedInvoiceId
    ? records.find((r) => r.invoice_id === savedInvoiceId)
    : undefined;
  function openMessage() {
    stop();
    setEntry("message");
    setError("");
  }
  const shown = draft?.data || saved;
  const due = draft ? draft.totals.outstanding_paise : saved?.outstanding_paise;
  function stop() {
    actionEpoch.current += 1;
    active.current = false;
    busy.current = false;
    pendingTurn.current = null;
    cancelPlayback.current?.abort();
    cancelPlayback.current = null;
    recording.current = null;
    upload.current?.abort();
    upload.current = null;
    audio.current.stop();
    socket.current?.close();
    socket.current = null;
    setLevel(0);
    setVoiceStep("");
    setPhase("idle");
  }
  function beginTurn() {
    if (
      !active.current ||
      (!recording.current && socket.current?.readyState !== WebSocket.OPEN)
    )
      return;
    silence.current = {
      start: performance.now(),
      lastSpeech: performance.now(),
      voiced: false,
    };
    const current = state.current.draft;
    const header = {
      turn_id: crypto.randomUUID(),
      ...target(current),
      language: state.current.language,
      summary_token: current?.summary_token,
    };
    voiceSaveKey.current = current?.summary_token ? header.turn_id : null;
    if (!recording.current)
      socket.current?.send(JSON.stringify({ type: "begin", ...header }));
    pendingTurn.current = header;
    audio.current.muted = false;
    busy.current = false;
    setPhase("listening");
    setTranscript("");
  }
  function finishTurn() {
    if (busy.current || !pendingTurn.current) return;
    audio.current.muted = true;
    busy.current = true;
    const header = pendingTurn.current;
    pendingTurn.current = null;
    setVoiceStep("Transcribing your words");
    setPhase("processing");
    setLevel(0);
    const tail = audio.current.drain();
    if (recording.current) {
      const { chunks } = recording.current;
      if (tail) chunks.push(tail);
      recording.current = { chunks: [], size: 0 };
      void submitRecording(
        header,
        new Blob(chunks, { type: "application/octet-stream" }),
        actionEpoch.current,
      );
      return;
    }
    if (tail) socket.current?.send(tail);
    socket.current?.send(JSON.stringify({ type: "end" }));
  }
  async function submitRecording(header: VoiceTurn, body: Blob, epoch: number) {
    try {
      upload.current = new AbortController();
      const res = await fetch(
        "/api/transcriptions?language=" + encodeURIComponent(header.language),
        {
          method: "POST",
          headers: { "X-CSRF-Token": state.current.boot?.csrf_token || "" },
          body,
          signal: upload.current.signal,
        },
      );
      if (epoch !== actionEpoch.current) return;
      if (res.status === 404 || res.status === 405)
        throw new Error(
          "Voice connection failed. Rebuild the app service for HTTP voice input, or use Type instead.",
        );
      const data = await res.json();
      if (!res.ok)
        throw new Error(data.message || "Unable to transcribe this recording.");
      if (epoch !== actionEpoch.current) return;
      setTranscript(data.text);
      setVoiceStep("Updating your card");
      const result = await request("/api/turns", {
        ...header,
        text: data.text,
      });
      if (epoch !== actionEpoch.current) {
        await refresh();
        return;
      }
      voiceSaveKey.current = null;
      await handleResult(result, epoch);
    } catch (e) {
      if (epoch !== actionEpoch.current) return;
      stop();
      setError((e as Error).message);
      setPhase("error");
      if (header.summary_token) await checkTurnSave(header.turn_id);
      await refresh().catch(() => {});
    }
  }
  async function handleResult(result: Result, epoch = actionEpoch.current) {
    if (epoch !== actionEpoch.current) return;
    const current = result.operation ? null : result.draft;
    state.current.draft = current;
    setDraft(current);
    setResponse(result.response_text);
    setLatest(result);
    if (result.response_kind === "summary" || result.operation)
      setEntry(null);
    if (result.dues) {
      const wasSpeaking = active.current;
      stop();
      setDues(result.dues);
      setTab("dues");
      if (wasSpeaking) await speak(result);
      return;
    }
    if (result.operation) {
      setSavedInvoiceId(result.operation.invoice_id || null);
      setPhase("saved");
      await refresh(epoch).catch(() =>
        setError("Saved. Reconnect to refresh the invoice list."),
      );
    } else {
      setSavedInvoiceId(null);
    }
    if (epoch !== actionEpoch.current) return;
    if (!active.current) {
      setPhase(result.operation ? "saved" : "idle");
      return;
    }
    await speak(result, epoch);
  }
  async function speak(result: Result, epoch = actionEpoch.current) {
    if (!result.speech_id || !roleReady(state.current.boot, "tts")) {
      stop();
      setPhase(result.operation ? "saved" : "idle");
      setError(
        result.operation
          ? "Saved to your ledger. Speech playback is unavailable."
          : "Read the reply on your card. Tap the microphone to continue.",
      );
      return;
    }
    setPhase("speaking");
    audio.current.muted = true;
    try {
      cancelPlayback.current = new AbortController();
      await audio.current.play(
        `/api/speech/${result.speech_id}`,
        cancelPlayback.current.signal,
      );
      await new Promise((resolve) => setTimeout(resolve, 350));
      if (epoch !== actionEpoch.current) return;
      cancelPlayback.current = null;
      if (active.current) beginTurn();
      else setPhase(result.operation ? "saved" : "idle");
    } catch (e) {
      if (epoch === actionEpoch.current && (e as Error).name !== "AbortError") {
        stop();
        setPhase(result.operation ? "saved" : "idle");
        setError(
          result.operation
            ? "Saved to your ledger. Speech playback is unavailable."
            : (e as Error).message,
        );
      }
    }
  }
  async function start() {
    setError("");
    if (active.current) {
      if (phase === "listening") finishTurn();
      else stop();
      return;
    }
    if (!inputReady) {
      setShowModels(true);
      setError(
        "Voice input needs speech recognition and the interpreter. Check their status above or use Type instead.",
      );
      setEntry("manual");
      return;
    }
    if (mutation.current || working || attempt || !boot) return;
    setEntry(null);
    const epoch = ++actionEpoch.current;
    setVoiceStep("Opening microphone");
    const device = new VoiceAudio();
    audio.current = device;
    active.current = true;
    setPhase("processing");
    try {
      await device.capture((chunk, rms) => {
        if (
          !active.current ||
          busy.current ||
          (!recording.current && socket.current?.readyState !== WebSocket.OPEN)
        )
          return;
        if (socket.current && socket.current.bufferedAmount > 512000) {
          stop();
          setError(
            "The connection is too slow. Reconnect and try a shorter utterance.",
          );
          return;
        }
        const capture = recording.current;
        if (capture) {
          const remaining =
            (state.current.boot?.max_audio_seconds || 20) * 32000 -
            capture.size;
          const bounded =
            remaining >= chunk.byteLength ? chunk : chunk.slice(0, remaining);
          capture.chunks.push(bounded);
          capture.size += bounded.byteLength;
          if (remaining <= chunk.byteLength) {
            finishTurn();
            return;
          }
        } else socket.current?.send(chunk);
        setLevel(Math.min(1, rms * 14));
        const now = performance.now(),
          s = silence.current;
        if (rms > 0.008) {
          s.voiced = true;
          s.lastSpeech = now;
        }
        if (
          (s.voiced &&
            now - s.lastSpeech > (state.current.boot?.vad_silence_ms || 800) &&
            now - s.start > 700) ||
          now - s.start >
            (state.current.boot?.max_audio_seconds || 20) * 1000 - 250
        ) {
          if (!s.voiced) {
            stop();
            setError(
              "No speech detected. Check your selected microphone and try again, or choose Type instead.",
            );
          } else finishTurn();
        }
      });
      if (epoch !== actionEpoch.current) {
        device.stop();
        return;
      }
      const ws = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/voice`,
      );
      socket.current = ws;
      active.current = true;
      let established = false;
      const handshakeTimer = window.setTimeout(() => useHttpRecording(), 8000);
      function useHttpRecording() {
        if (
          epoch !== actionEpoch.current ||
          established ||
          socket.current !== ws
        )
          return false;
        window.clearTimeout(handshakeTimer);
        socket.current = null;
        ws.onclose = ws.onerror = ws.onmessage = ws.onopen = null;
        ws.close();
        recording.current = { chunks: [], size: 0 };
        beginTurn();
        return true;
      }
      ws.onopen = () =>
        ws.send(JSON.stringify({ csrf_token: state.current.boot?.csrf_token }));
      ws.onmessage = (event) => {
        if (epoch !== actionEpoch.current) return;
        const data = JSON.parse(event.data);
        if (data.type === "ready") {
          window.clearTimeout(handshakeTimer);
          established = true;
          beginTurn();
        }
        if (data.type === "processing") setPhase("processing");
        if (data.type === "transcript") {
          setTranscript(data.text);
          setVoiceStep("Updating your card");
        }
        if (data.type === "result") {
          voiceSaveKey.current = null;
          void handleResult(data, epoch);
        }
        if (data.type === "error") {
          stop();
          setPhase("error");
          setError(data.message);
          void refresh().catch(() =>
            setError("Reconnect to check the current ledger."),
          );
        }
      };
      ws.onerror = () => {
        if (useHttpRecording()) return;
        if (epoch !== actionEpoch.current) return;
        stop();
        setPhase("error");
        setError("Voice connection failed. Check your connection and retry.");
      };
      ws.onclose = () => {
        if (useHttpRecording()) return;
        if (epoch === actionEpoch.current && active.current) {
          stop();
          if (voiceSaveKey.current) void checkTurnSave(voiceSaveKey.current);
          setError(
            "Voice session interrupted. Review the card, then tap to reconnect.",
          );
          void refresh().catch(() =>
            setError("Reconnect to check the current ledger."),
          );
        }
      };
    } catch (e) {
      if (epoch !== actionEpoch.current) {
        device.stop();
        return;
      }
      stop();
      setEntry("manual");
      setError(
        (e as Error).name === "NotAllowedError"
          ? "Microphone permission was denied. Allow access in your browser settings, or use text recovery."
          : (e as Error).message,
      );
      setPhase("error");
    }
  }
  async function sendText() {
    if (!text.trim() || blocked || mutation.current) return;
    mutation.current = true;
    stop();
    const epoch = actionEpoch.current;
    setError("");
    setPhase("processing");
    const current = state.current.draft,
      body = {
        text,
        turn_id: crypto.randomUUID(),
        ...target(current),
        language,
        summary_token: current?.summary_token,
      };
    pendingTurn.current = body;
    try {
      const result = await request("/api/turns", body);
      if (epoch !== actionEpoch.current) {
        await refresh();
        return;
      }
      setTranscript(text);
      setText("");
      pendingTurn.current = null;
      await handleResult(result, epoch);
      messageField.current?.focus();
    } catch (e) {
      if (epoch !== actionEpoch.current) return;
      setError((e as Error).message);
      setPhase("error");
      if (current?.summary_token) {
        await checkTurnSave(body.turn_id);
      }
      await refresh().catch(() => {});
    } finally {
      mutation.current = false;
    }
  }
  async function checkTurnSave(key: string) {
    try {
      const operation = await request(`/api/operations/${key}`);
      finishSave(operation.invoice_id);
    } catch (e) {
      if ((e as { status?: number }).status !== 404) {
        setError(
          "Connection interrupted. Check Saved jobs after reconnecting before recording this receipt again.",
        );
      }
    }
  }
  function finishSave(invoiceId: string) {
    sessionStorage.removeItem(pendingKey);
    setAttempt(null);
    setSavedInvoiceId(invoiceId);
    state.current.draft = null;
    setDraft(null);
    setPhase("saved");
    setResponse("Saved to your ledger.");
    setEntry(null);
    setLatest(null);
    setError("");
  }
  async function confirm() {
    if (mutation.current || (!attempt && !draft?.summary_token)) return;
    const pending = attempt ?? {
      id: draft!.id,
      expected_version: draft!.version,
      summary_token: draft!.summary_token!,
      idempotency_key: crypto.randomUUID(),
    };
    mutation.current = true;
    stop();
    setPhase("saving");
    setError("");
    try {
      sessionStorage.setItem(pendingKey, JSON.stringify(pending));
      setAttempt(pending);
      const { id, ...body } = pending;
      const result = await request(`/api/drafts/${id}/confirm`, body);
      finishSave(result.operation.invoice_id);
      setRecords(result.records);
      setDues(result.dues);
      setDraft(result.draft);
    } catch (e) {
      const failure = e as Error & { status?: number };
      try {
        const result = await request(
          `/api/operations/${pending.idempotency_key}`,
        );
        finishSave(result.invoice_id);
      } catch (lookup) {
        if (
          (lookup as { status?: number }).status === 404 &&
          failure.status &&
          failure.status < 500
        ) {
          sessionStorage.removeItem(pendingKey);
          setAttempt(null);
          setError(failure.message + " Edit or review the draft again.");
        } else {
          setError(
            "Save status unknown. Reconnect and retry this same confirmation.",
          );
        }
        setPhase("error");
      }
      await refresh().catch(() => {});
    } finally {
      mutation.current = false;
    }
  }
  async function manual(fields: Fields, invoice?: Invoice) {
    if (mutation.current || attempt || !boot) return;
    if (invoice && draft) {
      stop();
      setTab("speak");
      setError("Finish or cancel the current draft before starting a payment.");
      return;
    }
    mutation.current = true;
    stop();
    setPhase("processing");
    setError("");
    try {
      const result: Result = await request("/api/drafts/manual", {
        ...target(state.current.draft),
        fields,
        invoice_id: invoice?.invoice_id,
        language,
      });
      await handleResult(result);
      setTab("speak");
      setDetail(null);
      setTranscript("");
      setText("");
      setEntry(
        (invoice && !inputReady) ||
          (!invoice && result.draft?.state !== "awaiting_confirmation")
          ? "manual"
          : null,
      );
      if (invoice && result.speech_id && roleReady(boot, "tts"))
        await speak(result);
    } catch (e) {
      setError((e as Error).message);
      setPhase("error");
      await refresh().catch(() => {});
    } finally {
      mutation.current = false;
    }
  }
  async function cancel() {
    if (mutation.current || attempt) return;
    const current = state.current.draft;
    const processingVoice = active.current && busy.current;
    stop();
    mutation.current = true;
    try {
      if (current) await request("/api/drafts/cancel", target(current));
      await refresh();
      setResponse(
        current
          ? "Draft cancelled."
          : processingVoice
            ? "Session stopped. A submitted turn may still finish. Reopen Record to review it."
            : "Session stopped.",
      );
      setEntry(null);
      setLatest(null);
      setTranscript("");
      setText("");
      setSavedInvoiceId(null);
      setError("");
    } catch (e) {
      setError((e as Error).message);
      await refresh().catch(() => {});
    } finally {
      mutation.current = false;
    }
  }
  function navigate(next: string) {
    if (mutation.current) return;
    stop();
    setEntry(null);
    setText("");
    setTab(next);
    setDetail(null);
    setError("");
    if (boot)
      void refresh().catch(() => setError("Reconnect to refresh your ledger."));
  }
  async function openInvoice(invoice: Invoice) {
    const epoch = ++actionEpoch.current;
    try {
      const result = await request(`/api/invoices/${invoice.invoice_id}`);
      if (epoch === actionEpoch.current) setDetail(result);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const payment = draft?.data.kind === "payment";
  const readyToConfirm = draft?.state === "awaiting_confirmation";
  const screen =
    tab === "dues"
      ? "Money to collect"
      : tab === "records"
        ? "Saved jobs"
        : payment
          ? "Record payment"
          : "Record a job";
  const phaseText = {
    idle: readyToConfirm ? "Ready to confirm" : "Microphone off",
    listening: "Listening",
    processing: "Processing",
    speaking: "Speaking",
    saving: "Saving",
    saved: "Saved",
    offline: "Offline",
    error: "Needs attention",
  }[phase];
  const tabs = [
    { key: "speak", name: "Record", Icon: Mic },
    { key: "dues", name: "Collect", Icon: Wallet },
    { key: "records", name: "Saved jobs", Icon: BookOpen },
  ];
  return (
    <div className="app">
      <header className="mast">
        <div className="mast-inner">
          <a className="brand" href="/">
            <span>
              <AudioLines />
            </span>
            VoiceLedger
          </a>
          <nav aria-label="Workspace">
            {tabs.map(({ key, name, Icon }) => (
              <button
                key={key}
                aria-current={tab === key ? "page" : undefined}
                onClick={() => navigate(key)}
              >
                <Icon size={17} />
                {name}
              </button>
            ))}
          </nav>
          <button
            className="connection"
            aria-expanded={showModels}
            onClick={() => setShowModels(!showModels)}
          >
            <i className={inputReady ? "ready" : ""} />
            {!boot ? "Connecting" : inputReady ? "Voice ready" : "Voice status"}
            <SlidersHorizontal size={14} />
          </button>
        </div>
      </header>
      <main>
        {showModels && (
          <section className="paper model-panel">
            <div className="section-head">
              <h2>Voice services</h2>
              <button
                aria-label="Close voice services"
                onClick={() => setShowModels(false)}
              >
                <X size={16} />
              </button>
            </div>
            {["stt", "nlu", "tts"].map((role, i) => (
              <p key={role}>
                <span>
                  {["Speech recognition", "Interpreter", "Speech playback"][i]}
                </span>
                <strong>
                  {boot?.integrations?.[role]?.provider} ·{" "}
                  {integrationLabels[boot?.integrations?.[role]?.state || ""] ||
                    boot?.integrations?.[role]?.state ||
                    "Connecting"}
                </strong>
              </p>
            ))}
          </section>
        )}
        {boot?.public_demo && (
          <p className="demo-notice">
            Public demo workspace. Please use fictional information.
          </p>
        )}
        <div className="page-title">
          <div>
            <p className="label">
              <span className="rule" />
              Field ledger
            </p>
            <h1>{screen}</h1>
          </div>
          <span className="dateline">
            {new Intl.DateTimeFormat("en-IN", {
              weekday: "short",
              day: "numeric",
              month: "long",
              timeZone: "Asia/Kolkata",
            }).format(new Date())}
          </span>
        </div>
        {error && (
          <div role="alert" className="error">
            <CircleHelp size={18} />
            <span>{error}</span>
            <button aria-label="Dismiss message" onClick={() => setError("")}>
              <X size={16} />
            </button>
          </div>
        )}
        {!boot && error && (
          <button onClick={() => void bootstrap()}>Reconnect</button>
        )}
        {attempt && (
          <div className="notice" role="status">
            Confirmation pending{" "}
            <button
              disabled={phase === "saving"}
              onClick={() => void confirm()}
            >
              Retry same save
            </button>
          </div>
        )}
        {tab === "speak" ? (
          <>
            <div className="workspace">
              <div className="capture-column">
                <section
                  className={`capture phase-${phase} ${readyToConfirm ? "reviewing" : ""}`}
                >
                  <div className="capture-head">
                    <span className="status" role="status">
                      <i />
                      {phaseText}
                    </span>
                    <select
                      aria-label="Voice input language"
                      value={language}
                      onChange={(e) => {
                        stop();
                        localStorage.setItem(
                          "voiceledger.input-language",
                          e.target.value,
                        );
                        setLanguage(e.target.value);
                      }}
                    >
                      {Object.entries(
                        boot?.voice_languages ?? {
                          "ta-IN": { label: "தமிழ் · Tamil" },
                          "en-IN": { label: "English" },
                        },
                      ).map(([code, item]) => (
                        <option key={code} value={code}>
                          {item.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="console">
                    <div
                      className="mic-frame"
                      style={
                        {
                          "--level": phase === "listening" ? level : 0,
                        } as React.CSSProperties
                      }
                    >
                      <button
                        className="mic"
                        aria-label={
                          phase === "listening"
                            ? "Finish utterance"
                            : "Start microphone"
                        }
                        onClick={() => void start()}
                        disabled={
                          (!active.current &&
                            (blocked || missingVoiceInputKey)) ||
                          phase === "speaking"
                        }
                      >
                        {phase === "listening" ? (
                          <AudioLines />
                        ) : phase === "speaking" ? (
                          <Volume2 />
                        ) : working ? (
                          <LoaderCircle />
                        ) : (
                          <Mic />
                        )}
                      </button>
                    </div>
                    <h2>
                      {phase === "listening"
                        ? "Listening"
                        : phase === "speaking"
                          ? "Reading your card"
                          : phase === "processing"
                            ? "Preparing your card"
                            : readyToConfirm
                              ? "Review your draft"
                              : payment
                                ? "Record this receipt"
                                : missingVoiceInputKey
                                  ? "Enter job details"
                                  : "Tap to speak"}
                    </h2>
                    <p>
                      {payment
                        ? [draft?.data.customer, draft?.data.service]
                            .filter(Boolean)
                            .join(" · ")
                        : readyToConfirm
                          ? "Check the details before you save."
                          : missingVoiceInputKey
                            ? `Voice AI unavailable. API key not set. ${
                                entry
                                  ? "Enter the details below."
                                  : "Choose Type instead or Use Wispr Flow."
                              }`
                            : "Say who you worked for, what you did and what they paid."}
                    </p>
                  </div>
                  {guide && !missingVoiceInputKey && (
                    <div className="voice-guide">
                      <span>
                        {draft && !readyToConfirm && response
                          ? "Current question"
                          : "Try saying"}
                      </span>
                      <p lang={language} dir="auto">
                        {draft && !readyToConfirm && response
                          ? response
                          : "“" +
                            (readyToConfirm
                              ? guide.confirm
                              : payment
                                ? guide.payment
                                : draft
                                  ? guide.correction
                                  : guide.job) +
                            "”"}
                      </p>
                      <details>
                        <summary>More voice commands</summary>
                        <p>
                          Wait for Listening. Pause after each answer, or tap
                          the microphone to finish. Review the latest amounts
                          before confirming.
                        </p>
                        <dl>
                          {[
                            ["Start a job", guide.job],
                            ["Correct the bill", guide.correction],
                            [
                              "Record a receipt on a selected invoice",
                              guide.payment,
                            ],
                            ["Check dues", guide.dues],
                            ["Repeat the card", guide.repeat],
                            ["Confirm this summary", guide.confirm],
                            ["Cancel the draft", guide.cancel],
                          ].map(([label, example]) => (
                            <div key={label}>
                              <dt>{label}</dt>
                              <dd lang={language} dir="auto">
                                {example}
                              </dd>
                            </div>
                          ))}
                        </dl>
                      </details>
                      {language !== "ta-IN" && language !== "en-IN" && (
                        <small>
                          Speak in {guide.label.split(" · ").pop()}. Replies are
                          in English.
                        </small>
                      )}
                    </div>
                  )}
                  <div className="console-foot">
                    <button
                      disabled={mutation.current || !!attempt || !boot}
                      aria-expanded={entry === "manual"}
                      onClick={() => {
                        stop();
                        setEntry(entry === "manual" ? null : "manual");
                      }}
                    >
                      <Keyboard size={17} />{" "}
                      {entry === "manual" ? "Close entry" : "Type instead"}
                    </button>
                    <button
                      disabled={blocked}
                      aria-expanded={entry === "message"}
                      onClick={() => {
                        if (entry === "message") setEntry(null);
                        else openMessage();
                      }}
                    >
                      <AudioLines size={17} />
                      {entry === "message" ? "Close dictation" : "Use Wispr Flow"}
                    </button>
                    {(active.current || phase === "speaking") && (
                      <button onClick={stop}>
                        <Square size={14} /> Stop
                      </button>
                    )}
                    {(active.current || draft) && (
                      <button
                        disabled={mutation.current || !!attempt}
                        onClick={() => void cancel()}
                      >
                        <X size={15} /> Cancel
                      </button>
                    )}
                  </div>
                </section>
                {entry && (
                  <section className="paper entry" hidden={entry === "message" && !missingInterpreterKey}>
                    {entry === "message" && missingInterpreterKey && (
                      <p>Use your Wispr Flow shortcut in each field, then review the details.</p>
                    )}
                    <ManualForm
                      key={`${draft?.id}-${draft?.version}`}
                      focusFirst={entry === "message" && missingInterpreterKey}
                      data={draft?.data}
                      disabled={blocked}
                      onReview={(fields) => void manual(fields)}
                    />
                    {entry === "manual" && !missingInterpreterKey && (
                      <button onClick={openMessage} disabled={blocked}>
                        Type a conversation turn
                      </button>
                    )}
                  </section>
                )}
                {entry === "message" && !missingInterpreterKey && (
                  <form className="paper entry dictation" onSubmit={(e) => {
                    e.preventDefault();
                    void sendText();
                  }}>
                    <label htmlFor="flow-message">Type or dictate a message</label>
                    <p id="flow-help">
                      Use your Wispr Flow shortcut or mobile dictation control.
                      On Windows, hold Ctrl + Win while speaking, then release.
                      Review the words before sending.
                    </p>
                    <textarea
                      id="flow-message"
                      ref={messageField}
                      aria-describedby="flow-help"
                      autoFocus
                      dir="auto"
                      lang={language}
                      value={text}
                      readOnly={blocked}
                      maxLength={2000}
                      placeholder={payment ? guide?.payment : draft ? guide?.correction : guide?.job}
                      onChange={(e) => setText(e.target.value)}
                    />
                    <button disabled={blocked || !text.trim()}>Send message</button>
                  </form>
                )}
                {(response || transcript) && (
                  <section className="paper reply" aria-live="polite">
                    {transcript && (
                      <p>
                        <strong>You</strong> {transcript}
                      </p>
                    )}
                    {response && <p>{response}</p>}
                    {latest?.speech_id && (
                      <button
                        disabled={
                          blocked ||
                          active.current ||
                          !(
                            boot?.integrations?.tts &&
                            ["configured", "ready"].includes(
                              boot.integrations.tts.state,
                            )
                          )
                        }
                        onClick={() => void speak(latest)}
                      >
                        <Volume2 size={15} /> Hear again
                      </button>
                    )}
                  </section>
                )}
              </div>
              <section className="paper card">
                <div className="section-head">
                  <h2>
                    <FileText size={19} />
                    {payment ? "Payment card" : "Job card"}
                  </h2>
                  <span className="chip">
                    {saved && !draft ? "Saved" : draft ? "Draft" : "Preview"}
                  </span>
                </div>
                <div className="identity">
                  <span className="label">Customer</span>
                  <h3>{shown?.customer || "Customer name"}</h3>
                  <p>{shown?.service || "Work completed"}</p>
                  {payment && draft?.data.invoice_id && (
                    <small>
                      #{draft.data.invoice_id.slice(0, 8)} ·{" "}
                      {dateLabel(draft.data.completed_date)}
                    </small>
                  )}
                </div>
                <dl>
                  {payment && (
                    <div>
                      <dt>Original bill</dt>
                      <dd>{money(shown?.invoice_billed_paise)}</dd>
                    </div>
                  )}
                  <div>
                    <dt>{payment ? "Balance before receipt" : "Bill"}</dt>
                    <dd>
                      {money(
                        payment
                          ? shown?.invoice_due_paise
                          : shown?.billed_paise,
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt>{payment ? "This receipt" : "Received"}</dt>
                    <dd>{money(shown?.received_paise)}</dd>
                  </div>
                  <div className="balance">
                    <dt>
                      {payment ? "Due after receipt" : "Still to collect"}
                    </dt>
                    <dd>{money(due)}</dd>
                  </div>
                </dl>
                {shown?.collection_date && (
                  <p>Collect on {dateLabel(shown.collection_date)}</p>
                )}
                {shown?.material_paise != null && (
                  <p>
                    Materials {money(shown.material_paise)} · Paid{" "}
                    {money(shown.material_paid_paise)}
                  </p>
                )}
                {draft?.data.choices?.map((c, i) => (
                  <button
                    key={c.id}
                    disabled={blocked}
                    onClick={() => void manual({ choice: String(i + 1) })}
                  >
                    {i + 1}. {c.label}
                  </button>
                ))}
                {readyToConfirm && !entry ? (
                  <button
                    className="primary"
                    disabled={blocked}
                    onClick={() => void confirm()}
                  >
                    <Check size={17} /> Confirm and save
                  </button>
                ) : (
                  <p className="card-note">
                    <FileText size={15} />
                    {saved && !draft
                      ? "Saved to your ledger"
                      : "Review and confirm before saving."}
                  </p>
                )}
                {draft && (
                  <button
                    className="link"
                    disabled={blocked}
                    onClick={() => {
                      stop();
                      setEntry("manual");
                    }}
                  >
                    Edit details
                  </button>
                )}
                {saved && !draft && (
                  <button
                    onClick={() => {
                      navigate("records");
                      void openInvoice(saved);
                    }}
                  >
                    View saved invoice <ArrowRight size={15} />
                  </button>
                )}
              </section>
            </div>
            <div className="jump-grid">
              {[
                {
                  key: "dues",
                  name: "Money to collect",
                  count: dues.length,
                  unit: "open invoices",
                  Icon: ArrowDownLeft,
                },
                {
                  key: "records",
                  name: "Saved jobs",
                  count: records.length,
                  unit: "confirmed jobs",
                  Icon: BookOpen,
                },
              ].map(({ key, name, count, unit, Icon }) => (
                <button
                  key={key}
                  className="jump"
                  onClick={() => navigate(key)}
                >
                  <span className="tile-icon">
                    <Icon size={22} />
                  </span>
                  <span>
                    <strong>{name}</strong>
                    <small>
                      {boot ? count + " " + unit : "Loading ledger"}
                    </small>
                  </span>
                  <ArrowRight size={19} />
                </button>
              ))}
            </div>
          </>
        ) : detail && tab === "records" ? (
          <InvoiceDetail
            item={detail}
            close={() => setDetail(null)}
            pay={() => void manual({}, detail)}
            disabled={blocked}
          />
        ) : (
          <LedgerList
            key={tab}
            collection={tab === "dues"}
            rows={tab === "dues" ? dues : records}
            pay={(r) => void manual({}, r)}
            detail={(r) => void openInvoice(r)}
            disabled={blocked}
          />
        )}
      </main>
    </div>
  );
}
