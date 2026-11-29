import { useEffect, useRef, useState } from "react";
import {
  ArrowDownLeft,
  ArrowRight,
  AudioLines,
  Check,
  CheckCheck,
  ChevronDown,
  CircleHelp,
  Clock3,
  FileText,
  Headphones,
  IndianRupee,
  Keyboard,
  LoaderCircle,
  Mic,
  MoreHorizontal,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Square,
  Volume2,
  X,
} from "lucide-react";
import { VoiceAudio } from "./audio";

type Data = {
  kind?: string;
  customer?: string;
  service?: string;
  billed_paise?: number;
  received_paise?: number;
  material_paise?: number;
  material_paid_paise?: number;
  method?: string;
  collection_date?: string;
  invoice_due_paise?: number;
  choices?: { id: string; label: string }[];
};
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
type Record = Data & {
  invoice_id: string;
  job_id: string;
  outstanding_paise: number;
  margin_paise: number | null;
  net_cash_paise: number | null;
  reminder_state: string | null;
};
type Integration = {
  provider: string;
  state: string;
  model?: string;
  percent?: number;
  file?: string;
};
type Bootstrap = {
  authenticated: boolean;
  login_required?: boolean;
  csrf_token?: string;
  draft: Draft | null;
  records: Record[];
  dues: Record[];
  integrations: { [key: string]: Integration };
  local?: { state: string; message?: string };
  language?: string;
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
  speech_id: string;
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
const formatMoney = (value: number | undefined | null) =>
  value == null
    ? "—"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: value % 100 ? 2 : 0,
      }).format(value / 100);

