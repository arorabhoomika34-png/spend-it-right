import { useEffect, useRef, useState } from "react";
import { AlertTriangle, ArrowRight, Minus, Send, ShieldCheck, Target, TrendingDown, TrendingUp, X } from "lucide-react";
import { inr, views } from "./api";

/* Counts smoothly to a new value so a replan is visible. */
export function Tween({ value, format }) {
  const [shown, setShown] = useState(value);
  const from = useRef(value);
  useEffect(() => {
    const start = from.current;
    const instant = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame, begun;
    const step = (time) => {
      begun ??= time;
      const p = instant ? 1 : Math.min((time - begun) / 500, 1);
      from.current = start + (value - start) * p;
      setShown(from.current);
      if (p < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [value]);
  return format(Math.round(shown));
}

export function Badges({ creator }) {
  return (
    <div className="badges">
      <span className={`badge match-${creator.content_match.split(" ")[0].toLowerCase()}`}>
        <Target size={13} />{creator.content_match === "No evidence" ? "No content evidence" : `${creator.content_match} content match`}
      </span>
      <span className={`badge risk-${creator.review_risk.toLowerCase()}`}>
        <ShieldCheck size={13} />{creator.review_risk} review risk
      </span>
    </div>
  );
}

/* All creators share one log scale, so ranges can be compared by eye. */
export function RangeBar({ creator, scale }) {
  const [low, high] = scale.map((v) => Math.log10(Math.max(v, 1)));
  const at = (v) => `${Math.min(100, Math.max(0, ((Math.log10(Math.max(v, 1)) - low) / (high - low || 1)) * 100))}%`;
  const label = `Expected ${views(creator.expected_views)} views. 80% range ${views(creator.views_low_80)} to ${views(creator.views_high_80)}.`;
  return (
    <div className="range" title={label}>
      <div className="range-track" role="img" aria-label={label}>
        <span className="range-band" style={{ left: at(creator.views_low_80), right: `calc(100% - ${at(creator.views_high_80)})` }} />
        <span className="range-dot" style={{ left: at(creator.expected_views) }} />
      </div>
      <div className="range-text">
        <span>{views(creator.views_low_80)}</span>
        <span>80% range for one post</span>
        <span>{views(creator.views_high_80)}</span>
      </div>
    </div>
  );
}

export function CreatorCard({ creator, scale, active, compared, isNew, onOpen, onCompare }) {
  return (
    <article className={`card creator ${active ? "active" : ""}`}>
      <header>
        <div>
          <h3>{creator.alias}{isNew && <span className="new">New</span>}</h3>
          <p className="muted">{creator.category}</p>
        </div>
        <Badges creator={creator} />
      </header>
      <dl className="figures">
        <div><dt>Expected views</dt><dd>{views(creator.expected_views)}</dd></div>
        <div><dt>Simulated fee</dt><dd>{inr(creator.simulated_price)}</dd></div>
        <div><dt>Share of budget</dt><dd>{creator.budget_share}%</dd></div>
      </dl>
      <RangeBar creator={creator} scale={scale} />
      <footer>
        <label className="check">
          <input type="checkbox" checked={compared} onChange={() => onCompare(creator.alias)} />Compare
        </label>
        <button className="link" onClick={() => onOpen(creator)}>See the evidence<ArrowRight size={15} /></button>
      </footer>
    </article>
  );
}

function Spark({ points }) {
  const max = Math.max(...points, 0.01);
  const path = points.map((v, i) => `${(i / (points.length - 1)) * 96 + 2},${30 - (v / max) * 26}`).join(" ");
  return <svg className="spark" viewBox="0 0 100 34" aria-hidden="true"><polyline points={path} /></svg>;
}

export function TrendPanel({ trend, disagreements }) {
  return (
    <section className="card">
      <h2>Trend Scout</h2>
      {trend.signals.length === 0 && <p className="muted">Too little history for these topics. Trends did not affect this plan.</p>}
      <ul className="signals">
        {trend.signals.map((s) => (
          <li key={s.topic}>
            <div>
              <strong>{s.topic}</strong>
              <span className="muted">{s.mentions} mentions{s.role === "audience" ? " · audience" : ""}</span>
            </div>
            <Spark points={s.history} />
            <div className={`direction ${s.direction.toLowerCase()}`}>
              {s.direction === "Declining" ? <TrendingDown size={15} /> : s.direction === "Stable" ? <Minus size={15} /> : <TrendingUp size={15} />}
              {s.direction} <b>{s.change_pp > 0 ? "+" : ""}{s.change_pp} pts</b>
              <span className="muted">{s.current_share}% → {s.forecast_share}% of posts · {s.confidence.toLowerCase()} signal</span>
            </div>
          </li>
        ))}
      </ul>
      {disagreements.length > 0 && (
        <>
          <h3 className="sub"><AlertTriangle size={15} />Where the agents disagreed</h3>
          <ul className="plain">{disagreements.map((d) => <li key={d}>{d}</li>)}</ul>
        </>
      )}
    </section>
  );
}

export function Drawer({ title, onClose, children }) {
  const close = useRef(null);
  useEffect(() => {
    close.current.focus();
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="backdrop" onClick={onClose}>
      <aside className="drawer" role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <header>
          <h2>{title}</h2>
          <button ref={close} className="icon-button" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </header>
        {children}
      </aside>
    </div>
  );
}

export function Evidence({ creator, scale, inPlan, onAsk }) {
  const effect = creator.trend_effect_pct;
  return (
    <>
      <Badges creator={creator} />
      <h3>Influencer Intel · predicted performance</h3>
      <p className="big">{views(creator.expected_views)} <span className="muted">expected views on the next post</span></p>
      <RangeBar creator={creator} scale={scale} />
      {creator.usual_views != null && <p>Their recent typical post: {views(creator.usual_views)} views.</p>}
      <h3>Campaign Auditor · content evidence</h3>
      <p>{creator.evidence_terms.length ? <>Past content covers: {creator.evidence_terms.map((t) => <span key={t} className="chip">{t}</span>)}</> : "No product-related topics found in past content."}</p>
      {creator.audience_terms.length > 0 && <p>Audience topics: {creator.audience_terms.join(", ")}</p>}
      <h3>Category prior</h3>
      <p>{creator.category_fit ? `${creator.category} is a sensible category for this product. This is a prior, not evidence about this creator.` : `${creator.category} is not a usual category for this product.`}</p>
      <h3>Review risk</h3>
      <p>{creator.review_risk === "Low" ? "No unusual historical pattern was flagged." : "An unusual historical pattern was flagged. It is something to check, not an accusation."}</p>
      <h3>Trend and fee</h3>
      <p>Trend adjustment to this creator's value: {effect > 0 ? "+" : ""}{effect}%.
        {creator.fee_stability_pct != null && ` Still picked in ${creator.fee_stability_pct}% of alternative simulated-fee scenarios.`}</p>
      <h3>What could prove this wrong</h3>
      <ul className="plain">{creator.doubts.map((d) => <li key={d}>{d}</li>)}</ul>
      {inPlan && (
        <div className="row">
          <button className="secondary" onClick={() => onAsk(`Replace ${creator.alias} with a safer alternative`)}>Find a safer replacement</button>
          <button className="secondary" onClick={() => onAsk(`Remove ${creator.alias}`)}>Remove</button>
        </div>
      )}
    </>
  );
}

export function Validation({ info }) {
  if (!info) return <p className="muted">Loading. The free server can take up to a minute to wake.</p>;
  const scale = (v) => `${(v / info.baseline_mae) * 100}%`;
  return (
    <>
      <p>Influencer Intel is a {info.model_type.toLowerCase()} trained by our team using {info.features} features. Posts are split chronologically by upload date, but engagement counts come from a later YouNiverse snapshot, so this is a retrospective evaluation rather than a strict point-in-time backtest.</p>
      <h3>Average miss, in views (lower is better)</h3>
      <div className="bars">
        <div><span>Baseline</span><i style={{ width: scale(info.baseline_mae) }} /><b>{views(info.baseline_mae)}</b></div>
        <div className="ours"><span>Our model</span><i style={{ width: scale(info.mae) }} /><b>{views(info.mae)}</b></div>
      </div>
      <p><strong>{info.improvement_pct}% lower</strong> mean absolute error than the baseline.</p>
      <h3>Does the 80% range hold?</h3>
      <p><strong>{info.coverage_80.toFixed(1)}%</strong> of held-out historical results fell inside it.</p>
      <h3>Where it is weak</h3>
      <ul className="plain">
        <li>Ranges are wide: roughly {info.range_low_factor}× to {info.range_high_factor}× the estimate, the same shape for every creator.</li>
        <li>It explains little of the variation between posts (R² {info.r2.toFixed(2)}). Viral posts are not predictable from these features.</li>
        <li>The trend forecast is typically off by {info.trend_error_pp} percentage points, more than most topic moves.</li>
        <li>Data is historical and treats {info.data_as_of} as today. Creator fees are simulated.</li>
        <li>It predicts views, not sales or return on spend.</li>
      </ul>
      <p className="muted">{info.prediction_source === "live" ? "The model is scoring creators live." : "Creator predictions are batch outputs of the model, stored with the app."}</p>
    </>
  );
}

const QUICK = ["Why this portfolio?", "Make it safer", "Cut the budget to ₹6 lakh", "Maximize reach", "What changed?", "What could go wrong?"];

export function Copilot({ messages, busy, onAsk }) {
  const [text, setText] = useState("");
  const log = useRef(null);
  useEffect(() => { log.current.scrollTo({ top: log.current.scrollHeight, behavior: "smooth" }); }, [messages, busy]);
  const send = (e) => {
    e.preventDefault();
    if (!text.trim() || busy) return;
    onAsk(text.trim());
    setText("");
  };
  return (
    <div className="chat">
      <div className="chat-log" ref={log} aria-live="polite">
        {messages.map((m, i) => <p key={i} className={`bubble ${m.role}`}>{m.text}</p>)}
        {busy && <p className="bubble assistant typing"><i /><i /><i /></p>}
      </div>
      <div className="quick">{QUICK.map((q) => <button key={q} disabled={busy} onClick={() => onAsk(q)}>{q}</button>)}</div>
      <form onSubmit={send}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Why not creator 112?" aria-label="Ask the Copilot" />
        <button type="submit" disabled={busy || !text.trim()} aria-label="Send"><Send size={17} /></button>
      </form>
    </div>
  );
}
