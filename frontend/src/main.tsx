import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight, Bell, BookOpen, Bot, CalendarDays, CheckCircle2,
  ChevronRight, ClipboardList, FileText, GraduationCap, LayoutDashboard,
  Mail, Menu, MessageSquare, Moon, PanelLeft, Send, Settings2, UserRound,
  X, Zap
} from "lucide-react";
import "./styles.css";

type View = "overview" | "chat" | "writing" | "forms" | "updates" | "attendance" | "profile";
type Message = { role: "user" | "assistant"; content: string };

const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000/api/v1";
const BACKEND_ORIGIN = API.replace(/\/api\/v1$/, "");
const nav: { id: View; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "chat", label: "Ask UniPilot", icon: MessageSquare },
  { id: "writing", label: "Writing assistant", icon: Mail },
  { id: "forms", label: "Form autofill", icon: ClipboardList },
  { id: "updates", label: "University updates", icon: Bell },
  { id: "attendance", label: "Attendance", icon: ClipboardList },
  { id: "profile", label: "Student profile", icon: UserRound },
];

const updateItems = [
  { tag: "ACADEMICS", title: "Keep your academic calendar in one place", text: "Connect the MMDU notice feed to see verified updates here.", date: "Live source", tone: "cyan" },
  { tag: "WORKFLOW", title: "Your profile powers every application", text: "Add your student details once, then reuse them in drafts and forms.", date: "Recommended", tone: "purple" },
  { tag: "ATTENDANCE", title: "Stay ahead of your target", text: "Track subject-level attendance and spot risk before it becomes urgent.", date: "Your workspace", tone: "blue" },
];

