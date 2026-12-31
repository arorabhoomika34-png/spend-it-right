import { useCallback, useEffect, useState } from "react";
import { Check, Download, Info, MessageCircle, RefreshCw, X } from "lucide-react";
import { api, inr, views, PREFERENCES } from "./api";
import { Copilot, CreatorCard, Drawer, Evidence, TrendPanel, Tween, Validation } from "./components";

const EXAMPLES = [
  ["Sunscreen launch", "Launch a sunscreen for college students with a ₹10 lakh budget. Keep the plan conservative."],
  ["Mobile game", "Promote a mobile gaming product with ₹8 lakh. Maximize reach."],
  ["No budget yet", "We are launching a laptop for students."],
];
const GREETING = { role: "assistant", text: "Here's a first plan. Challenge it: ask why, why not, or change the budget. Every figure comes from the model, the data or you." };

function download(plan) {
  const rows = [["Creator", "Category", "Simulated fee (INR)", "Expected views", "Low (80%)", "High (80%)", "Content match", "Review risk"],
    ...plan.creators.map((c) => [c.alias, c.category, c.simulated_price, c.expected_views, c.views_low_80, c.views_high_80, c.content_match, c.review_risk])];
  const csv = rows.map((r) => r.map((v) => `"${v}"`).join(",")).join("\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  link.download = "approved-plan.csv";
  link.click();
  URL.revokeObjectURL(link.href);
}

export default function App() {
  const [brief, setBrief] = useState("");
  const [question, setQuestion] = useState(null);
  const [plan, setPlan] = useState(null);
  const [previous, setPrevious] = useState(null);
  const [changes, setChanges] = useState(null);
  const [messages, setMessages] = useState([GREETING]);
  const [planning, setPlanning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState(null);
  const [open, setOpen] = useState(null);
  const [showValidation, setShowValidation] = useState(false);
  const [compare, setCompare] = useState([]);
  const [focus, setFocus] = useState(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [approval, setApproval] = useState(null); // null | "confirm" | "approved"

  // Also wakes a sleeping free-tier server before the manager presses the button.
  useEffect(() => { api("/model-info").then(setInfo).catch(() => {}); }, []);

  const submit = async (text = brief) => {
    if (!text.trim()) { setError("Tell me what you're planning first."); return; }
    setPlanning(true); setError(""); setQuestion(null);
    try {
      const result = await api("/campaign/from-brief", { brief: text });
      if (result.status === "needs_info") setQuestion(result);
      else {
        setPlan(result.plan); setPrevious(null); setChanges(null); setMessages([GREETING]);
        setCompare([]); setApproval(null);
        window.scrollTo({ top: 0 });
      }
    } catch {
      setError("The planning service didn't answer. It may be waking up: try again in a few seconds.");
    } finally { setPlanning(false); }
  };

  const ask = async (text) => {
    setBusy(true); setOpen(null);
    setMessages((m) => [...m, { role: "user", text }]);
    try {
      const r = await api("/copilot", { message: text, state: plan.state, previous });
      setMessages((m) => [...m, { role: "assistant", text: r.reply }]);
      if (r.plan) { setPrevious(plan.state); setPlan(r.plan); setChanges(r.changes); setApproval(null); setCompare([]); }
      if (r.compare) setCompare(r.compare);
      if (r.action === "approve") setApproval("confirm");
      setFocus(r.focus || null);
    } catch {
      setMessages((m) => [...m, { role: "assistant", text: "I couldn't reach the planning service. Your plan is unchanged." }]);
    } finally { setBusy(false); }
  };

  const toggleCompare = (alias) => setCompare((c) => (c.includes(alias) ? c.filter((a) => a !== alias) : [...c.slice(-1), alias]));
  const closeDrawer = useCallback(() => { setOpen(null); setShowValidation(false); }, []);

  const everyone = plan ? [...plan.creators, ...plan.given_up] : [];
  const scale = everyone.length
    ? [Math.min(...everyone.map((c) => c.views_low_80)), Math.max(...everyone.map((c) => c.views_high_80))] : [1, 10];
  const compared = compare.map((a) => everyone.find((c) => c.alias === a)).filter(Boolean);

  return (
    <>
      <header className="topbar">
        <span className="brand">Spend It <b>Right</b></span>
        <div className="row">
          {plan && <button className="secondary" aria-label="New brief" onClick={() => { setPlan(null); setQuestion(null); }}><RefreshCw size={15} /><span>New brief</span></button>}
          <button className="secondary" onClick={() => setShowValidation(true)}><Info size={15} />Validation</button>
        </div>
      </header>

      {!plan && (
        <main className="landing">
          <h1>What are you planning?</h1>
          <p className="lead">Say it in a sentence. Get a creator budget you can question, change and approve.</p>
          <div className="card brief">
            <textarea value={brief} onChange={(e) => setBrief(e.target.value)} rows={3} aria-label="Campaign brief"
              placeholder="Launch a sunscreen for college students with ₹10 lakh. Keep it conservative."
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
            <button className="primary" disabled={planning} onClick={() => submit()}>
              {planning ? <><RefreshCw size={17} className="spin" />Building your plan…</> : "Plan this campaign"}
            </button>
          </div>
          {question && (
            <div className="bubble assistant ask">
              <p>{question.question}</p>
              <div className="quick">
                {question.options.map((o) => (
                  <button key={o} onClick={() => { const next = `${brief}${question.append}${o}.`; setBrief(next); submit(next); }}>{o}</button>
                ))}
              </div>
            </div>
          )}
          {error && <p className="error" role="alert">{error}</p>}
          <div className="quick examples">{EXAMPLES.map(([label, text]) => <button key={label} onClick={() => { setBrief(text); setQuestion(null); }}>{label}</button>)}</div>
          <ul className="proof">
            <li><b>{info ? `${info.improvement_pct}% lower error` : "Trained model"}</b>than the baseline, tested on later posts</li>
            <li><b>Three agents</b>trends, performance and content audit</li>
            <li><b>Private</b>creator names hidden; fees are simulated</li>
          </ul>
        </main>
      )}

      {plan && (
        <main className="workspace">
          <div className="results" key={JSON.stringify(plan.state)}>
            <div>
              <p className="muted">{PREFERENCES[plan.state.preference]} plan · {inr(plan.budget)} · data as of {plan.data_as_of}</p>
              <h1>{plan.state.goal}</h1>
            </div>
            {changes && (
              <div className="changes" role="status">
                <b>Plan updated.</b> Expected views {changes.views_delta >= 0 ? "+" : "−"}{views(Math.abs(changes.views_delta))},
                spend {changes.spend_delta >= 0 ? "+" : "−"}{inr(Math.abs(changes.spend_delta))}.
                {changes.added.length > 0 && ` Added ${changes.added.join(", ")}.`}
                {changes.removed.length > 0 && ` Removed ${changes.removed.join(", ")}.`}
                <button className="icon-button" onClick={() => setChanges(null)} aria-label="Dismiss"><X size={15} /></button>
              </div>
            )}
            <dl className="stats">
              <div><dt>Allocated</dt><dd><Tween value={plan.total_spend} format={inr} /></dd><small>{inr(plan.budget_remaining)} unallocated</small></div>
              <div><dt>Expected views</dt><dd><Tween value={plan.expected_total_views} format={views} /></dd><small>Creator estimates added up</small></div>
              <div><dt>Creators</dt><dd>{plan.creators_selected}</dd><small>{plan.creators.filter((c) => c.review_risk === "Low").length} low review risk</small></div>
              <div><dt>Content match</dt><dd>{plan.creators.filter((c) => c.content_match === "High").length} high</dd><small>{plan.creators.filter((c) => c.content_match === "Medium").length} medium</small></div>
            </dl>

            <div className="decision-grid">
              <section className="portfolio-pane">
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">Recommended portfolio</p>
                    <h2>{plan.creators_selected} creators selected</h2>
                  </div>
                  <span className="portfolio-note">{inr(plan.total_spend)} allocated</span>
                </div>

                {plan.creators.length === 0 && <p className="card">{plan.warnings[0]}</p>}
                <div className="creators compact">
                  {plan.creators.map((c) => (
                    <CreatorCard key={c.alias} creator={c} scale={scale} active={focus === c.alias} isNew={changes?.added.includes(c.alias)}
                      compared={compare.includes(c.alias)} onOpen={setOpen} onCompare={toggleCompare} />
                  ))}
                </div>

                {compared.length === 2 && (
                  <section className="card comparison-card">
                    <div className="section-heading"><div><p className="eyebrow">Decision check</p><h2>Side by side</h2></div></div>
                    <table>
                      <thead><tr><th />{compared.map((c) => <th key={c.alias}>{c.alias}</th>)}</tr></thead>
                      <tbody>
                        {[["Expected views", (c) => views(c.expected_views)], ["Low end", (c) => views(c.views_low_80)],
                          ["Simulated fee", (c) => inr(c.simulated_price)], ["Views per ₹1,000", (c) => Math.round((c.expected_views / c.simulated_price) * 1000).toLocaleString("en-IN")],
                          ["Content match", (c) => c.content_match], ["Review risk", (c) => c.review_risk]].map(([label, get]) => (
                          <tr key={label}><th>{label}</th>{compared.map((c) => <td key={c.alias}>{get(c)}</td>)}</tr>
                        ))}
                      </tbody>
                    </table>
                  </section>
                )}
              </section>

              <aside className="intelligence-rail">
                <div className="rail-stack">
                  <TrendPanel trend={plan.trend_scout} disagreements={plan.disagreements} />

                  {plan.given_up.length > 0 && (
                    <details className="card compact-detail">
                      <summary>What was given up <span>{plan.given_up.length}</span></summary>
                      <ul className="given">
                        {plan.given_up.slice(0, 4).map((c) => (
                          <li key={c.alias}>
                            <div><b>{c.alias}</b><p className="muted">{views(c.expected_views)} · {inr(c.simulated_price)}</p></div>
                            <button className="link" onClick={() => setOpen(c)}>Evidence</button>
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}

                  <details className="card compact-detail">
                    <summary>What could prove this wrong <span>{plan.warnings.length}</span></summary>
                    <ul className="plain">{plan.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
                  </details>

                  {plan.creators.length > 0 && (
                    <section className="card approve compact-approve">
                      {approval === "approved" ? (
                        <>
                          <p><Check size={18} /><b>Plan approved.</b> {inr(plan.total_spend)} across {plan.creators_selected} creators.</p>
                          <button className="secondary" onClick={() => download(plan)}><Download size={15} />Download CSV</button>
                        </>
                      ) : approval === "confirm" ? (
                        <>
                          <p>Approve {inr(plan.total_spend)} across {plan.creators_selected} creators? Check any manual-review flags first.</p>
                          <div className="row">
                            <button className="primary" onClick={() => setApproval("approved")}>Confirm</button>
                            <button className="secondary" onClick={() => setApproval(null)}>Keep editing</button>
                          </div>
                        </>
                      ) : (
                        <>
                          <div><p className="eyebrow">Decision ready</p><p>Happy with this mix?</p></div>
                          <button className="primary" onClick={() => setApproval("confirm")}>Approve plan</button>
                        </>
                      )}
                    </section>
                  )}
                </div>

                <section className={`copilot embedded ${chatOpen ? "open" : ""}`} aria-label="Campaign Copilot">
                  <header>
                    <div><p className="eyebrow">Challenge the plan</p><h2>Ask the Copilot</h2></div>
                    <button className="icon-button mobile-only" onClick={() => setChatOpen(false)} aria-label="Close Copilot"><X size={18} /></button>
                  </header>
                  <Copilot messages={messages} busy={busy} onAsk={ask} />
                </section>
              </aside>
            </div>
          </div>

          {!chatOpen && <button className="fab mobile-only" onClick={() => setChatOpen(true)}><MessageCircle size={18} />Ask the Copilot</button>}
        </main>
      )}

      {open && (
        <Drawer title={open.alias} onClose={closeDrawer}>
          <Evidence creator={open} scale={scale} inPlan={plan.creators.some((c) => c.alias === open.alias)} onAsk={ask} />
        </Drawer>
      )}
      {showValidation && <Drawer title="Model validation" onClose={closeDrawer}><Validation info={info} /></Drawer>}
    </>
  );
}
