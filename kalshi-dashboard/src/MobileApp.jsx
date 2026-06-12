import React, { useState, useEffect, useCallback, useRef } from 'react';

const API = 'http://localhost:8001';
const POLL_MS = 30_000;

// ─── Tiny helpers ─────────────────────────────────────────────────────────────
const fmtPrice = (n) => n == null ? '—' : `$${Number(n).toFixed(2)}`;
const fmtPct   = (n) => n == null ? '—' : `${Number(n) >= 0 ? '+' : ''}${Number(n).toFixed(1)}%`;
const fmtK     = (n) => n == null ? '—' : n >= 1e9 ? `$${(n/1e9).toFixed(1)}B` : n >= 1e6 ? `$${(n/1e6).toFixed(0)}M` : `$${n.toFixed(0)}`;
const score100 = (s) => Math.round((s ?? 0) * 100);

const RATING_STYLE = {
  BUY:  { bg: '#dcfce7', text: '#15803d', border: '#86efac' },
  HOLD: { bg: '#fef9c3', text: '#854d0e', border: '#fde047' },
  SELL: { bg: '#fee2e2', text: '#b91c1c', border: '#fca5a5' },
};

// ─── Icons (inline SVG to keep bundle lean) ──────────────────────────────────
const Icon = ({ d, size = 20, color = 'currentColor', ...rest }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
    stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...rest}>
    <path d={d} />
  </svg>
);
const IcoRefresh  = () => <Icon d="M23 4v6h-6M1 20v-6h6M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" />;
const IcoBot      = () => <Icon d="M12 8V4H8M4 8h16l1 12H3L4 8zm4 4v4m4-4v4m4-4v4" />;
const IcoFile     = () => <Icon d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />;
const IcoTrend    = () => <Icon d="M23 6l-9.5 9.5-5-5L1 18" />;
const IcoCog      = () => <Icon d="M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16zm0-6a2 2 0 1 0 0-4 2 2 0 0 0 0 4z" />;
const IcoX        = () => <Icon d="M18 6 6 18M6 6l12 12" />;
const IcoChevDown = () => <Icon d="M6 9l6 6 6-6" />;
const IcoChevUp   = () => <Icon d="M18 15l-6-6-6 6" />;
const IcoLock     = () => <Icon d="M19 11H5a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7a2 2 0 0 0-2-2zM7 11V7a5 5 0 0 1 10 0v4" />;
const IcoWifi     = () => <Icon d="M5 12.55a11 11 0 0 1 14.08 0M1.42 9a16 16 0 0 1 21.16 0M8.53 16.11a6 6 0 0 1 6.95 0M12 20h.01" />;
const IcoAlert    = () => <Icon d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0zM12 9v4m0 4h.01" />;

// ─── Score Ring ───────────────────────────────────────────────────────────────
function ScoreRing({ score }) {
  const r = 20, cx = 26, cy = 26, stroke = 5;
  const circ = 2 * Math.PI * r;
  const pct = score / 100;
  const color = score >= 70 ? '#10b981' : score >= 40 ? '#f59e0b' : '#64748b';
  return (
    <svg width={52} height={52} style={{ flexShrink: 0 }}>
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="#1e293b" strokeWidth={stroke} />
      <circle cx={cx} cy={cy} r={r} fill="none" stroke={color} strokeWidth={stroke}
        strokeDasharray={circ} strokeDashoffset={circ * (1 - pct)}
        strokeLinecap="round" transform={`rotate(-90 ${cx} ${cy})`} />
      <text x={cx} y={cy + 1} textAnchor="middle" dominantBaseline="middle"
        fill={color} fontSize={11} fontWeight="700">{score}</text>
    </svg>
  );
}

// ─── Period Badge ─────────────────────────────────────────────────────────────
function PeriodBadge({ label }) {
  return (
    <span style={{
      background: '#fef2f2', color: '#dc2626', border: '1px solid #fca5a5',
      borderRadius: 4, padding: '1px 5px', fontSize: 10, fontWeight: 700,
      letterSpacing: '0.05em', textTransform: 'uppercase'
    }}>{label}</span>
  );
}