function App() {
  const [view, setView] = useState<View>("overview");
  const [sidebar, setSidebar] = useState(true);
  const [messages, setMessages] = useState<Message[]>([
    { role: "assistant", content: "Hi, I’m UniPilot. Ask me anything about MMDU academics, notices, attendance, fees, or student procedures." },
  ]);
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [email, setEmail] = useState({ recipient: "", purpose: "", details: "", result: "" });
  const [profile, setProfile] = useState<Record<string, string>>({});
  const [profileMissing, setProfileMissing] = useState<string[]>([]);

  React.useEffect(() => {
    fetch(`${API}/profile`)
      .then((response) => response.json())
      .then((data) => {
        setProfile(data.profile ?? {});
        setProfileMissing(data.missing_fields ?? []);
      })
      .catch(() => {
        setProfileMissing(["full_name", "email", "phone", "roll_number", "course", "department", "semester"]);
      });
  }, []);

  async function ask() {
    const message = prompt.trim();
    if (!message || busy) return;
    setPrompt("");
    setMessages((items) => [...items, { role: "user", content: message }]);
    setBusy(true);
    try {
      const response = await fetch(`${API}/chat`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The chat service is unavailable.");
      setMessages((items) => [...items, { role: "assistant", content: data.message }]);
    } catch (error) {
      setMessages((items) => [...items, { role: "assistant", content: error instanceof Error ? error.message : "The chat service is unavailable." }]);
    } finally { setBusy(false); }
  }

  async function generateEmail() {
    if (!email.recipient.trim() || !email.purpose.trim()) return;
    setBusy(true);
    try {
      const response = await fetch(`${API}/email/draft`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(email) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Unable to generate a draft.");
      setEmail((current) => ({ ...current, result: data.content }));
    } catch (error) {
      setEmail((current) => ({ ...current, result: error instanceof Error ? error.message : "Unable to generate a draft." }));
    } finally { setBusy(false); }
  }

  return (
    <div className="app-shell">
      {sidebar && <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><Zap size={17} /></div><span>unipilot</span><span className="brand-dot">.</span></div>
        <div className="workspace-label">MMDU STUDENT WORKSPACE</div>
        <nav>{nav.map(({ id, label, icon: Icon }) => <button key={id} className={view === id ? "nav-item active" : "nav-item"} onClick={() => setView(id)}><Icon size={17} /><span>{label}</span>{id === "updates" && <span className="nav-count">3</span>}</button>)}</nav>
        <div className="sidebar-bottom"><button className="nav-item"><Settings2 size={17} /><span>Settings</span></button><div className="student-chip"><div className="avatar">{profile.full_name ? profile.full_name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase() : "ST"}</div><div><strong>{profile.full_name || "Your profile"}</strong><small>Student · MMDU</small></div><ChevronRight size={15} /></div></div>
      </aside>}
      <main className="main">
        <header className="topbar"><button className="icon-button" onClick={() => setSidebar(!sidebar)}>{sidebar ? <PanelLeft size={18} /> : <Menu size={18} />}</button><div className="breadcrumbs"><span>Workspace</span><ChevronRight size={13} /><strong>{nav.find((item) => item.id === view)?.label}</strong></div><div className="top-actions"><span className="connection"><i /> Local demo mode</span><button className="icon-button"><Moon size={17} /></button><button className="icon-button"><Bell size={17} /></button></div></header>
        <div className="content">
          {view === "overview" && <Overview onNavigate={setView} profile={profile} />}
          {view === "chat" && <Chat messages={messages} prompt={prompt} setPrompt={setPrompt} onAsk={ask} busy={busy} profile={profile} />}
          {view === "writing" && <Writing email={email} setEmail={setEmail} onGenerate={generateEmail} busy={busy} />}
          {view === "forms" && <Forms profileMissing={profileMissing} />}
          {view === "updates" && <Updates />}
          {view === "attendance" && <Attendance />}
          {view === "profile" && <Profile profile={profile} setProfile={setProfile} setMissing={setProfileMissing} />}
        </div>
      </main>
    </div>
  );
}

function PageTitle({ eyebrow, title, text }: { eyebrow: string; title: React.ReactNode; text: string }) {
  return <div className="page-title"><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{text}</p></div>;
}

function Overview({ onNavigate, profile }: { onNavigate: (view: View) => void; profile: Record<string, string> }) {
  const displayName = profile.full_name || "Student";
  const firstName = displayName.split(" ")[0];
  return <><div className="welcome-row"><PageTitle eyebrow="THURSDAY · 20 NOVEMBER 2026" title={<>Good evening, {firstName} <span className="gradient-text">.</span></>} text="Here’s what’s happening across your MMDU workspace." /><button className="primary-button" onClick={() => onNavigate("chat")}><MessageSquare size={16} /> Ask UniPilot <ArrowUpRight size={15} /></button></div>
    <div className="stat-grid"><Stat label="Profile completeness" value="68%" detail="2 sections to finish" icon={<UserRound />} accent="cyan" /><Stat label="Attendance average" value="82.4%" detail="Above your 75% target" icon={<GraduationCap />} accent="blue" /><Stat label="Open tasks" value="04" detail="1 due this week" icon={<ClipboardList />} accent="purple" /><Stat label="Saved drafts" value="07" detail="Gmail not connected" icon={<Mail />} accent="orange" /></div>
    <div className="section-heading"><div><div className="eyebrow">YOUR COMMAND CENTRE</div><h2>Move from intent to done.</h2></div><button className="text-button" onClick={() => onNavigate("updates")}>View all updates <ArrowUpRight size={14} /></button></div>
    <div className="dashboard-grid"><div className="card focus-card"><div className="card-top"><span className="icon-tile cyan"><Bot size={19} /></span><span className="status-pill">READY TO HELP</span></div><h3>Your university, understood.</h3><p>Ask about notices, exams, fees, attendance, or any MMDU procedure. Answers stay focused on university life.</p><button className="outline-button" onClick={() => onNavigate("chat")}>Open knowledge assistant <ArrowUpRight size={14} /></button></div><div className="card deadline-card"><div className="card-top"><span className="card-label">UPCOMING</span><CalendarDays size={18} /></div><h3>Keep your next deadline visible.</h3><div className="deadline"><div className="date-box"><strong>24</strong><small>NOV</small></div><div><strong>Internal assessment submission</strong><span>Academic task · 4 days left</span></div></div><div className="divider" /><div className="deadline muted"><div className="date-box"><strong>02</strong><small>DEC</small></div><div><strong>Semester fee payment</strong><span>Finance · 12 days left</span></div></div></div></div>
    <div className="section-heading compact"><div><div className="eyebrow">QUICK ACTIONS</div><h2>What do you need?</h2></div></div><div className="action-grid"><Action icon={<Mail />} title="Write an email" text="Draft a polished request" onClick={() => onNavigate("writing")} /><Action icon={<FileText />} title="Leave application" text="Generate in seconds" onClick={() => onNavigate("writing")} /><Action icon={<ClipboardList />} title="Fill a form" text="Use Playwright with your profile" onClick={() => onNavigate("forms")} /><Action icon={<BookOpen />} title="Check attendance" text="Review subject health" onClick={() => onNavigate("attendance")} /></div>
  </>;
}

function Stat({ label, value, detail, icon, accent }: { label: string; value: string; detail: string; icon: React.ReactNode; accent: string }) { return <div className="stat-card"><div className={`stat-icon ${accent}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong><small>{detail}</small></div></div>; }
function Action({ icon, title, text, onClick }: { icon: React.ReactNode; title: string; text: string; onClick: () => void }) { return <button className="action-card" onClick={onClick}><span className="action-icon">{icon}</span><span><strong>{title}</strong><small>{text}</small></span><ChevronRight size={15} /></button>; }

function Chat({ messages, prompt, setPrompt, onAsk, busy, profile }: { messages: Message[]; prompt: string; setPrompt: (value: string) => void; onAsk: () => void; busy: boolean; profile: Record<string, string> }) { const initials = profile.full_name ? profile.full_name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase() : "ST"; return <><PageTitle eyebrow="KNOWLEDGE ASSISTANT" title={<>Ask with <span className="gradient-text">confidence.</span></>} text="Grounded answers for MMDU academics, procedures, notices, and student life." /><div className="chat-layout"><div className="card chat-card"><div className="chat-toolbar"><span className="live-dot" /> UniPilot knowledge agent <span className="source-note">MMDU scope only</span></div><div className="messages">{messages.map((message, index) => <div key={index} className={`message ${message.role}`}><div className="message-avatar">{message.role === "assistant" ? <Bot size={15} /> : initials}</div><div className="message-bubble">{message.content}</div></div>)}{busy && <div className="message assistant"><div className="message-avatar"><Bot size={15} /></div><div className="message-bubble typing">Thinking<span>.</span><span>.</span><span>.</span></div></div>}</div><div className="prompt-box"><input value={prompt} onChange={(event) => setPrompt(event.target.value)} onKeyDown={(event) => event.key === "Enter" && onAsk()} placeholder="Ask about MMDU..." /><button className="send-button" onClick={onAsk} disabled={busy}><Send size={16} /></button></div></div><div className="suggestions"><div className="eyebrow">TRY ASKING</div>{["What documents are needed for a leave application?", "How can I improve my attendance?", "Where can I find examination notices?"].map((item) => <button key={item} onClick={() => setPrompt(item)}>{item}<ArrowUpRight size={14} /></button>)}</div></div></>; }

function Writing({ email, setEmail, onGenerate, busy }: { email: { recipient: string; purpose: string; details: string; result: string }; setEmail: React.Dispatch<React.SetStateAction<{ recipient: string; purpose: string; details: string; result: string }>>; onGenerate: () => void; busy: boolean }) { return <><PageTitle eyebrow="AI WRITING ASSISTANT" title={<>Say it <span className="gradient-text">well.</span></>} text="Generate a professional university email or application. Review everything before you send it." /><div className="writing-grid"><div className="card form-card"><div className="card-top"><span className="icon-tile purple"><Mail size={18} /></span><span className="status-pill muted-pill">GMAIL OPTIONAL</span></div><label>RECIPIENT<input value={email.recipient} onChange={(e) => setEmail({ ...email, recipient: e.target.value })} placeholder="e.g. hod.cse@mmumullana.org" /></label><label>WHAT DO YOU NEED?<input value={email.purpose} onChange={(e) => setEmail({ ...email, purpose: e.target.value })} placeholder="e.g. Request for attendance consideration" /></label><label>RELEVANT DETAILS<textarea value={email.details} onChange={(e) => setEmail({ ...email, details: e.target.value })} placeholder="Add dates, context, or anything UniPilot should include..." /></label><button className="primary-button full" onClick={onGenerate} disabled={busy}><Zap size={15} /> {busy ? "Generating..." : "Generate draft"} <ArrowUpRight size={15} /></button><p className="helper-text"><CheckCircle2 size={14} /> Drafts work without Gmail. Sending always requires your approval.</p></div><div className="card result-card"><div className="card-top"><span className="card-label">DRAFT PREVIEW</span><button className="icon-button"><FileText size={16} /></button></div>{email.result ? <textarea className="draft-output" value={email.result} onChange={(e) => setEmail({ ...email, result: e.target.value })} /> : <div className="empty-draft"><Mail size={25} /><strong>Your draft will appear here</strong><span>Tell UniPilot what you need to say and it will shape a clear, respectful request.</span></div>}</div></div></>; }

function Updates() { return <><PageTitle eyebrow="UNIVERSITY MONITOR" title={<>Stay <span className="gradient-text">one step ahead.</span></>} text="A focused view of MMDU notices, academic changes, and important student updates." /><div className="updates-list">{updateItems.map((item) => <article className="card update-card" key={item.title}><div className={`update-mark ${item.tone}`}><Bell size={18} /></div><div><span className="card-label">{item.tag}</span><h3>{item.title}</h3><p>{item.text}</p><small>{item.date}</small></div><ArrowUpRight size={17} /></article>)}</div><div className="notice"><Bell size={17} /><span><strong>Live source connection needed.</strong> Connect the MMDU monitor in your backend environment to replace these workspace guidance cards with verified notices.</span></div></>; }
function Attendance() {
  const [records, setRecords] = useState<Record<string, { total: number; attended: number }>>({});
  const [saved, setSaved] = useState("");
  React.useEffect(() => {
    fetch(`${API}/attendance`).then((response) => response.json()).then((data) => setRecords(data.subjects ?? {})).catch(() => {});
  }, []);
  async function updateRecord(subject: string, field: "total" | "attended", value: number) {
    const current = records[subject] ?? { total: 0, attended: 0 };
    const next = { ...current, [field]: Math.max(0, value) };
    if (next.attended > next.total) next.attended = next.total;
    const updated = { ...records, [subject]: next };
    setRecords(updated);
    try {
      const response = await fetch(`${API}/attendance`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subject, total: next.total, attended: next.attended }),
      });
      if (!response.ok) throw new Error();
      setSaved("Attendance saved");
    } catch {
      setSaved("Unable to save attendance");
    }
  }
  const entries = Object.entries(records);
  const totals = entries.reduce((sum, [, record]) => sum + record.total, 0);
  const attended = entries.reduce((sum, [, record]) => sum + record.attended, 0);
  const average = totals ? (attended / totals) * 100 : 0;
  return <><PageTitle eyebrow="ATTENDANCE · 7G-AIML" title={<>Know where you <span className="gradient-text">stand.</span></>} text="Attendance subjects matched to the 7G-AIML timetable. Update attended and total classes manually." /><div className="attendance-summary"><div className="card attendance-score"><span className="eyebrow">CURRENT AVERAGE</span><strong>{average.toFixed(1)}<span>%</span></strong><small>Target: 90.0%</small><div className="progress"><i style={{ width: `${Math.min(100, average)}%` }} /></div></div><div className="card attendance-note"><CheckCircle2 size={19} /><div><strong>{average >= 90 ? "You’re on target." : "Some subjects are below 90%."}</strong><p>Attendance is calculated from the 7G-AIML subjects saved below.</p></div></div></div><div className="card table-card"><div className="table-heading"><h3>7G-AIML subject breakdown</h3>{saved && <span className="helper-text">{saved}</span>}</div><table><thead><tr><th>SUBJECT</th><th>TOTAL</th><th>ATTENDED</th><th>RATE</th><th>STATUS</th></tr></thead><tbody>{entries.map(([subject, record]) => {
    const rate = record.total ? (record.attended / record.total) * 100 : 0;
    const status = record.total > 0 && rate >= 90 ? "healthy" : "watch";
    return <tr key={subject}><td>{subject}</td><td><input className="attendance-input" type="number" min="0" value={record.total} onChange={(event) => updateRecord(subject, "total", Number(event.target.value))} /></td><td><input className="attendance-input" type="number" min="0" value={record.attended} onChange={(event) => updateRecord(subject, "attended", Number(event.target.value))} /></td><td>{Math.round(rate)}%</td><td><span className={`table-status ${status}`}>{status === "healthy" ? "Meets 90%" : "Below 90%"}</span></td></tr>;
  })}</tbody></table></div></>; }
function Forms({ profileMissing }: { profileMissing: string[] }) {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [manualValues, setManualValues] = useState<Record<string, string>>({});
  const [submitBusy, setSubmitBusy] = useState(false);
  const [submitResult, setSubmitResult] = useState<Record<string, any> | null>(null);

  async function autofill() {
    if (!url.trim() || busy) return;
    setBusy(true);
    setResult(null);
    setSubmitResult(null);
    setManualValues({});
    try {
      const response = await fetch(`${API}/forms/autofill`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url.trim() }),
      });
      const data = await response.json().catch(() => ({}));
      setResult(response.ok ? data : { error: typeof data.detail === "string" ? data.detail : "Unable to open the form." });
    } catch {
      setResult({ error: "Failed to connect to the autofill service." });
    } finally {
      setBusy(false);
    }

  }

  async function submitForm() {
    if (!result?.session_id || submitBusy) return;
    setSubmitBusy(true);
    setSubmitResult(null);
    try {
      const response = await fetch(`${API}/forms/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: result.session_id, manual_values: manualValues }),
      });
      const data = await response.json().catch(() => ({}));
      setSubmitResult(response.ok ? data : { error: typeof data.detail === "string" ? data.detail : "Submission failed." });
    } catch {
      setSubmitResult({ error: "Failed to connect to the submission service." });
    } finally {
      setSubmitBusy(false);
    }
  }

  const unknownFields = (result?.missing_fields ?? []).filter(
    (label: string) => !label.toLowerCase().startsWith("press ctrl"),
  );
  const missingUnknownValues = unknownFields.filter(
    (label: string) => !(manualValues[label] ?? "").trim(),
  );

  return <><PageTitle eyebrow="FORM AUTOFILL" title={<>Fill with <span className="gradient-text">care.</span></>} text="UniPilot fills saved profile values, asks you for unknown fields, and waits for explicit approval before submission." /><div className="writing-grid"><div className="card form-card"><div className="card-top"><span className="icon-tile cyan"><ClipboardList size={18} /></span><span className="status-pill muted-pill">REVIEW REQUIRED</span></div>{profileMissing.length > 0 && <div className="notice"><UserRound size={17} /><span><strong>Profile incomplete.</strong> Add your personal details before autofill. Missing: {profileMissing.join(", ")}.</span></div>}<label>GOOGLE FORM OR UNIVERSITY FORM URL<input value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://docs.google.com/forms..." /></label><button className="primary-button full" onClick={autofill} disabled={busy || profileMissing.length > 0}><Zap size={15} /> {busy ? "Detecting fields..." : "Fill detected fields"} <ArrowUpRight size={15} /></button><p className="helper-text"><CheckCircle2 size={14} /> Nothing is submitted until you click Submit.</p></div><div className="card result-card"><div className="card-top"><span className="card-label">AUTOFILL PREVIEW</span><span className="status-pill muted-pill">{busy ? "WORKING" : result ? "READY TO REVIEW" : "WAITING"}</span></div>{busy ? <div className="empty-draft"><Zap size={25} /><strong>Opening form...</strong><span>Detecting questions and filling saved profile values.</span></div> : result ? <div className="autofill-preview">{result.error ? <div className="notice"><span>{result.error}</span></div> : <>{result.title && <><strong>{result.title}</strong><small>{result.filled_count ?? 0} field(s) filled · awaiting your approval</small></>}<div className="filled-list">{(result.filled_fields ?? []).map((field: { label: string; value: string }) => <div key={field.label}><span>{field.label}</span><strong>{field.value}</strong></div>)}</div>  {unknownFields.length > 0 && <div className="unknown-fields"><div className="eyebrow">PROVIDE UNKNOWN VALUES</div>{unknownFields.map((label: string) => <label key={label}><span>{label}</span><input value={manualValues[label] ?? ""} onChange={(event) => setManualValues((current) => ({ ...current, [label]: event.target.value }))} placeholder="Enter the value for this field" /></label>)}</div>}<div className="submission-actions"><button className="primary-button" onClick={submitForm} disabled={submitBusy || missingUnknownValues.length > 0}>{submitBusy ? "Submitting..." : "Submit form"} <ArrowUpRight size={15} /></button>{missingUnknownValues.length > 0 && <small>Complete unknown fields before submission.</small>}</div>{submitResult && <div className={submitResult.submitted ? "notice success-notice" : "notice"}><strong>{submitResult.submitted ? "Submitted successfully." : submitResult.error ? "Submission not completed." : "Submission paused."}</strong>{submitResult.confirmation_preview && <span>{submitResult.confirmation_preview}</span>}{submitResult.reason && <span>{submitResult.reason}</span>}{submitResult.error && <span>{submitResult.error}</span>}</div>}  {result.preview_url && <img className="form-preview" src={`${BACKEND_ORIGIN}${result.preview_url}`} alt="Autofilled form preview" />}</>}</div> : <div className="empty-draft"><ClipboardList size={25} /><strong>No form scanned yet</strong><span>Paste a form URL and UniPilot will fill and preview matching fields.</span></div>}</div></div></>;
}