export default function App() {
  const [boot, setBoot] = useState<Bootstrap | null>(null),
    [draft, setDraft] = useState<Draft | null>(null);
  const [records, setRecords] = useState<Record[]>([]),
    [dues, setDues] = useState<Record[]>([]);
  const [savedInvoiceId, setSavedInvoiceId] = useState<string | null>(null);
  const [tab, setTab] = useState("speak"),
    [phase, setPhase] = useState<Phase>("idle"),
    [language, setLanguage] = useState("ta-IN");
  const [text, setText] = useState(""),
    [showText, setShowText] = useState(false),
    [error, setError] = useState(""),
    [transcript, setTranscript] = useState("");
  const [response, setResponse] = useState(""),
    [showModels, setShowModels] = useState(false),
    [token, setToken] = useState(""),
    [level, setLevel] = useState(0),
    [latest, setLatest] = useState<Result | null>(null);
  const audio = useRef(new VoiceAudio()),
    socket = useRef<WebSocket | null>(null),
    active = useRef(false),
    busy = useRef(false);
  const state = useRef({ draft, language, boot });
  const actionEpoch = useRef(0);
  state.current = { draft, language, boot };
  const silence = useRef({ start: 0, lastSpeech: 0, voiced: false }),
    cancelPlayback = useRef<AbortController | null>(null),
    pendingTurn = useRef<object | null>(null);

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
    const data = await result.json();
    if (!result.ok)
      throw new Error(data.message || "Unable to complete the request.");
    return data;
  }
  async function refresh() {
    const data = await request("/api/state");
    setDraft(data.draft);
    setRecords(data.records);
    setDues(data.dues);
  }
  async function bootstrap() {
    try {
      const data = await request("/api/bootstrap");
      setBoot(data);
      setDraft(data.draft || null);
      setRecords(data.records || []);
      setDues(data.dues || []);
      if (data.language) setLanguage(data.language);
    } catch (e) {
      setError((e as Error).message);
      setPhase(navigator.onLine ? "error" : "offline");
    }
  }
  useEffect(() => {
    void bootstrap();
    const poll = setInterval(async () => {
      try {
        const data = await request("/api/capabilities");
        setBoot((old) => (old ? { ...old, ...data } : old));
      } catch {
        /* Initial sign-in or reconnection will recover. */
      }
    }, 6000);
    return () => {
      clearInterval(poll);
      stop();
    };
  }, []);
  useEffect(() => {
    const hidden = () => {
      if (document.hidden && active.current) {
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
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("offline", offline);
    return () => {
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("offline", offline);
    };
  }, []);

  const allReady =
    boot &&
    Object.values(boot.integrations || {}).every((i) =>
      ["ready", "configured"].includes(i.state),
    ) &&
    (!Object.values(boot.integrations || {}).some(
      (i) => i.provider === "local",
    ) ||
      boot.local?.state === "ready");
  const inProgress = !!draft && draft.state !== "saved",
    saving = phase === "saving",
    working = ["processing", "speaking", "saving"].includes(phase);
  const shown =
      draft?.data ||
      (savedInvoiceId
        ? records.find((r) => r.invoice_id === savedInvoiceId)
        : phase === "saved"
          ? records[0]
          : null),
    displayTotals = draft?.totals || (shown as Record | null);
  const showSaved = !!shown && !draft;

  function stop() {
    actionEpoch.current += 1;
    active.current = false;
    busy.current = false;
    pendingTurn.current = null;
    cancelPlayback.current?.abort();
    audio.current.stop();
    socket.current?.close();
    socket.current = null;
    setLevel(0);
    setPhase("idle");
  }
  function beginTurn() {
    if (
      !active.current ||
      !socket.current ||
      socket.current.readyState !== WebSocket.OPEN
    )
      return;
    silence.current = {
      start: performance.now(),
      lastSpeech: performance.now(),
      voiced: false,
    };
    const current = state.current.draft;
    const header = {
      type: "begin",
      turn_id: crypto.randomUUID(),
      expected_version:
        current && current.state !== "saved" ? current.version : 0,
      language: state.current.language,
      summary_token: current?.summary_token,
    };
    socket.current.send(JSON.stringify(header));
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
    pendingTurn.current = null;
    setPhase("processing");
    setLevel(0);
    const tail = audio.current.drain();
    if (tail) socket.current?.send(tail);
    socket.current?.send(JSON.stringify({ type: "end" }));
  }
  async function handleResult(result: Result, epoch = actionEpoch.current) {
    if (epoch !== actionEpoch.current) return;
    setDraft(result.draft);
    setResponse(result.response_text);
    setLatest(result);
    if (result.dues) {
      setDues(result.dues);
      setTab("dues");
    }
    if (result.operation) {
      setSavedInvoiceId(result.operation.invoice_id || null);
      await refresh();
      setPhase("saved");
    } else await refresh();
    if (epoch !== actionEpoch.current) return;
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
      if (active.current) beginTurn();
      else setPhase(result.operation ? "saved" : "idle");
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        stop();
        setPhase("error");
        setError((e as Error).message);
      }
    }
  }
  async function start() {
    setError("");
    if (!allReady) {
      setShowModels(true);
      return;
    }
    if (active.current) {
      if (phase === "listening") finishTurn();
      else stop();
      return;
    }
    try {
      const epoch = actionEpoch.current;
      await audio.current.unlock();
      await audio.current.capture((chunk, rms) => {
        if (
          !active.current ||
          busy.current ||
          socket.current?.readyState !== WebSocket.OPEN
        )
          return;
        if (socket.current.bufferedAmount > 512000) {
          stop();
          setError(
            "The connection is too slow. Reconnect and try a shorter utterance.",
          );
          return;
        }
        socket.current.send(chunk);
        setLevel(Math.min(1, rms * 14));
        const now = performance.now(),
          s = silence.current;
        if (rms > 0.016) {
          s.voiced = true;
          s.lastSpeech = now;
        }
        if (
          (s.voiced &&
            now - s.lastSpeech > (state.current.boot?.vad_silence_ms || 800) &&
            now - s.start > 700) ||
          now - s.start >
            (state.current.boot?.max_audio_seconds || 20) * 1000 - 250
        )
          finishTurn();
      });
      if (epoch !== actionEpoch.current) {
        audio.current.stop();
        return;
      }
      const ws = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/voice`,
      );
      socket.current = ws;
      active.current = true;
      ws.onopen = () =>
        ws.send(JSON.stringify({ csrf_token: state.current.boot?.csrf_token }));
      ws.onmessage = (event) => {
        if (epoch !== actionEpoch.current) return;
        const data = JSON.parse(event.data);
        if (data.type === "ready") beginTurn();
        if (data.type === "processing") setPhase("processing");
        if (data.type === "transcript") setTranscript(data.text);
        if (data.type === "result") void handleResult(data, epoch);
        if (data.type === "error") {
          stop();
          setPhase("error");
          setError(data.message);
          void refresh();
        }
      };
      ws.onerror = () => {
        stop();
        setPhase("error");
        setError("Voice connection failed. Check your connection and retry.");
      };
      ws.onclose = () => {
        if (active.current) {
          stop();
          setError(
            "Voice session interrupted. Review the card, then tap to reconnect.",
          );
          void refresh();
        }
      };
    } catch (e) {
      stop();
      setError(
        (e as Error).name === "NotAllowedError"
          ? "Microphone permission was denied. Allow access in your browser settings, or use text recovery."
          : (e as Error).message,
      );
      setPhase("error");
    }
  }
  async function sendText() {
    if (!text.trim() || working) return;
    stop();
    const epoch = actionEpoch.current;
    setError("");
    setPhase("processing");
    const current = state.current.draft,
      body = {
        text,
        turn_id: crypto.randomUUID(),
        expected_version:
          current && current.state !== "saved" ? current.version : 0,
        language,
        summary_token: current?.summary_token,
      };
    pendingTurn.current = body;
    try {
      await audio.current.unlock();
      const result = await request("/api/turns", body);
      if (epoch !== actionEpoch.current) {
        await refresh();
        return;
      }
      setTranscript(text);
      setText("");
      pendingTurn.current = null;
      await handleResult(result, epoch);
    } catch (e) {
      if (epoch !== actionEpoch.current) return;
      setError((e as Error).message);
      setPhase("error");
      await refresh();
    }
  }
  async function confirm() {
    if (!draft?.summary_token) return;
    stop();
    setPhase("saving");
    setError("");
    const key = crypto.randomUUID();
    try {
      const result = await request(`/api/drafts/${draft.id}/confirm`, {
        expected_version: draft.version,
        summary_token: draft.summary_token,
        idempotency_key: key,
      });
      setSavedInvoiceId(result.operation.invoice_id);
      await refresh();
      setPhase("saved");
      setResponse("Saved securely. The ledger is up to date.");
    } catch (e) {
      try {
        const result = await request(`/api/operations/${key}`);
        setSavedInvoiceId(result.invoice_id);
        await refresh();
        setPhase("saved");
      } catch {
        setError((e as Error).message);
        setPhase("error");
        await refresh();
      }
    }
  }
  async function cancel() {
    stop();
    try {
      const result = await request("/api/drafts/cancel", {});
      await refresh();
      setResponse(
        result.cancelled
          ? "Card cancelled. No financial records were created from this draft."
          : "No active card to cancel. Saved records are unchanged.",
      );
      setTranscript("");
      setLatest(null);
      setSavedInvoiceId(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <div className={`app-shell${shown ? " has-card" : ""}`}>
      <aside className="sidebar">
        <a className="brand" href="/">
          <span className="brand-mark">
            <AudioLines size={22} />
          </span>
          <span>
            voice<span className="brand-light">ledger</span>
            <small>WORK, SPOKEN FOR.</small>
          </span>
        </a>
        <div className="workspace">
          <span className="avatar">Y</span>
          <span>
            Your workspace<small>Independent professional</small>
          </span>
          <ChevronDown size={14} />
        </div>
        <div className="nav-label">YOUR WORKDAY</div>
        <nav>
          <button
            className={tab === "speak" ? "selected" : ""}
            onClick={() => setTab("speak")}
          >
            <Mic size={19} />
            Speak & record<span className="keycap">↵</span>
          </button>
          <button
            className={tab === "dues" ? "selected" : ""}
            onClick={() => setTab("dues")}
          >
            <ArrowDownLeft size={19} />
            Money to collect
            {dues.length > 0 && <span className="count">{dues.length}</span>}
          </button>
          <button
            className={tab === "records" ? "selected" : ""}
            onClick={() => setTab("records")}
          >
            <FileText size={19} />
            Saved jobs
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="private-note">
            <ShieldCheck size={19} />
            <div>
              Your business stays yours
              <small>Local AI. No account required.</small>
            </div>
          </div>
          <button className="help-link" onClick={() => setShowModels(true)}>
            <CircleHelp size={17} />
            Connection & help
            <ArrowRight size={15} />
          </button>
          <div className="profile">
            <span className="profile-avatar">SP</span>
            <div>
              Service professional<small>Your personal ledger</small>
            </div>
            <MoreHorizontal size={18} />
          </div>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <span className="breadcrumb">
            Your workspace <span>/</span>{" "}
            {tab === "speak"
              ? "Speak & record"
              : tab === "dues"
                ? "Money to collect"
                : "Saved jobs"}
          </span>
          <button
            className={`connection ${allReady ? "online" : ""}`}
            onClick={() => setShowModels(!showModels)}
          >
            <span className="status-dot" />
            {allReady
              ? "Local AI ready"
              : boot?.local?.state === "error"
                ? "Models unavailable"
                : "Preparing local AI"}
            <ChevronDown size={13} />
          </button>
          {(working || active.current) && (
            <button className="global-stop" onClick={stop}>
              <Square size={12} />
              Stop
            </button>
          )}
        </header>
        <section className="page-heading">
          <div className="eyebrow">A LITTLE LESS ADMIN. A LOT MORE WORK.</div>
          <h1>
            {tab === "speak"
              ? "Your work. Just say it."
              : tab === "dues"
                ? "Good work deserves payment."
                : "Every job, accounted for."}
          </h1>
          <p>
            {tab === "speak"
              ? "From a finished job to a clear record. Speak naturally, in your language."
              : tab === "dues"
                ? "A clear view of what’s due, connected to the work you completed."
                : "Your confirmed work and payments, safely kept together."}
          </p>
        </section>
        {showModels && (
          <section className="integration-panel">
            <div className="panel-title">
              <span>
                <ShieldCheck size={17} />
                Your voice runs on your server
              </span>
              <button
                aria-label="Close model details"
                onClick={() => setShowModels(false)}
              >
                <X size={18} />
              </button>
            </div>
            <p>
              The first start downloads and verifies public models. You can keep
              this screen open while they initialize. No API key is needed.
            </p>
            <div className="model-grid">
              {["stt", "nlu", "tts"].map((key, i) => {
                const item = boot?.integrations?.[key];
                return (
                  <div key={key}>
                    <span>
                      {
                        [
                          "Speech recognition",
                          "Understanding",
                          "Natural speech",
                        ][i]
                      }
                    </span>
                    <strong>
                      {item?.state === "missing_key"
                        ? "Optional key not set"
                        : item?.state || "Connecting"}
                    </strong>
                    <small>
                      {item?.provider === "local"
                        ? "Local model"
                        : item?.provider}
                      {item?.percent != null ? ` · ${item.percent}%` : ""}
                    </small>
                  </div>
                );
              })}
            </div>
            <small>
              For microphone access, use localhost or trusted HTTPS. Phone and
              browser behavior depends on device permissions.
            </small>
          </section>
        )}
        {boot?.login_required && !boot.authenticated && (
          <form
            className="login"
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await request("/api/login", { token });
                setToken("");
                await bootstrap();
              } catch (e) {
                setError((e as Error).message);
              }
            }}
          >
            <h2>Open your workspace</h2>
            <p>
              Enter the private owner access token configured on your server.
            </p>
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              autoComplete="current-password"
              aria-label="Owner access token"
            />
            <button className="primary">Sign in</button>
          </form>
        )}
        {error && (
          <div role="alert" className="error-banner">
            <CircleHelp size={18} />
            <span>{error}</span>
            <button onClick={() => setError("")} aria-label="Dismiss error">
              <X size={16} />
            </button>
          </div>
        )}
        {tab === "speak" ? (
          <div className="work-grid">
            <div className="conversation-column">
              <section className={`voice-panel phase-${phase}`}>
                <div className="panel-eyebrow">
                  <span className="tiny-dot" />
                  YOUR VOICE ASSISTANT
                </div>
                <label className="language-picker">
                  <select
                    aria-label="Conversation language"
                    value={language}
                    onChange={(e) => {
                      stop();
                      setLanguage(e.target.value);
                    }}
                  >
                    <option value="ta-IN">தமிழ் + English</option>
                    <option value="en-IN">English (India)</option>
                  </select>
                  <ChevronDown size={13} />
                </label>
                <div className="voice-orbit">
                  <div className="orbit orbit-one" />
                  <div className="orbit orbit-two" />
                  <button
                    className="mic-button"
                    onClick={() => void start()}
                    disabled={working && !active.current}
                    aria-label={
                      phase === "listening"
                        ? "Finish utterance"
                        : "Start voice session"
                    }
                  >
                    {phase === "listening" ? (
                      <AudioLines size={37} />
                    ) : working ? (
                      <LoaderCircle className="spin" size={33} />
                    ) : (
                      <Mic size={35} />
                    )}
                  </button>
                  <span className="orbit-spark">
                    <Sparkles size={16} />
                  </span>
                </div>
                <h2>
                  {phase === "listening"
                    ? "I’m listening."
                    : phase === "processing"
                      ? "Making sense of your words…"
                      : phase === "speaking"
                        ? "Here’s what I heard."
                        : saving
                          ? "Saving your record…"
                          : phase === "saved"
                            ? "All recorded. Nicely done."
                            : "Tell me about your work."}
                </h2>
                <p className="voice-description">
                  {phase === "listening"
                    ? "Speak naturally. Pause when you’re finished."
                    : phase === "speaking"
                      ? "Listening pauses while the assistant speaks."
                      : phase === "processing"
                        ? "Your card updates after the details are validated."
                        : "Tap the microphone and describe a completed job.\nWe’ll work out the details together."}
                </p>
                <div className="waveform" aria-hidden="true">
                  {Array.from({ length: 35 }, (_, i) => (
                    <span
                      key={i}
                      style={{
                        height: `${phase === "listening" ? 6 + level * 55 * (0.4 + Math.sin(i * 1.9) ** 2) : 4 + Math.sin(i * 0.8) ** 2 * 13}px`,
                        opacity: phase === "listening" ? 1 : 0.35,
                      }}
                    />
                  ))}
                </div>
                <div className="voice-footer">
                  {active.current || working ? (
                    <>
                      <button className="quiet-button" onClick={stop}>
                        <Square size={13} />
                        Stop session
                      </button>
                      <span className="listening-indicator">
                        {phase === "listening"
                          ? "Tap mic to finish"
                          : "Session active"}
                      </span>
                    </>
                  ) : (
                    <>
                      <span className="tap-label">ONE TAP TO GET STARTED</span>
                      <span className="voice-secure">
                        <ShieldCheck size={13} />
                        Private by design
                      </span>
                    </>
                  )}
                </div>
              </section>
              <section className="prompt-box">
                <div className="prompt-icon">
                  <Volume2 size={17} />
                </div>
                <div>
                  <span>
                    {response ? "ASSISTANT" : "TRY SAYING SOMETHING LIKE"}
                  </span>
                  <p>
                    {response ||
                      "“Finished a repair for Meena. The bill was 1,200. She paid 800 in cash.”"}
                  </p>
                  {response && latest && (
                    <button
                      className="repeat"
                      onClick={() => void handleResult(latest)}
                      disabled={working}
                    >
                      <RotateCcw size={12} />
                      Hear again
                    </button>
                  )}
                </div>
              </section>
              {transcript && (
                <div className="transcript">
                  <span>YOU SAID</span>
                  <p>{transcript}</p>
                </div>
              )}
              <div className="text-recovery">
                <button onClick={() => setShowText(!showText)}>
                  <Keyboard size={16} />
                  {showText
                    ? "Close text recovery"
                    : "Prefer to type? Open text recovery"}
                  <ChevronDown size={14} />
                </button>
                {showText && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      void sendText();
                    }}
                  >
                    <textarea
                      value={text}
                      onChange={(e) => setText(e.target.value)}
                      maxLength={2000}
                      placeholder="Describe the job or correct a detail…"
                      aria-label="Text recovery input"
                    />
                    <button
                      className="primary"
                      disabled={working || !text.trim() || !allReady}
                    >
                      Send
                      <ArrowRight size={15} />
                    </button>
                  </form>
                )}
              </div>
              <div className="gentle-note">
                <Headphones size={16} />
                <span>
                  A quiet spot helps. You can correct any detail before saving.
                </span>
              </div>
            </div>
            <aside className="card-column">
              <section className="job-card">
                <div className="card-header">
                  <div>
                    <span className="card-icon">
                      <FileText size={18} />
                    </span>
                    <h2>
                      {shown?.kind === "payment"
                        ? "Payment card"
                        : "Your job card"}
                    </h2>
                  </div>
                  <span
                    className={`draft-badge ${showSaved ? "is-saved" : ""}`}
                  >
                    {showSaved ? <Check size={11} /> : <span />}
                    {showSaved ? "Saved" : "Draft"}
                  </span>
                </div>
                <div className="card-content">
                  <div className="customer-field">
                    <label>CUSTOMER</label>
                    <h3>
                      {shown?.customer || "Waiting for your first words"}
                      {shown?.customer && <CheckCheck size={17} />}
                    </h3>
                    <p>
                      {shown?.service ||
                        "Your work details will appear here as you speak."}
                    </p>
                  </div>
                  <div className="card-divider" />
                  <div className="financial-row">
                    <span>Billed amount</span>
                    <strong
                      className={shown?.billed_paise == null ? "unknown" : ""}
                    >
                      {formatMoney(shown?.billed_paise)}
                    </strong>
                  </div>
                  <div className="financial-row">
                    <span>
                      Payment received{" "}
                      {shown?.method && <em>{shown.method.toUpperCase()}</em>}
                    </span>
                    <strong
                      className={shown?.received_paise == null ? "unknown" : ""}
                    >
                      {formatMoney(shown?.received_paise)}
                    </strong>
                  </div>
                  <div className="financial-row">
                    <span>Material expense</span>
                    <strong
                      className={shown?.material_paise == null ? "unknown" : ""}
                    >
                      {formatMoney(shown?.material_paise)}
                    </strong>
                  </div>
                  <div className="due-box">
                    <span>
                      <span className="due-dot" />
                      Still to collect
                    </span>
                    <strong>
                      {formatMoney(displayTotals?.outstanding_paise)}
                    </strong>
                  </div>
                  <div className="collection-date">
                    <Clock3 size={14} />
                    <span>
                      {shown?.collection_date
                        ? `Collection · ${new Date(shown.collection_date + "T12:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}`
                        : "Collection date not yet known"}
                    </span>
                  </div>
                  <div className="card-divider" />
                  <div className="financial-row subtle">
                    <span>Margin before other costs</span>
                    <strong>{formatMoney(displayTotals?.margin_paise)}</strong>
                  </div>
                  <div className="financial-row subtle">
                    <span>Cash after material payments</span>
                    <strong>
                      {formatMoney(displayTotals?.net_cash_paise)}
                    </strong>
                  </div>
                  {shown?.material_paise != null &&
                    shown?.material_paid_paise == null && (
                      <p className="cash-note">
                        Material payment is unknown, so net cash stays unknown.
                      </p>
                    )}
                  {draft?.data.choices && (
                    <div className="choices">
                      {draft.data.choices.map((c, i) => (
                        <div key={c.id}>
                          {i + 1}. {c.label}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
                <div className="card-bottom">
                  {draft?.state === "awaiting_confirmation" ? (
                    <>
                      <button
                        className="primary confirm-button"
                        onClick={() => void confirm()}
                        disabled={working}
                      >
                        <Check size={16} />
                        Confirm & save
                      </button>
                      <span>Or confirm naturally with your voice.</span>
                    </>
                  ) : (
                    <p>
                      <ShieldCheck size={15} />
                      {showSaved
                        ? "Saved to your persistent ledger."
                        : "Nothing is saved until you confirm."}
                    </p>
                  )}
                  {inProgress && (
                    <button
                      className="cancel-draft"
                      onClick={() => void cancel()}
                    >
                      <X size={12} />
                      Cancel card
                    </button>
                  )}
                </div>
              </section>
              <div className="how-it-works">
                <span>AS SIMPLE AS A CONVERSATION</span>
                <div>
                  <span>1</span>
                  <p>Say what you did</p>
                </div>
                <div>
                  <span>2</span>
                  <p>Clarify or correct a detail</p>
                </div>
                <div>
                  <span>3</span>
                  <p>Confirm. You’re done.</p>
                </div>
              </div>
            </aside>
          </div>
        ) : (
          <section className="records-panel">
            <div className="records-heading">
              <h2>
                {tab === "dues"
                  ? `${dues.length} outstanding ${dues.length === 1 ? "invoice" : "invoices"}`
                  : `${records.length} saved ${records.length === 1 ? "job" : "jobs"}`}
              </h2>
              <span>
                {formatMoney(
                  (tab === "dues" ? dues : records).reduce(
                    (sum, r) =>
                      sum +
                      (tab === "dues"
                        ? r.outstanding_paise
                        : r.billed_paise || 0),
                    0,
                  ),
                )}
              </span>
            </div>
            {(tab === "dues" ? dues : records).length === 0 ? (
              <div className="empty-records">
                <span>
                  <CheckCheck size={29} />
                </span>
                <h3>
                  {tab === "dues"
                    ? "A clean slate."
                    : "Your work belongs here."}
                </h3>
                <p>
                  {tab === "dues"
                    ? "Outstanding payments will appear after a confirmed job."
                    : "Describe your first completed job to create a record."}
                </p>
                <button onClick={() => setTab("speak")}>
                  Record a job
                  <ArrowRight size={15} />
                </button>
              </div>
            ) : (
              (tab === "dues" ? dues : records).map((r) => (
                <article className="saved-row" key={r.invoice_id}>
                  <span className="customer-avatar">
                    {r.customer?.slice(0, 1)}
                  </span>
                  <div>
                    <h3>{r.customer}</h3>
                    <p>
                      {r.service} ·{" "}
                      {r.collection_date || "Collection date unknown"}
                    </p>
                  </div>
                  <div className="row-amount">
                    <strong>
                      {formatMoney(
                        tab === "dues" ? r.outstanding_paise : r.billed_paise,
                      )}
                    </strong>
                    <small>
                      {r.outstanding_paise === 0
                        ? "Paid in full"
                        : `${formatMoney(r.received_paise)} received`}
                    </small>
                  </div>
                  <button
                    aria-label={`Record payment for ${r.customer}`}
                    onClick={() => {
                      setTab("speak");
                      setResponse(
                        `Tell me about the payment received from ${r.customer}.`,
                      );
                      void start();
                    }}
                  >
                    <Mic size={18} />
                  </button>
                </article>
              ))
            )}
          </section>
        )}
        <footer className="page-footer">
          <span>Made for the way you work. · Built with Llama.</span>
          <span>
            <ShieldCheck size={12} />
            You’re always in control of what gets saved.
          </span>
        </footer>
      </main>
      <nav className="mobile-nav">
        <button
          className={tab === "speak" ? "selected" : ""}
          onClick={() => setTab("speak")}
        >
          <Mic size={20} />
          Speak
        </button>
        <button
          className={tab === "dues" ? "selected" : ""}
          onClick={() => setTab("dues")}
        >
          <IndianRupee size={20} />
          Collect
        </button>
        <button
          className={tab === "records" ? "selected" : ""}
          onClick={() => setTab("records")}
        >
          <FileText size={20} />
          Jobs
        </button>
      </nav>
    </div>
  );
}