// ─── Signal Card ──────────────────────────────────────────────────────────────
function SignalCard({ s, onTap, onReport, hasReport }) {
  const score = score100(s.composite_score);
  return (
    <div onClick={() => onTap(s)} style={{
      background: '#1e293b', borderRadius: 16, padding: '16px',
      border: score >= 70 ? '1px solid #065f46' : '1px solid #334155',
      cursor: 'pointer', WebkitTapHighlightColor: 'transparent',
      position: 'relative', overflow: 'hidden',
    }}>
      {/* Top row */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 12 }}>
        <ScoreRing score={score} />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span style={{ color: '#f1f5f9', fontWeight: 800, fontSize: 20, fontFamily: 'monospace' }}>
              {s.ticker}
            </span>
            {s.is_at_1y_low && <PeriodBadge label="1Y LOW" />}
            {s.is_at_6m_low && <PeriodBadge label="6M LOW" />}
            {s.is_at_1m_low && <PeriodBadge label="1M LOW" />}
            {s.is_oversold && (
              <span style={{ background: '#3b0764', color: '#c4b5fd', border: '1px solid #7c3aed',
                borderRadius: 4, padding: '1px 5px', fontSize: 10, fontWeight: 700 }}>RSI&lt;30</span>
            )}
          </div>
          <div style={{ color: '#94a3b8', fontSize: 12, marginTop: 2 }}>
            {fmtPrice(s.current_price)}
          </div>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{ color: '#94a3b8', fontSize: 10, marginBottom: 2 }}>Above 1Y Low</div>
          <div style={{ color: s.pct_above_1y < 3 ? '#10b981' : '#f1f5f9', fontWeight: 700, fontSize: 14 }}>
            +{Number(s.pct_above_1y ?? 0).toFixed(1)}%
          </div>
        </div>
      </div>

      {/* Bar row */}
      <div style={{ display: 'flex', gap: 6 }}>
        {[['1Y', s.score_1y], ['6M', s.score_6m], ['1M', s.score_1m]].map(([lbl, val]) => {
          const pct = Math.round((val ?? 0) * 100);
          return (
            <div key={lbl} style={{ flex: 1 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 3 }}>
                <span style={{ color: '#64748b', fontSize: 10 }}>{lbl}</span>
                <span style={{ color: '#94a3b8', fontSize: 10, fontWeight: 600 }}>{pct}</span>
              </div>
              <div style={{ height: 4, background: '#0f172a', borderRadius: 2 }}>
                <div style={{ height: 4, width: `${pct}%`, background: pct >= 70 ? '#10b981' : pct >= 40 ? '#f59e0b' : '#475569', borderRadius: 2, transition: 'width 0.4s' }} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Research button */}
      <button
        onClick={(e) => { e.stopPropagation(); onReport(s.ticker); }}
        style={{
          marginTop: 12, width: '100%', padding: '8px 0', borderRadius: 8,
          background: hasReport ? '#1d4ed8' : '#0f172a',
          color: hasReport ? '#bfdbfe' : '#475569',
          border: `1px solid ${hasReport ? '#3b82f6' : '#1e293b'}`,
          fontSize: 12, fontWeight: 700, cursor: 'pointer',
          display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
        }}
      >
        <IcoFile />
        {hasReport ? 'View Research Report' : 'Generate Research Report'}
      </button>
    </div>
  );
}

// ─── Report Sheet ─────────────────────────────────────────────────────────────
function ReportSheet({ report, ticker, generating, onClose, onRefresh }) {
  const r = report;
  const rStyle = RATING_STYLE[r?.rating] || RATING_STYLE.HOLD;

  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 100, background: 'rgba(0,0,0,0.8)',
      display: 'flex', flexDirection: 'column', justifyContent: 'flex-end',
    }} onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div style={{
        background: '#0f172a', borderRadius: '20px 20px 0 0',
        maxHeight: '92vh', overflow: 'hidden', display: 'flex', flexDirection: 'column',
        paddingBottom: 'env(safe-area-inset-bottom)',
      }}>
        {/* Handle bar */}
        <div style={{ display: 'flex', justifyContent: 'center', padding: '12px 0 4px' }}>
          <div style={{ width: 36, height: 4, background: '#334155', borderRadius: 2 }} />
        </div>

        {/* Header */}
        <div style={{ padding: '0 20px 16px', display: 'flex', alignItems: 'center', gap: 12 }}>
          <div style={{ flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <span style={{ color: '#f1f5f9', fontWeight: 800, fontSize: 22, fontFamily: 'monospace' }}>
                {ticker}
              </span>
              {r?.rating && (
                <span style={{
                  background: rStyle.bg, color: rStyle.text, border: `1px solid ${rStyle.border}`,
                  borderRadius: 20, padding: '3px 10px', fontSize: 12, fontWeight: 800,
                }}>{r.rating}</span>
              )}
              {r?.conviction && (
                <span style={{ color: '#64748b', fontSize: 11, fontWeight: 700 }}>{r.conviction}</span>
              )}
            </div>
            {r && (
              <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>
                {r.fundamentals?.business?.name || ''} · Generated {r.generated_at ? new Date(r.generated_at).toLocaleDateString() : '—'}
              </div>
            )}
          </div>
          <button onClick={onClose} style={{ background: '#1e293b', border: 'none', borderRadius: '50%', width: 36, height: 36, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94a3b8', flexShrink: 0 }}>
            <IcoX />
          </button>
        </div>

        {/* Content */}
        <div style={{ overflowY: 'auto', flex: 1, padding: '0 20px 24px' }}>
          {generating && !r ? (
            <div style={{ textAlign: 'center', padding: '60px 0', color: '#64748b' }}>
              <div style={{ fontSize: 40, marginBottom: 12 }}>🤖</div>
              <div style={{ color: '#94a3b8', fontWeight: 600, fontSize: 15 }}>Claude is writing your report…</div>
              <div style={{ fontSize: 12, marginTop: 8 }}>Fetching financials · Analyzing cash flows · Writing 10-year thesis</div>
              <div style={{ fontSize: 11, marginTop: 4, color: '#475569' }}>~20-30 seconds</div>
            </div>
          ) : r ? (
            <ReportBody report={r} onRefresh={() => onRefresh(ticker, true)} />
          ) : (
            <div style={{ textAlign: 'center', padding: '60px 0', color: '#475569' }}>
              No report available.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Metric({ label, value, highlight }) {
  return (
    <div style={{
      background: highlight ? '#052e16' : '#1e293b',
      border: `1px solid ${highlight ? '#065f46' : '#334155'}`,
      borderRadius: 10, padding: '10px 8px', textAlign: 'center',
    }}>
      <div style={{ color: '#64748b', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{label}</div>
      <div style={{ color: highlight ? '#34d399' : '#e2e8f0', fontWeight: 700, fontSize: 13, marginTop: 3 }}>{value ?? '—'}</div>
    </div>
  );
}

function Section({ title, children }) {
  const [open, setOpen] = useState(true);
  return (
    <div style={{ marginBottom: 16, background: '#1e293b', borderRadius: 14, overflow: 'hidden' }}>
      <button onClick={() => setOpen(o => !o)} style={{
        width: '100%', padding: '13px 16px', background: 'none', border: 'none',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        color: '#94a3b8', fontSize: 12, fontWeight: 700, letterSpacing: '0.06em',
        textTransform: 'uppercase', cursor: 'pointer',
      }}>
        {title}
        {open ? <IcoChevUp /> : <IcoChevDown />}
      </button>
      {open && <div style={{ padding: '0 16px 16px', color: '#cbd5e1', fontSize: 14, lineHeight: 1.6 }}>{children}</div>}
    </div>
  );
}

function ReportBody({ report: r, onRefresh }) {
  const v = r.fundamentals?.valuation || {};
  const inc = r.fundamentals?.income_statement || {};
  const bal = r.fundamentals?.balance_sheet || {};
  const cf = r.fundamentals?.cash_flows || {};

  return (
    <div>
      {/* Price targets hero */}
      <div style={{
        background: 'linear-gradient(135deg, #052e16 0%, #0c1a3a 100%)',
        borderRadius: 16, padding: '20px 16px', marginBottom: 16,
        border: '1px solid #065f46',
      }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
          {[
            ['Current', fmtPrice(r.current_price), false],
            ['1Y Target', fmtPrice(r.price_target_1y), true],
            ['10Y Target', fmtPrice(r.price_target_10y), true],
            ['10Y Upside', fmtPct(r.upside_pct_10y), r.upside_pct_10y > 0],
          ].map(([label, val, hi]) => (
            <div key={label} style={{ textAlign: 'center' }}>
              <div style={{ color: '#64748b', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{label}</div>
              <div style={{ color: hi ? '#34d399' : '#f1f5f9', fontWeight: 800, fontSize: hi ? 20 : 16, marginTop: 2 }}>{val}</div>
              {label === '1Y Target' && r.upside_pct_1y != null && (
                <div style={{ color: '#86efac', fontSize: 11 }}>{fmtPct(r.upside_pct_1y)} upside</div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Summary */}
      {r.executive_summary && (
        <div style={{
          background: '#0c1a3a', border: '1px solid #1e40af', borderRadius: 12,
          padding: '14px 16px', marginBottom: 16, color: '#bfdbfe', fontSize: 14, lineHeight: 1.6,
        }}>
          {r.executive_summary}
        </div>
      )}

      {/* Key metrics grid */}
      <Section title="Key Metrics">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
          <Metric label="P/E TTM" value={v.pe_trailing ? `${Number(v.pe_trailing).toFixed(1)}x` : null} />
          <Metric label="P/E Fwd" value={v.pe_forward ? `${Number(v.pe_forward).toFixed(1)}x` : null} />
          <Metric label="EV/EBITDA" value={v.ev_ebitda ? `${Number(v.ev_ebitda).toFixed(1)}x` : null} />
          <Metric label="Rev CAGR 3Y" value={inc.revenue_growth_3y_cagr_pct ? `${Number(inc.revenue_growth_3y_cagr_pct).toFixed(1)}%` : null} highlight={inc.revenue_growth_3y_cagr_pct > 10} />
          <Metric label="Net Margin" value={inc.net_margin_pct != null ? `${inc.net_margin_pct}%` : null} highlight={inc.net_margin_pct > 15} />
          <Metric label="ROE" value={bal.return_on_equity_pct != null ? `${bal.return_on_equity_pct}%` : null} highlight={bal.return_on_equity_pct > 15} />
          <Metric label="FCF Yield" value={cf.fcf_yield_pct != null ? `${cf.fcf_yield_pct}%` : null} highlight={cf.fcf_yield_pct > 3} />
          <Metric label="Debt/Eq" value={bal.debt_to_equity ? `${Number(bal.debt_to_equity).toFixed(2)}x` : null} />
          <Metric label="Beta" value={v.beta ? Number(v.beta).toFixed(2) : null} />
        </div>
      </Section>

      {/* Cash flows */}
      {r.cash_flow_assessment && (
        <Section title="Cash Flow Assessment">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 12 }}>
            <Metric label="Free Cash Flow" value={cf.free_cash_flow_b != null ? `$${cf.free_cash_flow_b}B` : null} highlight={cf.free_cash_flow_b > 0} />
            <Metric label="FCF Margin" value={cf.fcf_margin_pct != null ? `${cf.fcf_margin_pct}%` : null} highlight={cf.fcf_margin_pct > 10} />
          </div>
          <p style={{ margin: 0 }}>{r.cash_flow_assessment}</p>
        </Section>
      )}

      {/* Fundamentals */}
      {r.fundamentals_breakdown && (
        <Section title="Fundamentals Breakdown">
          <p style={{ margin: 0 }}>{r.fundamentals_breakdown}</p>
        </Section>
      )}

      {/* Business model */}
      {r.business_model_assessment && (
        <Section title="Business Model">
          <p style={{ margin: 0 }}>{r.business_model_assessment}</p>
        </Section>
      )}

      {/* 10-Year thesis */}
      {r.ten_year_thesis && (
        <Section title="10-Year Investment Thesis">
          <p style={{ margin: 0 }}>{r.ten_year_thesis}</p>
        </Section>
      )}

      {/* Risks & catalysts */}
      {(r.key_risks?.length > 0 || r.catalysts?.length > 0) && (
        <Section title="Risks & Catalysts">
          {r.catalysts?.length > 0 && (
            <div style={{ marginBottom: 12 }}>
              <div style={{ color: '#34d399', fontSize: 11, fontWeight: 700, marginBottom: 6, textTransform: 'uppercase' }}>Catalysts</div>
              {r.catalysts.map((c, i) => (
                <div key={i} style={{ display: 'flex', gap: 8, marginBottom: 6 }}>
                  <span style={{ color: '#34d399', flexShrink: 0 }}>↑</span>
                  <span>{c}</span>
                </div>
              ))}
            </div>
          )}
          {r.key_risks?.length > 0 && (
            <div>
              <div style={{ color: '#f87171', fontSize: 11, fontWeight: 700, marginBottom: 6, textTransform: 'uppercase' }}>Risks</div>
              {r.key_risks.map((risk, i) => (
                <div key={i} style={{ display: 'flex', gap: 8, marginBottom: 6 }}>
                  <span style={{ color: '#f87171', flexShrink: 0 }}>▲</span>
                  <span>{risk}</span>
                </div>
              ))}
            </div>
          )}
        </Section>
      )}

      <button onClick={onRefresh} style={{
        width: '100%', padding: '12px 0', borderRadius: 12, marginTop: 4,
        background: 'none', border: '1px solid #334155', color: '#64748b',
        fontSize: 13, cursor: 'pointer', display: 'flex', alignItems: 'center',
        justifyContent: 'center', gap: 8,
      }}>
        <IcoRefresh /> Refresh Report
      </button>
    </div>
  );
}

// ─── Reports Tab ─────────────────────────────────────────────────────────────
function ReportsTab({ reports, onView }) {
  if (reports.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: '80px 24px', color: '#475569' }}>
        <div style={{ fontSize: 48, marginBottom: 16 }}>📄</div>
        <div style={{ color: '#94a3b8', fontWeight: 600, fontSize: 16 }}>No reports yet</div>
        <div style={{ fontSize: 13, marginTop: 8 }}>Tap "Generate Research Report" on any signal to create one</div>
      </div>
    );
  }
  return (
    <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: 12 }}>
      {reports.map(r => {
        const rStyle = RATING_STYLE[r.rating] || RATING_STYLE.HOLD;
        return (
          <button key={r.ticker} onClick={() => onView(r.ticker)} style={{
            background: '#1e293b', border: '1px solid #334155', borderRadius: 16,
            padding: '16px', textAlign: 'left', cursor: 'pointer', width: '100%',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
              <span style={{ color: '#f1f5f9', fontWeight: 800, fontSize: 18, fontFamily: 'monospace' }}>{r.ticker}</span>
              {r.rating && (
                <span style={{ background: rStyle.bg, color: rStyle.text, border: `1px solid ${rStyle.border}`, borderRadius: 20, padding: '2px 10px', fontSize: 11, fontWeight: 800 }}>{r.rating}</span>
              )}
              {r.conviction && <span style={{ color: '#64748b', fontSize: 11 }}>{r.conviction}</span>}
            </div>
            {r.executive_summary && (
              <p style={{ color: '#94a3b8', fontSize: 13, lineHeight: 1.5, margin: '0 0 10px', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                {r.executive_summary}
              </p>
            )}
            <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
              {r.current_price && <span style={{ color: '#64748b', fontSize: 12 }}>Now: {fmtPrice(r.current_price)}</span>}
              {r.price_target_1y && <span style={{ color: '#34d399', fontSize: 12 }}>1Y: {fmtPrice(r.price_target_1y)} ({fmtPct(r.upside_pct_1y)})</span>}
              {r.price_target_10y && <span style={{ color: '#818cf8', fontSize: 12 }}>10Y: {fmtPrice(r.price_target_10y)}</span>}
            </div>
          </button>
        );
      })}
    </div>
  );
}

// ─── Sector Tab ──────────────────────────────────────────────────────────────

const STANCE_STYLE = {
  'RISK-ON':  { bg: '#052e16', text: '#34d399', border: '#065f46' },
  'RISK-OFF': { bg: '#450a0a', text: '#f87171', border: '#7f1d1d' },
  'NEUTRAL':  { bg: '#1e293b', text: '#94a3b8', border: '#334155' },
};

const SECTOR_EMOJI = {
  XLK: '💻', XLC: '📡', XLY: '🛍️', XLP: '🛒', XLF: '🏦',
  XLV: '🏥', XLI: '⚙️', XLB: '🏗️', XLE: '⛽', XLRE: '🏠', XLU: '⚡',
};

function SectorCard({ s }) {
  const chg = s.chg_1d_pct;
  const color = chg == null ? '#64748b' : chg >= 0 ? '#34d399' : '#f87171';
  return (
    <div style={{ background: '#1e293b', borderRadius: 14, padding: '14px 16px', border: `1px solid ${chg >= 0 ? '#065f46' : '#450a0a'}` }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: 20 }}>{SECTOR_EMOJI[s.symbol] || '📊'}</span>
          <div>
            <div style={{ color: '#f1f5f9', fontWeight: 700, fontSize: 14 }}>{s.name}</div>
            <div style={{ color: '#475569', fontSize: 11, fontFamily: 'monospace' }}>{s.symbol} · ${s.price}</div>
          </div>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{ color, fontWeight: 800, fontSize: 18 }}>
            {chg == null ? '—' : `${chg >= 0 ? '+' : ''}${chg.toFixed(2)}%`}
          </div>
          <div style={{ color: '#475569', fontSize: 10 }}>today</div>
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 6 }}>
        {[['1W', s.chg_1w_pct], ['1M', s.chg_1m_pct], ['3M', s.chg_3m_pct], ['YTD', s.ytd_pct]].map(([lbl, val]) => (
          <div key={lbl} style={{ textAlign: 'center', background: '#0f172a', borderRadius: 8, padding: '6px 4px' }}>
            <div style={{ color: '#475569', fontSize: 9, textTransform: 'uppercase' }}>{lbl}</div>
            <div style={{ color: val == null ? '#334155' : val >= 0 ? '#34d399' : '#f87171', fontWeight: 700, fontSize: 12 }}>
              {val == null ? '—' : `${val >= 0 ? '+' : ''}${val.toFixed(1)}%`}
            </div>
          </div>
        ))}
      </div>
      <div style={{ display: 'flex', gap: 6, marginTop: 8, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 10, color: '#64748b' }}>RSI {s.rsi ?? '—'}</span>
        <span style={{ color: '#334155' }}>·</span>
        <span style={{ fontSize: 10, color: s.trend === 'bullish' ? '#34d399' : s.trend === 'bearish' ? '#f87171' : '#64748b' }}>
          {s.trend ?? '—'}
        </span>
        <span style={{ color: '#334155' }}>·</span>
        <span style={{ fontSize: 10, color: s.above_sma200 ? '#34d399' : '#f87171' }}>
          {s.above_sma200 ? '↑ 200SMA' : '↓ 200SMA'}
        </span>
        {s.macd_bullish && <span style={{ fontSize: 10, color: '#818cf8' }}>MACD ↑</span>}
      </div>
    </div>
  );
}

function SectorsTab({ onGenerate }) {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [innerTab, setInnerTab] = useState('sectors');

  const load = async () => {
    try {
      const res = await fetch(`${API}/sectors/today`);
      if (res.ok) setReport(await res.json());
    } catch {}
    setLoading(false);
  };

  useEffect(() => { load(); }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    await fetch(`${API}/sectors/generate?force=true`, { method: 'POST' });
    setTimeout(() => { load(); setGenerating(false); }, 30000);
  };

  const stance = report?.overall_stance;
  const stStyle = STANCE_STYLE[stance] || STANCE_STYLE['NEUTRAL'];

  return (
    <div style={{ padding: '16px' }}>
      {/* Header row */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
        <div>
          <div style={{ color: '#f1f5f9', fontWeight: 800, fontSize: 18 }}>Sector Report</div>
          {report?.date && <div style={{ color: '#475569', fontSize: 12 }}>{report.date}</div>}
        </div>
        <button onClick={handleGenerate} disabled={generating} style={{
          background: generating ? '#1e293b' : '#10b981', border: 'none', borderRadius: 12,
          padding: '10px 16px', color: '#fff', fontWeight: 700, fontSize: 13, cursor: 'pointer',
          opacity: generating ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: 6,
        }}>
          {generating ? '⏳ Writing…' : '⟳ Refresh'}
        </button>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: '60px 0', color: '#64748b' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>📊</div>
          <div style={{ color: '#94a3b8', fontWeight: 600 }}>Loading sector report…</div>
        </div>
      ) : !report ? (
        <div style={{ textAlign: 'center', padding: '60px 0', color: '#64748b' }}>
          <div style={{ fontSize: 48, marginBottom: 16 }}>🏗️</div>
          <div style={{ color: '#94a3b8', fontWeight: 600, fontSize: 16 }}>No sector report yet</div>
          <div style={{ fontSize: 13, marginTop: 8, marginBottom: 24 }}>
            Tap Refresh to generate today's report.<br />Requires ANTHROPIC_API_KEY.
          </div>
          <button onClick={handleGenerate} disabled={generating} style={{
            background: '#10b981', border: 'none', borderRadius: 14, padding: '14px 28px',
            color: '#fff', fontWeight: 800, fontSize: 15, cursor: 'pointer',
          }}>
            {generating ? '⏳ Generating…' : 'Generate Now'}
          </button>
        </div>
      ) : (
        <div>
          {/* Stance badge */}
          {stance && (
            <div style={{ background: stStyle.bg, border: `1px solid ${stStyle.border}`, borderRadius: 14, padding: '14px 16px', marginBottom: 16 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div>
                  <div style={{ color: stStyle.text, fontWeight: 800, fontSize: 16 }}>{stance}</div>
                  <div style={{ color: '#64748b', fontSize: 11 }}>{report.conviction} conviction</div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ color: '#64748b', fontSize: 10 }}>Best Sector</div>
                  <div style={{ color: '#34d399', fontWeight: 700, fontSize: 14 }}>{report.top_sector}</div>
                  <div style={{ color: '#64748b', fontSize: 10, marginTop: 4 }}>Weakest</div>
                  <div style={{ color: '#f87171', fontWeight: 700, fontSize: 14 }}>{report.weakest_sector}</div>
                </div>
              </div>
            </div>
          )}

          {/* Market summary */}
          {report.market_summary && (
            <div style={{ background: '#0c1a3a', border: '1px solid #1e40af', borderRadius: 12, padding: '14px 16px', marginBottom: 16, color: '#bfdbfe', fontSize: 14, lineHeight: 1.6 }}>
              {report.market_summary}
            </div>
          )}

          {/* Inner tabs */}
          <div style={{ display: 'flex', gap: 0, marginBottom: 16, background: '#1e293b', borderRadius: 12, padding: 4 }}>
            {[['sectors', 'Sectors'], ['insights', 'Insights'], ['movers', 'Movers']].map(([id, label]) => (
              <button key={id} onClick={() => setInnerTab(id)} style={{
                flex: 1, padding: '8px 0', borderRadius: 10, border: 'none',
                background: innerTab === id ? '#0f172a' : 'none',
                color: innerTab === id ? '#f1f5f9' : '#64748b',
                fontWeight: 700, fontSize: 12, cursor: 'pointer',
                textTransform: 'uppercase', letterSpacing: '0.04em',
              }}>{label}</button>
            ))}
          </div>

          {innerTab === 'sectors' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {(report.sectors || []).map(s => (
                <div key={s.symbol}>
                  <SectorCard s={s} />
                  {report.sector_narratives?.[s.symbol] && (
                    <div style={{ background: '#1e293b', borderRadius: '0 0 14px 14px', padding: '10px 16px', marginTop: -6, borderTop: '1px solid #0f172a', color: '#94a3b8', fontSize: 13, lineHeight: 1.5 }}>
                      {report.sector_narratives[s.symbol]}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {innerTab === 'insights' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {report.sector_rotation && (
                <div style={{ background: '#1e293b', borderRadius: 14, padding: '16px' }}>
                  <div style={{ color: '#818cf8', fontWeight: 700, fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 8 }}>Sector Rotation</div>
                  <p style={{ color: '#cbd5e1', fontSize: 14, lineHeight: 1.6, margin: 0 }}>{report.sector_rotation}</p>
                </div>
              )}
              {report.actionable_insights?.length > 0 && (
                <div style={{ background: '#1e293b', borderRadius: 14, padding: '16px' }}>
                  <div style={{ color: '#34d399', fontWeight: 700, fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 10 }}>Actionable Insights</div>
                  {report.actionable_insights.map((ins, i) => (
                    <div key={i} style={{ display: 'flex', gap: 10, marginBottom: 10, paddingBottom: 10, borderBottom: i < report.actionable_insights.length - 1 ? '1px solid #0f172a' : 'none' }}>
                      <span style={{ color: '#34d399', fontWeight: 800, fontSize: 16, flexShrink: 0 }}>→</span>
                      <span style={{ color: '#cbd5e1', fontSize: 14, lineHeight: 1.5 }}>{ins}</span>
                    </div>
                  ))}
                </div>
              )}
              {report.risks_to_watch?.length > 0 && (
                <div style={{ background: '#1e293b', borderRadius: 14, padding: '16px' }}>
                  <div style={{ color: '#f87171', fontWeight: 700, fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 10 }}>Risks to Watch</div>
                  {report.risks_to_watch.map((risk, i) => (
                    <div key={i} style={{ display: 'flex', gap: 10, marginBottom: 8 }}>
                      <span style={{ color: '#f87171', flexShrink: 0 }}>▲</span>
                      <span style={{ color: '#94a3b8', fontSize: 14 }}>{risk}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {innerTab === 'movers' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {report.top_gainers?.length > 0 && (
                <div style={{ background: '#1e293b', borderRadius: 14, padding: '16px' }}>
                  <div style={{ color: '#34d399', fontWeight: 700, fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 10 }}>Top Gainers</div>
                  {report.top_gainers.map(s => (
                    <div key={s.ticker} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid #0f172a' }}>
                      <span style={{ color: '#f1f5f9', fontWeight: 700, fontFamily: 'monospace' }}>{s.ticker}</span>
                      <span style={{ color: '#34d399', fontWeight: 700 }}>+{Number(s.chg_1d_pct || 0).toFixed(2)}%</span>
                    </div>
                  ))}
                </div>
              )}
              {report.top_losers?.length > 0 && (
                <div style={{ background: '#1e293b', borderRadius: 14, padding: '16px' }}>
                  <div style={{ color: '#f87171', fontWeight: 700, fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 10 }}>Top Losers</div>
                  {report.top_losers.map(s => (
                    <div key={s.ticker} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid #0f172a' }}>
                      <span style={{ color: '#f1f5f9', fontWeight: 700, fontFamily: 'monospace' }}>{s.ticker}</span>
                      <span style={{ color: '#f87171', fontWeight: 700 }}>{Number(s.chg_1d_pct || 0).toFixed(2)}%</span>
                    </div>
                  ))}
                </div>
              )}
              {report.at_lows?.length > 0 && (
                <div style={{ background: '#1e293b', borderRadius: 14, padding: '16px' }}>
                  <div style={{ color: '#fbbf24', fontWeight: 700, fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 10 }}>At Period Lows</div>
                  {report.at_lows.map(s => (
                    <div key={s.ticker} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderBottom: '1px solid #0f172a' }}>
                      <span style={{ color: '#f1f5f9', fontWeight: 700, fontFamily: 'monospace' }}>{s.ticker}</span>
                      <div style={{ display: 'flex', gap: 6 }}>
                        {s.is_at_1y_low && <span style={{ background: '#450a0a', color: '#f87171', fontSize: 9, fontWeight: 700, borderRadius: 4, padding: '2px 5px' }}>1Y LOW</span>}
                        {s.is_at_6m_low && <span style={{ background: '#431407', color: '#fb923c', fontSize: 9, fontWeight: 700, borderRadius: 4, padding: '2px 5px' }}>6M LOW</span>}
                        <span style={{ color: '#fbbf24', fontWeight: 700, fontSize: 13 }}>{Math.round((s.composite_score || 0) * 100)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Market context */}
          {report.market?.length > 0 && (
            <div style={{ marginTop: 16, background: '#1e293b', borderRadius: 14, padding: '16px' }}>
              <div style={{ color: '#64748b', fontWeight: 700, fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 10 }}>Market Context</div>
              {report.market.map(m => (
                <div key={m.symbol} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid #0f172a' }}>
                  <span style={{ color: '#94a3b8', fontSize: 13 }}>{m.name}</span>
                  <div style={{ textAlign: 'right' }}>
                    <span style={{ color: '#f1f5f9', fontWeight: 600, fontSize: 13 }}>${m.price}</span>
                    {m.chg_1d_pct != null && (
                      <span style={{ color: m.chg_1d_pct >= 0 ? '#34d399' : '#f87171', fontSize: 12, marginLeft: 8 }}>
                        {m.chg_1d_pct >= 0 ? '+' : ''}{m.chg_1d_pct.toFixed(2)}%
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Settings / Login Tab ─────────────────────────────────────────────────────
function SettingsTab({ status, onLogin, onLogout }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [mfa, setMfa] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await fetch(`${API}/auth/login`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password, mfa_code: mfa || null }),
      });
      if (!res.ok) { const d = await res.json(); setError(d.detail || 'Login failed'); }
      else onLogin();
    } catch { setError('Cannot reach backend on port 8001'); }
    finally { setLoading(false); }
  };

  const inputStyle = {
    width: '100%', background: '#1e293b', border: '1px solid #334155',
    borderRadius: 12, padding: '14px 16px', color: '#f1f5f9', fontSize: 16,
    outline: 'none', boxSizing: 'border-box', appearance: 'none',
  };
  const labelStyle = { color: '#64748b', fontSize: 13, fontWeight: 600, display: 'block', marginBottom: 6 };

  return (
    <div style={{ padding: '24px 20px' }}>
      <div style={{ color: '#94a3b8', fontWeight: 700, fontSize: 18, marginBottom: 20 }}>Account</div>

      {status?.robinhood_connected ? (
        <div>
          <div style={{ background: '#052e16', border: '1px solid #065f46', borderRadius: 16, padding: '20px', marginBottom: 20 }}>
            <div style={{ color: '#34d399', fontWeight: 700, fontSize: 16, marginBottom: 8 }}>✓ Robinhood Connected</div>
            <div style={{ color: '#6ee7b7', fontSize: 13 }}>
              Scanning your watchlist + holdings alongside 100 default stocks
            </div>
            {status.account?.equity && (
              <div style={{ marginTop: 16, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <Metric label="Portfolio" value={`$${Number(status.account.equity).toFixed(2)}`} highlight />
                <Metric label="Cash" value={status.account.cash ? `$${Number(status.account.cash).toFixed(2)}` : '—'} />
              </div>
            )}
          </div>
          <button onClick={onLogout} style={{
            width: '100%', padding: '14px', borderRadius: 12, border: '1px solid #7f1d1d',
            background: '#1e293b', color: '#f87171', fontSize: 15, fontWeight: 700, cursor: 'pointer',
          }}>
            Disconnect Robinhood
          </button>
        </div>
      ) : (
        <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div>
            <label style={labelStyle}>Robinhood Email</label>
            <input type="email" value={username} onChange={e => setUsername(e.target.value)}
              style={inputStyle} placeholder="you@example.com" required autoComplete="username" />
          </div>
          <div>
            <label style={labelStyle}>Password</label>
            <input type="password" value={password} onChange={e => setPassword(e.target.value)}
              style={inputStyle} required autoComplete="current-password" />
          </div>
          <div>
            <label style={labelStyle}>MFA Code <span style={{ color: '#475569', fontWeight: 400 }}>(if 2FA enabled)</span></label>
            <input type="text" value={mfa} onChange={e => setMfa(e.target.value)}
              style={inputStyle} placeholder="123456" inputMode="numeric" />
          </div>
          {error && (
            <div style={{ background: '#450a0a', border: '1px solid #7f1d1d', borderRadius: 12, padding: '12px 16px', color: '#fca5a5', fontSize: 13, display: 'flex', gap: 8, alignItems: 'center' }}>
              <IcoAlert /> {error}
            </div>
          )}
          <button type="submit" disabled={loading} style={{
            padding: '16px', borderRadius: 14, border: 'none',
            background: loading ? '#1e293b' : '#10b981', color: '#fff',
            fontSize: 16, fontWeight: 800, cursor: loading ? 'default' : 'pointer',
            opacity: loading ? 0.6 : 1,
          }}>
            {loading ? 'Connecting…' : 'Connect Robinhood'}
          </button>
          <p style={{ color: '#475569', fontSize: 12, textAlign: 'center', margin: 0, lineHeight: 1.5 }}>
            Credentials go only to your local backend (port 8001) — never stored to disk.
          </p>
        </form>
      )}

      {/* Backend status */}
      <div style={{ marginTop: 32, background: '#1e293b', borderRadius: 14, padding: '16px' }}>
        <div style={{ color: '#64748b', fontSize: 12, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 12 }}>Backend Status</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {[
            ['Scans completed', status?.scan_count ?? '—'],
            ['Reports generated', status?.cached_reports ?? '—'],
            ['AI cycles', status?.ai_run_count ?? '—'],
            ['Last scan', status?.last_scan_at ? new Date(status.last_scan_at).toLocaleTimeString() : '—'],
          ].map(([label, val]) => (
            <div key={label} style={{ display: 'flex', justifyContent: 'space-between', color: '#94a3b8', fontSize: 13 }}>
              <span style={{ color: '#64748b' }}>{label}</span>
              <span style={{ fontWeight: 600 }}>{val}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ─── Main App ─────────────────────────────────────────────────────────────────
export default function MobileApp() {
  const [tab, setTab] = useState('picks');
  const [backendUp, setBackendUp] = useState(null);
  const [status, setStatus] = useState(null);
  const [signals, setSignals] = useState([]);
  const [reports, setReports] = useState([]);
  const [scanning, setScanning] = useState(false);
  const [sheet, setSheet] = useState(null);          // { ticker, report, generating }
  const pollRef = useRef(null);

  const fetchAll = useCallback(async () => {
    try {
      const [sRes, sigRes, rRes] = await Promise.all([
        fetch(`${API}/status`),
        fetch(`${API}/stocks/suggestions?limit=50`),
        fetch(`${API}/research/reports`),
      ]);
      if (!sRes.ok) throw new Error();
      setBackendUp(true);
      const [s, sig, r] = await Promise.all([sRes.json(), sigRes.json(), rRes.json()]);
      setStatus(s);
      setSignals(sig.suggestions || []);
      setReports(r.reports || []);
    } catch {
      setBackendUp(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
    pollRef.current = setInterval(fetchAll, POLL_MS);
    return () => clearInterval(pollRef.current);
  }, [fetchAll]);

  const handleScan = async () => {
    setScanning(true);
    await fetch(`${API}/stocks/scan`, { method: 'POST' });
    setTimeout(() => { fetchAll(); setScanning(false); }, 4500);
  };

  const openReport = async (ticker, force = false) => {
    setSheet({ ticker, report: null, generating: true });
    try {
      // Check cache first
      if (!force) {
        const cached = await fetch(`${API}/research/report/${ticker}`);
        if (cached.ok) {
          setSheet({ ticker, report: await cached.json(), generating: false });
          return;
        }
      }
      // Generate
      const res = await fetch(`${API}/research/generate/${ticker}?force=${force}`, { method: 'POST' });
      if (res.ok) {
        setSheet({ ticker, report: await res.json(), generating: false });
        fetchAll();
      } else {
        setSheet({ ticker, report: null, generating: false });
      }
    } catch {
      setSheet({ ticker, report: null, generating: false });
    }
  };

  const reportMap = Object.fromEntries(reports.map(r => [r.ticker, r]));

  // ─── Offline screen ──────────────────────────────────────────────────────
  if (backendUp === false) {
    return (
      <div style={{ minHeight: '100dvh', background: '#0f172a', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '32px 24px', textAlign: 'center' }}>
        <div style={{ fontSize: 56, marginBottom: 20 }}>📡</div>
        <div style={{ color: '#f1f5f9', fontWeight: 800, fontSize: 20, marginBottom: 8 }}>Backend Offline</div>
        <div style={{ color: '#64748b', fontSize: 14, lineHeight: 1.6, marginBottom: 28 }}>
          Start the Python backend first:
        </div>
        <div style={{ background: '#1e293b', borderRadius: 12, padding: '16px', fontFamily: 'monospace', fontSize: 13, color: '#34d399', textAlign: 'left', width: '100%', maxWidth: 340, boxSizing: 'border-box', marginBottom: 24 }}>
          cd stock_suggester<br />./start.sh
        </div>
        <button onClick={fetchAll} style={{
          background: '#10b981', color: '#fff', border: 'none', borderRadius: 14,
          padding: '14px 32px', fontSize: 16, fontWeight: 700, cursor: 'pointer',
        }}>
          Retry
        </button>
      </div>
    );
  }

  const atLow = signals.filter(s => s.is_at_1y_low || s.is_at_6m_low || s.is_at_1m_low).length;

  return (
    <div style={{ minHeight: '100dvh', background: '#0f172a', display: 'flex', flexDirection: 'column', fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif' }}>
      {/* Report / Detail Sheet */}
      {sheet && (
        <ReportSheet
          report={sheet.report}
          ticker={sheet.ticker}
          generating={sheet.generating}
          onClose={() => setSheet(null)}
          onRefresh={(ticker, force) => openReport(ticker, force)}
        />
      )}

      {/* Status bar spacer (iOS) */}
      <div style={{ height: 'env(safe-area-inset-top)', background: '#0f172a' }} />

      {/* Header */}
      <div style={{ padding: '16px 20px 0', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexShrink: 0 }}>
        <div>
          <div style={{ color: '#f1f5f9', fontWeight: 800, fontSize: 22 }}>Stock Picks</div>
          <div style={{ color: '#475569', fontSize: 12, marginTop: 2 }}>
            {backendUp === null ? 'Connecting…' : status?.last_scan_at ? `Updated ${new Date(status.last_scan_at).toLocaleTimeString()}` : 'Not yet scanned'}
          </div>
        </div>
        <button onClick={handleScan} disabled={scanning || status?.is_scanning} style={{
          background: '#10b981', border: 'none', borderRadius: 14, padding: '10px 18px',
          color: '#fff', fontWeight: 800, fontSize: 14, cursor: 'pointer',
          display: 'flex', alignItems: 'center', gap: 8, opacity: scanning || status?.is_scanning ? 0.6 : 1,
          flexShrink: 0,
        }}>
          {scanning || status?.is_scanning ? '⏳' : '⟳'}{' '}
          {scanning || status?.is_scanning ? 'Scanning' : 'Scan Now'}
        </button>
      </div>

      {/* Stat pills */}
      {tab === 'picks' && signals.length > 0 && (
        <div style={{ display: 'flex', gap: 8, padding: '12px 20px 0', overflowX: 'auto' }}>
          {[
            [`${signals.length} scanned`, '#334155', '#94a3b8'],
            [`${atLow} at period low`, '#052e16', '#34d399'],
            [`${signals.filter(s => s.is_oversold).length} oversold`, '#2e1065', '#c4b5fd'],
          ].map(([label, bg, color]) => (
            <div key={label} style={{ background: bg, borderRadius: 20, padding: '5px 12px', whiteSpace: 'nowrap', color, fontSize: 12, fontWeight: 600, flexShrink: 0 }}>
              {label}
            </div>
          ))}
        </div>
      )}

      {/* Tab content */}
      <div style={{ flex: 1, overflowY: 'auto', WebkitOverflowScrolling: 'touch' }}>
        {tab === 'picks' && (
          <div style={{ padding: '16px 16px 24px', display: 'flex', flexDirection: 'column', gap: 12 }}>
            {signals.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '80px 24px', color: '#475569' }}>
                {status?.is_scanning || scanning ? (
                  <>
                    <div style={{ fontSize: 48, marginBottom: 16 }}>🔍</div>
                    <div style={{ color: '#94a3b8', fontWeight: 600, fontSize: 16 }}>Scanning stocks…</div>
                    <div style={{ fontSize: 13, marginTop: 8 }}>This takes 1–2 minutes on first run</div>
                  </>
                ) : (
                  <>
                    <div style={{ fontSize: 48, marginBottom: 16 }}>📊</div>
                    <div style={{ color: '#94a3b8', fontWeight: 600, fontSize: 16 }}>No signals yet</div>
                    <div style={{ fontSize: 13, marginTop: 8 }}>Tap Scan Now to find buy signals</div>
                  </>
                )}
              </div>
            ) : (
              signals.map((s, i) => (
                <SignalCard
                  key={s.ticker}
                  s={s}
                  onTap={() => {}}
                  onReport={openReport}
                  hasReport={!!reportMap[s.ticker]}
                />
              ))
            )}
          </div>
        )}

        {tab === 'reports' && (
          <ReportsTab reports={reports} onView={(ticker) => openReport(ticker)} />
        )}

        {tab === 'sectors' && <SectorsTab />}

        {tab === 'settings' && (
          <SettingsTab
            status={status}
            onLogin={fetchAll}
            onLogout={async () => { await fetch(`${API}/auth/logout`, { method: 'POST' }); fetchAll(); }}
          />
        )}
      </div>

      {/* Bottom nav */}
      <div style={{
        background: '#0f172a', borderTop: '1px solid #1e293b', flexShrink: 0,
        paddingBottom: 'env(safe-area-inset-bottom)',
        display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)',
      }}>
        {[
          ['picks',    'Picks',    atLow > 0 ? String(atLow) : null, '📈'],
          ['sectors',  'Sectors',  null,                              '🌐'],
          ['reports',  'Research', reports.length > 0 ? String(reports.length) : null, '📄'],
          ['settings', 'Account',  null, '⚙️'],
        ].map(([id, label, badge, emoji]) => (
          <button key={id} onClick={() => setTab(id)} style={{
            padding: '12px 0 10px', background: 'none', border: 'none',
            display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 3,
            cursor: 'pointer', position: 'relative',
          }}>
            <span style={{ fontSize: 20 }}>{emoji}</span>
            <span style={{
              fontSize: 10, fontWeight: 700, letterSpacing: '0.04em',
              color: tab === id ? '#10b981' : '#475569',
              textTransform: 'uppercase',
            }}>{label}</span>
            {badge && (
              <span style={{
                position: 'absolute', top: 8, right: '50%', transform: 'translateX(12px)',
                background: '#10b981', color: '#fff', borderRadius: 10,
                fontSize: 10, fontWeight: 800, padding: '0 5px', minWidth: 16, textAlign: 'center', lineHeight: '16px',
              }}>{badge}</span>
            )}
            {tab === id && (
              <div style={{ position: 'absolute', bottom: 0, left: '50%', transform: 'translateX(-50%)', width: 24, height: 2, background: '#10b981', borderRadius: 1 }} />
            )}
          </button>
        ))}
      </div>
    </div>
  );
}