function Profile({ profile, setProfile, setMissing: setAppMissing }: {
  profile: Record<string, string>;
  setProfile: React.Dispatch<React.SetStateAction<Record<string, string>>>;
  setMissing: React.Dispatch<React.SetStateAction<string[]>>;
}) {
  const [missing, setMissing] = useState<string[]>([]);
  const [saved, setSaved] = useState("");
  React.useEffect(() => {
    fetch(`${API}/profile`).then((response) => response.json()).then((data) => {
      setProfile(data.profile ?? {});
      setMissing(data.missing_fields ?? []);
      setAppMissing(data.missing_fields ?? []);
    }).catch(() => setSaved("Unable to connect to the profile service."));
  }, []);

  async function saveProfile() {
    setSaved("");
    try {
      const response = await fetch(`${API}/profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(profile),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Unable to save profile.");
      setProfile(data.profile ?? profile);
      setMissing(data.missing_fields ?? []);
      setAppMissing(data.missing_fields ?? []);
      setSaved("Profile saved securely on this device.");
    } catch (error) {
      setSaved(error instanceof Error ? error.message : "Unable to save profile.");
    }
  }

  const fields: [string, string][] = [
    ["full_name", "FULL NAME"], ["roll_number", "ROLL NUMBER"], ["email", "EMAIL"],
    ["phone", "PHONE"], ["course", "COURSE"], ["department", "DEPARTMENT"],
    ["semester", "SEMESTER"], ["date_of_birth", "DATE OF BIRTH"], ["address", "ADDRESS"],
    ["linkedin", "LINKEDIN URL"],
  ];
  const completeness = missing.length ? Math.round(((7 - missing.length) / 7) * 100) : 100;

  return <><PageTitle eyebrow="STUDENT PROFILE" title={<>Your details, <span className="gradient-text">reusable.</span></>} text="Complete this once. UniPilot will reuse it for emails, writing, and form autofill." /><div className="profile-grid"><div className="card profile-card"><div className="profile-header"><div className="large-avatar">{profile.full_name ? profile.full_name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase() : "ST"}</div><div><h3>{profile.full_name || "Your profile"}</h3><p>{profile.department || "MMDU student"} · {profile.semester ? `Semester ${profile.semester}` : "Semester not set"}</p></div><button className="primary-button" onClick={saveProfile}>Save profile</button></div><div className="profile-fields">{fields.map(([key, label]) => <label key={key}><span>{label}</span><input value={profile[key] ?? ""} onChange={(event) => setProfile((current) => ({ ...current, [key]: event.target.value }))} /></label>)}</div>{saved && <p className="helper-text">{saved}</p>}</div><div className="card completion-card"><div className="card-top"><span className="card-label">PROFILE HEALTH</span><UserRound size={17} /></div><strong>{Math.max(0, completeness)}%</strong><p>{missing.length ? `Missing required fields: ${missing.join(", ")}` : "Your profile is ready for writing and form autofill."}</p><div className="progress"><i style={{ width: `${Math.max(0, completeness)}%` }} /></div></div></div></>;
}
function Field({ label, value }: { label: string; value: string }) { return <div><span>{label}</span><strong>{value}</strong></div>; }

createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
