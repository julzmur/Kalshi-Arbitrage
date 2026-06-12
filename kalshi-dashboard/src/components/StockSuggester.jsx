import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  TrendingDown, RefreshCw, Wifi, WifiOff, Bot, ChevronDown, ChevronUp,
  Lock, Unlock, AlertCircle, BarChart2, Loader2, Lightbulb, Sliders,
  ArrowDown, ArrowUp, FileText, X, DollarSign, TrendingUp, Shield,
  Zap, Target, BookOpen, Activity
} from 'lucide-react';

const BACKEND_URL = 'http://localhost:8001';
const POLL_INTERVAL_MS = 30_000;

// ─── Helpers ──────────────────────────────────────────────────────────────────

const fmt = (n, dec = 2) => (n == null ? '—' : Number(n).toFixed(dec));
const fmtPct = (n) => (n == null ? '—' : `${Number(n) >= 0 ? '+' : ''}${Number(n).toFixed(1)}%`);
const fmtPrice = (n) => (n == null ? '—' : `$${Number(n).toFixed(2)}`);
const fmtB = (n) => (n == null ? '—' : `$${Number(n).toFixed(1)}B`);
const scoreColor = (s) => {
  if (s >= 0.7) return 'text-emerald-600 font-bold';
  if (s >= 0.4) return 'text-amber-600 font-semibold';
  return 'text-slate-400';
};
const ratingColor = (r) => {
  if (r === 'BUY') return 'bg-emerald-100 text-emerald-800 border-emerald-300';
  if (r === 'SELL') return 'bg-red-100 text-red-800 border-red-300';
  return 'bg-amber-100 text-amber-800 border-amber-300';
};
const convictionColor = (c) => {
  if (c === 'HIGH') return 'text-emerald-600';
  if (c === 'LOW') return 'text-slate-400';
  return 'text-amber-600';
};

const periodBadge = (isAt, label) =>
  isAt ? (
    <span className="px-1.5 py-0.5 bg-red-100 text-red-700 text-[10px] font-bold rounded uppercase tracking-wide">
      {label} LOW
    </span>
  ) : null;

// ─── Research Report Modal ────────────────────────────────────────────────────

const ReportSection = ({ icon: Icon, title, children, className = '' }) => (
  <div className={`border border-slate-200 rounded-lg overflow-hidden ${className}`}>
    <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center gap-2">
      {Icon && <Icon size={14} className="text-slate-500" />}
      <span className="text-xs font-bold text-slate-700 uppercase tracking-wide">{title}</span>
    </div>
    <div className="p-4 text-sm text-slate-700 leading-relaxed">{children}</div>
  </div>
);

const MetricGrid = ({ items }) => (
  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
    {items.map(([label, val, highlight]) => (
      <div key={label} className={`text-center px-3 py-2 rounded-lg border ${highlight ? 'bg-emerald-50 border-emerald-200' : 'bg-slate-50 border-slate-200'}`}>
        <div className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</div>
        <div className={`text-sm font-bold ${highlight ? 'text-emerald-700' : 'text-slate-700'}`}>{val ?? '—'}</div>
      </div>
    ))}
  </div>
);

const ReportModal = ({ report, onClose, onGenerate, generating }) => {
  useEffect(() => {
    const fn = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', fn);
    return () => document.removeEventListener('keydown', fn);
  }, [onClose]);

  if (!report && !generating) return null;

  const f = report?.fundamentals || {};
  const v = f.valuation || {};
  const inc = f.income_statement || {};
  const bal = f.balance_sheet || {};
  const cf = f.cash_flows || {};
  const biz = f.business || {};

  return (
    <div
      className="fixed inset-0 bg-black/60 z-50 flex items-start justify-center p-4 overflow-y-auto"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl my-8">
        {/* Header */}
        <div className="sticky top-0 bg-white border-b border-slate-200 rounded-t-2xl px-6 py-4 flex items-start justify-between z-10">
          <div className="flex-1">
            {report ? (
              <>
                <div className="flex items-center gap-3 flex-wrap">
                  <h2 className="text-xl font-black text-slate-800">{report.ticker}</h2>
                  <span className={`px-3 py-1 rounded-full text-sm font-bold border ${ratingColor(report.rating)}`}>
                    {report.rating}
                  </span>
                  <span className={`text-xs font-bold ${convictionColor(report.conviction)}`}>
                    {report.conviction} CONVICTION
                  </span>
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  {biz.name} · {biz.sector} · Generated {report.generated_at ? new Date(report.generated_at).toLocaleDateString() : '—'}
                </div>
              </>
            ) : (
              <div className="flex items-center gap-2">
                <Loader2 size={18} className="animate-spin text-blue-500" />
                <span className="font-bold text-slate-700">Generating Research Report…</span>
              </div>
            )}
          </div>
          <button onClick={onClose} className="p-2 hover:bg-slate-100 rounded-full transition-colors ml-3">
            <X size={18} className="text-slate-500" />
          </button>
        </div>

        {generating && !report && (
          <div className="flex flex-col items-center justify-center py-20">
            <Bot size={40} className="text-blue-400 mb-4 animate-pulse" />
            <p className="font-bold text-slate-600">Claude is analyzing this stock…</p>
            <p className="text-xs text-slate-400 mt-2">Fetching fundamentals · Running DCF · Writing thesis</p>
            <p className="text-xs text-slate-400 mt-1">This takes ~20-30 seconds</p>
          </div>
        )}

        {report && (
          <div className="p-6 space-y-4">
            {/* Price targets */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-4 bg-gradient-to-r from-emerald-50 to-blue-50 rounded-xl border border-emerald-200">
              {[
                ['Current Price', fmtPrice(report.current_price), false],
                ['1Y Target', fmtPrice(report.price_target_1y), true],
                ['10Y Target', fmtPrice(report.price_target_10y), true],
                ['10Y Upside', fmtPct(report.upside_pct_10y), report.upside_pct_10y > 0],
              ].map(([label, val, hi]) => (
                <div key={label} className="text-center">
                  <div className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</div>
                  <div className={`text-lg font-black ${hi ? 'text-emerald-700' : 'text-slate-700'}`}>{val}</div>
                  {label === '1Y Target' && <div className="text-[10px] text-emerald-600">{fmtPct(report.upside_pct_1y)} upside</div>}
                </div>
              ))}
            </div>

            {/* Executive summary */}
            {report.executive_summary && (
              <div className="p-4 bg-blue-50 border border-blue-200 rounded-xl text-sm text-blue-900 leading-relaxed">
                <span className="font-bold">Summary: </span>{report.executive_summary}
              </div>
            )}

            {/* Key metrics */}
            <ReportSection icon={BarChart2} title="Key Fundamentals">
              <MetricGrid items={[
                ['P/E (TTM)', v.pe_trailing ? fmt(v.pe_trailing, 1) + 'x' : '—', false],
                ['P/E (Fwd)', v.pe_forward ? fmt(v.pe_forward, 1) + 'x' : '—', false],
                ['P/B Ratio', v.pb_ratio ? fmt(v.pb_ratio, 1) + 'x' : '—', false],
                ['EV/EBITDA', v.ev_ebitda ? fmt(v.ev_ebitda, 1) + 'x' : '—', false],
                ['Rev CAGR 3Y', inc.revenue_growth_3y_cagr_pct ? fmt(inc.revenue_growth_3y_cagr_pct, 1) + '%' : '—', inc.revenue_growth_3y_cagr_pct > 10],
                ['Net Margin', inc.net_margin_pct != null ? inc.net_margin_pct + '%' : '—', inc.net_margin_pct > 15],
                ['ROE', bal.return_on_equity_pct != null ? bal.return_on_equity_pct + '%' : '—', bal.return_on_equity_pct > 15],
                ['Debt/Equity', bal.debt_to_equity ? fmt(bal.debt_to_equity, 2) + 'x' : '—', false],
                ['FCF Yield', cf.fcf_yield_pct != null ? cf.fcf_yield_pct + '%' : '—', cf.fcf_yield_pct > 3],
                ['Dividend', v.dividend_yield != null ? v.dividend_yield + '%' : '—', false],
                ['Beta', v.beta ? fmt(v.beta, 2) : '—', false],
                ['Market Cap', fmtB(v.market_cap_b), false],
              ]} />
            </ReportSection>

            {/* Fundamentals Breakdown */}
            {report.fundamentals_breakdown && (
              <ReportSection icon={Activity} title="Fundamentals Breakdown">
                <div className="whitespace-pre-wrap">{report.fundamentals_breakdown}</div>
              </ReportSection>
            )}

            {/* Cash Flow Assessment */}
            {report.cash_flow_assessment && (
              <ReportSection icon={DollarSign} title="Cash Flow Assessment">
                <div className="grid grid-cols-3 gap-2 mb-3">
                  <div className="text-center p-2 bg-slate-50 rounded border border-slate-200">
                    <div className="text-[10px] text-slate-500 uppercase">Operating CF</div>
                    <div className="text-sm font-bold">{fmtB(cf.operating_cf_b)}</div>
                  </div>
                  <div className="text-center p-2 bg-slate-50 rounded border border-slate-200">
                    <div className="text-[10px] text-slate-500 uppercase">Free Cash Flow</div>
                    <div className={`text-sm font-bold ${cf.free_cash_flow_b > 0 ? 'text-emerald-600' : 'text-red-600'}`}>{fmtB(cf.free_cash_flow_b)}</div>
                  </div>
                  <div className="text-center p-2 bg-slate-50 rounded border border-slate-200">
                    <div className="text-[10px] text-slate-500 uppercase">FCF Margin</div>
                    <div className={`text-sm font-bold ${cf.fcf_margin_pct > 10 ? 'text-emerald-600' : 'text-slate-700'}`}>{cf.fcf_margin_pct != null ? cf.fcf_margin_pct + '%' : '—'}</div>
                  </div>
                </div>
                <div className="whitespace-pre-wrap">{report.cash_flow_assessment}</div>
              </ReportSection>
            )}

            {/* Business Model */}
            {report.business_model_assessment && (
              <ReportSection icon={BookOpen} title="Business Model & Competitive Position">
                <div className="whitespace-pre-wrap">{report.business_model_assessment}</div>
              </ReportSection>
            )}

            {/* 10-Year Thesis */}
            {report.ten_year_thesis && (
              <ReportSection icon={Target} title="10-Year Investment Thesis" className="border-blue-200">
                <div className="prose prose-sm max-w-none text-slate-700 whitespace-pre-wrap">{report.ten_year_thesis}</div>
              </ReportSection>
            )}

            {/* Catalysts & Risks */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {report.catalysts && report.catalysts.length > 0 && (
                <ReportSection icon={Zap} title="Near-Term Catalysts">
                  <ul className="space-y-1.5">
                    {report.catalysts.map((c, i) => (
                      <li key={i} className="flex gap-2 text-xs">
                        <span className="text-emerald-500 mt-0.5 shrink-0">↑</span>
                        <span>{c}</span>
                      </li>
                    ))}
                  </ul>
                </ReportSection>
              )}
              {report.key_risks && report.key_risks.length > 0 && (
                <ReportSection icon={Shield} title="Key Risks">
                  <ul className="space-y-1.5">
                    {report.key_risks.map((r, i) => (
                      <li key={i} className="flex gap-2 text-xs">
                        <span className="text-red-400 mt-0.5 shrink-0">▲</span>
                        <span>{r}</span>
                      </li>
                    ))}
                  </ul>
                </ReportSection>
              )}
            </div>

            {/* Comparables */}
            {report.comparable_companies && report.comparable_companies.length > 0 && (
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <span className="font-medium">Comparable companies:</span>
                {report.comparable_companies.map(t => (
                  <span key={t} className="px-2 py-0.5 bg-slate-100 rounded font-mono font-bold text-slate-700">{t}</span>
                ))}
              </div>
            )}

            {/* Refresh */}
            <div className="flex justify-end pt-2">
              <button
                onClick={() => onGenerate(report.ticker, true)}
                className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-blue-600 transition-colors"
              >
                <RefreshCw size={12} /> Refresh report
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

// ─── Suggestion Row ───────────────────────────────────────────────────────────

const SuggestionRow = ({ s, rank, onViewReport, onGenerateReport }) => {
  const [expanded, setExpanded] = useState(false);
  const highSignal = s.composite_score >= 0.5;

  return (
    <>
      <tr
        className={`border-b border-slate-100 hover:bg-slate-50 cursor-pointer transition-colors ${highSignal ? 'bg-emerald-50/20' : ''}`}
        onClick={() => setExpanded(e => !e)}
      >
        <td className="px-3 py-2 text-center text-xs text-slate-400 w-8">{rank}</td>
        <td className="px-3 py-2">
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="font-bold text-slate-800 text-sm font-mono">{s.ticker}</span>
            {periodBadge(s.is_at_1y_low, '1Y')}
            {periodBadge(s.is_at_6m_low, '6M')}
            {periodBadge(s.is_at_1m_low, '1M')}
            {s.is_oversold && (
              <span className="px-1.5 py-0.5 bg-purple-100 text-purple-700 text-[10px] font-bold rounded">RSI&lt;30</span>
            )}
          </div>
        </td>
        <td className="px-3 py-2 text-right text-sm font-mono font-medium">{fmtPrice(s.current_price)}</td>
        <td className="px-3 py-2 text-center">
          <span className={`text-sm ${scoreColor(s.composite_score)}`}>{fmt(s.composite_score * 100, 0)}</span>
          <span className="text-[10px] text-slate-400">/100</span>
        </td>
        <td className="px-3 py-2 text-center text-xs font-mono text-slate-500">{fmt(s.pct_above_1y, 1)}%</td>
        <td className="px-3 py-2 text-center text-xs font-mono text-slate-500">{fmt(s.pct_above_6m, 1)}%</td>
        <td className="px-3 py-2 text-center text-xs font-mono text-slate-500">{fmt(s.pct_above_1m, 1)}%</td>
        <td className="px-3 py-2 text-center text-xs">
          <span className={s.rsi < 30 ? 'text-purple-600 font-bold' : s.rsi > 70 ? 'text-red-500 font-medium' : 'text-slate-500'}>
            {fmt(s.rsi, 0)}
          </span>
        </td>
        <td className="px-3 py-2 text-center">
          <button
            onClick={(e) => { e.stopPropagation(); s.has_report ? onViewReport(s.ticker) : onGenerateReport(s.ticker); }}
            className={`px-2 py-1 rounded text-[10px] font-bold transition-all ${s.has_report ? 'bg-blue-100 text-blue-700 hover:bg-blue-200' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}
          >
            {s.has_report ? <><FileText size={10} className="inline mr-0.5" />Report</> : 'Analyze'}
          </button>
        </td>
        <td className="px-2 py-2 text-center w-5 text-slate-300">
          {expanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
        </td>
      </tr>

      {expanded && (
        <tr className="bg-slate-50/80">
          <td colSpan={10} className="px-4 py-3">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {[
                ['1M Low', fmtPrice(s.low_1m), s.is_at_1m_low],
                ['6M Low', fmtPrice(s.low_6m), s.is_at_6m_low],
                ['1Y Low', fmtPrice(s.low_1y), s.is_at_1y_low],
                ['52W High', fmtPrice(s.high_1y), false],
                ['Down from High', s.pct_from_52wk_high != null ? fmt(s.pct_from_52wk_high, 1) + '%' : '—', s.pct_from_52wk_high > 30],
                ['Score 1M', fmt(s.score_1m * 100, 0), false],
                ['Score 6M', fmt(s.score_6m * 100, 0), false],
                ['Score 1Y', fmt(s.score_1y * 100, 0), false],
              ].map(([label, val, hi]) => (
                <div key={label} className={`text-center px-3 py-2 rounded-lg border ${hi ? 'bg-emerald-50 border-emerald-200' : 'bg-white border-slate-200'}`}>
                  <div className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</div>
                  <div className={`text-sm font-bold ${hi ? 'text-emerald-700' : 'text-slate-700'}`}>{val}</div>
                </div>
              ))}
            </div>
            <div className="mt-2 text-[10px] text-slate-400">
              30-day avg volume: {s.avg_volume ? s.avg_volume.toLocaleString() : '—'}
            </div>
          </td>
        </tr>
      )}
    </>
  );
};

// ─── Reports List Tab ─────────────────────────────────────────────────────────

const ReportsList = ({ reports, onView, onGenerate, generating }) => {
  if (reports.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-slate-400">
        <FileText size={32} className="mb-3 opacity-30" />
        <p className="text-sm font-medium text-slate-500">No research reports yet</p>
        <p className="text-xs mt-1">Click "Analyze" on any stock in Buy Signals, or use "Generate Top 5"</p>
      </div>
    );
  }

  return (
    <div className="divide-y divide-slate-100">
      {reports.map(r => (
        <div key={r.ticker} className="px-4 py-3 hover:bg-slate-50 transition-colors">
          <div className="flex items-start justify-between gap-3">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-bold text-slate-800 font-mono">{r.ticker}</span>
                {r.rating && (
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${ratingColor(r.rating)}`}>{r.rating}</span>
                )}
                {r.conviction && (
                  <span className={`text-[10px] font-bold ${convictionColor(r.conviction)}`}>{r.conviction}</span>
                )}
              </div>
              {r.executive_summary && (
                <p className="text-xs text-slate-500 mt-1 line-clamp-2">{r.executive_summary}</p>
              )}
              <div className="flex items-center gap-3 mt-1 text-[10px] text-slate-400">
                {r.current_price && <span>Price: {fmtPrice(r.current_price)}</span>}
                {r.price_target_1y && <span>1Y Target: {fmtPrice(r.price_target_1y)} ({fmtPct(r.upside_pct_1y)})</span>}
                {r.price_target_10y && <span>10Y Target: {fmtPrice(r.price_target_10y)}</span>}
                {r.generated_at && <span>Generated: {new Date(r.generated_at).toLocaleDateString()}</span>}
              </div>
            </div>
            <button
              onClick={() => onView(r.ticker)}
              className="shrink-0 px-3 py-1.5 bg-blue-50 text-blue-700 border border-blue-200 rounded-lg text-xs font-bold hover:bg-blue-100 transition-colors"
            >
              View
            </button>
          </div>
        </div>
      ))}
    </div>
  );
};

// ─── AI Insights Tab ─────────────────────────────────────────────────────────

const InsightPanel = ({ insights, weights }) => {
  if (!insights || insights.length === 0) {
    return (
      <div className="text-center py-8 text-slate-400 text-sm">
        <Bot size={28} className="mx-auto mb-2 opacity-30" />
        <p className="font-medium text-slate-500">No AI insights yet</p>
        <p className="text-xs mt-1 max-w-xs mx-auto">
          The AI improvement loop analyzes which stock suggestions led to gains, then adjusts
          scoring weights and surfaces research patterns automatically every 4 hours.
        </p>
      </div>
    );
  }
  const latest = insights[0];
  return (
    <div className="space-y-3">
      <div className="text-xs text-slate-500">
        Last run: {latest.timestamp ? new Date(latest.timestamp).toLocaleString() : '—'} ·{' '}
        {latest.outcomes_analyzed ?? 0} outcomes analyzed
      </div>
      {latest.reasoning && (
        <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-800">
          <span className="font-bold">Why the weights changed: </span>{latest.reasoning}
        </div>
      )}
      {latest.insights && latest.insights.length > 0 && (
        <ul className="space-y-2">
          {latest.insights.map((ins, i) => (
            <li key={i} className="flex gap-2 text-xs text-slate-700 p-2 bg-slate-50 rounded">
              <Lightbulb size={12} className="text-amber-500 shrink-0 mt-0.5" />
              <span>{ins}</span>
            </li>
          ))}
        </ul>
      )}
      {weights && (
        <div className="pt-3 border-t border-slate-100">
          <div className="text-xs font-bold text-slate-600 mb-2 flex items-center gap-1">
            <Sliders size={12} /> Current Scoring Weights
          </div>
          <div className="grid grid-cols-5 gap-2">
            {[
              ['1Y Low', (weights['1y'] * 100).toFixed(0) + '%'],
              ['6M Low', (weights['6m'] * 100).toFixed(0) + '%'],
              ['1M Low', (weights['1m'] * 100).toFixed(0) + '%'],
              ['Threshold', (weights.threshold_pct * 100).toFixed(1) + '%'],
              ['Min Score', (weights.min_composite_score * 100).toFixed(0)],
            ].map(([label, val]) => (
              <div key={label} className="text-center px-2 py-2 bg-slate-50 border border-slate-200 rounded-lg">
                <div className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</div>
                <div className="text-sm font-bold text-slate-700">{val}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

// ─── Login Form ───────────────────────────────────────────────────────────────

const LoginForm = ({ onLogin }) => {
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
      const res = await fetch(`${BACKEND_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password, mfa_code: mfa || null }),
      });
      if (!res.ok) {
        const data = await res.json();
        setError(data.detail || 'Login failed');
      } else {
        onLogin();
      }
    } catch {
      setError('Cannot reach backend on port 8001. Is it running?');
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-3 max-w-sm mx-auto">
      <div>
        <label className="block text-xs font-medium text-slate-600 mb-1">Robinhood Email</label>
        <input type="email" value={username} onChange={e => setUsername(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
          placeholder="you@example.com" required autoComplete="username" />
      </div>
      <div>
        <label className="block text-xs font-medium text-slate-600 mb-1">Password</label>
        <input type="password" value={password} onChange={e => setPassword(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
          required autoComplete="current-password" />
      </div>
      <div>
        <label className="block text-xs font-medium text-slate-600 mb-1">
          MFA Code <span className="text-slate-400 font-normal">(if 2FA enabled)</span>
        </label>
        <input type="text" value={mfa} onChange={e => setMfa(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
          placeholder="123456" inputMode="numeric" />
      </div>
      {error && (
        <div className="flex items-center gap-2 text-xs text-red-600 bg-red-50 border border-red-200 rounded p-2">
          <AlertCircle size={12} />{error}
        </div>
      )}
      <button type="submit" disabled={loading}
        className="w-full py-2 bg-emerald-600 text-white text-sm font-bold rounded-lg hover:bg-emerald-700 disabled:opacity-50 flex items-center justify-center gap-2">
        {loading ? <Loader2 size={14} className="animate-spin" /> : <Unlock size={14} />}
        {loading ? 'Connecting…' : 'Connect Robinhood'}
      </button>
      <p className="text-[10px] text-slate-400 text-center leading-relaxed">
        Credentials are sent only to your local backend (port 8001).<br />
        When connected, the scanner uses your watchlist + holdings alongside the default universe.
      </p>
    </form>
  );
};

// ─── Main Component ───────────────────────────────────────────────────────────

export default function StockSuggester() {
  const [backendUp, setBackendUp] = useState(null);
  const [status, setStatus] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [reports, setReports] = useState([]);
  const [insights, setInsights] = useState([]);
  const [activeTab, setActiveTab] = useState('signals');
  const [sortDir, setSortDir] = useState('desc');
  const [filterMin, setFilterMin] = useState(0);
  const [modalTicker, setModalTicker] = useState(null);
  const [modalReport, setModalReport] = useState(null);
  const [generating, setGenerating] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [aiRunning, setAiRunning] = useState(false);
  const pollRef = useRef(null);

  const fetchAll = useCallback(async () => {
    try {
      const [statusRes, suggestionsRes, reportsRes, insightsRes] = await Promise.all([
        fetch(`${BACKEND_URL}/status`),
        fetch(`${BACKEND_URL}/stocks/suggestions?limit=100`),
        fetch(`${BACKEND_URL}/research/reports`),
        fetch(`${BACKEND_URL}/ai/insights?limit=10`),
      ]);
      if (!statusRes.ok) throw new Error('backend down');
      setBackendUp(true);
      const [s, sg, rp, ins] = await Promise.all([
        statusRes.json(), suggestionsRes.json(), reportsRes.json(), insightsRes.json(),
      ]);
      setStatus(s);
      setSuggestions(sg.suggestions || []);
      setReports(rp.reports || []);
      setInsights(ins.insights || []);
    } catch {
      setBackendUp(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
    pollRef.current = setInterval(fetchAll, POLL_INTERVAL_MS);
    return () => clearInterval(pollRef.current);
  }, [fetchAll]);

  // Refresh modal report when reports list updates
  useEffect(() => {
    if (modalTicker && !generating) {
      fetch(`${BACKEND_URL}/research/report/${modalTicker}`)
        .then(r => r.ok ? r.json() : null)
        .then(r => r && setModalReport(r))
        .catch(() => {});
    }
  }, [reports, modalTicker, generating]);

  const handleScan = async () => {
    setScanning(true);
    await fetch(`${BACKEND_URL}/stocks/scan`, { method: 'POST' });
    setTimeout(() => { fetchAll(); setScanning(false); }, 4000);
  };

  const handleAiRun = async () => {
    setAiRunning(true);
    await fetch(`${BACKEND_URL}/ai/run`, { method: 'POST' });
    setTimeout(() => { fetchAll(); setAiRunning(false); }, 5000);
  };

  const handleGenerateTop5 = async () => {
    await fetch(`${BACKEND_URL}/research/generate-batch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ top_n: 5 }),
    });
    setTimeout(fetchAll, 30000);
  };

  const handleGenerateReport = async (ticker, force = false) => {
    setModalTicker(ticker);
    setModalReport(null);
    setGenerating(true);
    try {
      const res = await fetch(`${BACKEND_URL}/research/generate/${ticker}?force=${force}`, { method: 'POST' });
      if (res.ok) {
        const report = await res.json();
        setModalReport(report);
        fetchAll();
      }
    } catch (e) {
      console.error(e);
    } finally {
      setGenerating(false);
    }
  };

  const handleViewReport = async (ticker) => {
    setModalTicker(ticker);
    setGenerating(false);
    try {
      const res = await fetch(`${BACKEND_URL}/research/report/${ticker}`);
      if (res.ok) setModalReport(await res.json());
      else setModalReport(null);
    } catch {
      setModalReport(null);
    }
  };

  const handleLogout = async () => {
    await fetch(`${BACKEND_URL}/auth/logout`, { method: 'POST' });
    fetchAll();
  };

  const displayed = suggestions
    .filter(s => s.composite_score * 100 >= filterMin)
    .sort((a, b) => sortDir === 'desc' ? b.composite_score - a.composite_score : a.composite_score - b.composite_score);

  const atLow = suggestions.filter(s => s.is_at_1y_low || s.is_at_6m_low || s.is_at_1m_low).length;
  const isConnected = status?.robinhood_connected;

  // ─── Offline ───────────────────────────────────────────────────────────────
  if (backendUp === false) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-6 mt-6">
        <div className="flex items-center gap-3 mb-4">
          <TrendingDown size={20} className="text-emerald-600" />
          <h2 className="font-bold text-slate-700 text-lg">Stock Research & Buy Signals</h2>
          <span className="flex items-center gap-1 text-xs text-red-500 bg-red-50 border border-red-200 px-2 py-0.5 rounded-full ml-auto">
            <WifiOff size={11} /> Backend offline
          </span>
        </div>
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-sm text-amber-900 mb-3">
          <p className="font-bold mb-2">Start the Python backend first:</p>
          <code className="block bg-amber-100 rounded p-2 text-xs font-mono">cd stock_suggester && ./start.sh</code>
          <p className="mt-2 text-xs">Requires Python 3.11+ and the packages in <code>requirements.txt</code>.</p>
          <p className="text-xs mt-1">Set <code>ANTHROPIC_API_KEY</code> in your env for AI research reports.</p>
        </div>
        <button onClick={fetchAll} className="text-xs text-slate-500 hover:text-slate-700 flex items-center gap-1">
          <RefreshCw size={12} /> Retry connection
        </button>
      </div>
    );
  }

  return (
    <>
      {/* Research Report Modal */}
      {(modalTicker) && (
        <ReportModal
          report={modalReport}
          generating={generating}
          onClose={() => { setModalTicker(null); setModalReport(null); }}
          onGenerate={handleGenerateReport}
        />
      )}

      <div className="bg-white rounded-xl shadow-sm border border-slate-200 mt-6 overflow-hidden">
        {/* Header */}
        <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <TrendingDown size={18} className="text-emerald-600" />
            <h2 className="font-bold text-slate-700">Stock Research & Buy Signals</h2>
            {backendUp === null && <Loader2 size={14} className="animate-spin text-slate-400" />}
            {backendUp && (
              <span className="flex items-center gap-1 text-[10px] text-emerald-600 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full">
                <Wifi size={9} /> Live
              </span>
            )}
          </div>
          {isConnected ? (
            <span className="flex items-center gap-1 text-xs text-blue-600 bg-blue-50 border border-blue-200 px-2 py-0.5 rounded-full">
              <Unlock size={10} /> Robinhood Connected
            </span>
          ) : (
            <span className="flex items-center gap-1 text-xs text-slate-400 bg-slate-100 border border-slate-200 px-2 py-0.5 rounded-full cursor-pointer hover:bg-slate-200"
              onClick={() => setActiveTab('account')}>
              <Lock size={10} /> Connect Robinhood
            </span>
          )}

          <div className="ml-auto flex items-center gap-2 flex-wrap">
            {status?.last_scan_at && (
              <span className="text-[10px] text-slate-400 hidden sm:block">
                Scanned: {new Date(status.last_scan_at).toLocaleTimeString()}
              </span>
            )}
            <button onClick={handleScan} disabled={scanning || status?.is_scanning}
              className="px-3 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded text-xs font-bold hover:bg-emerald-100 disabled:opacity-50 flex items-center gap-1">
              {scanning || status?.is_scanning ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />}
              {scanning || status?.is_scanning ? 'Scanning…' : 'Scan Now'}
            </button>
            <button onClick={handleGenerateTop5}
              className="px-3 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded text-xs font-bold hover:bg-blue-100 flex items-center gap-1">
              <FileText size={12} /> Generate Top 5
            </button>
            <button onClick={handleAiRun} disabled={aiRunning}
              className="px-3 py-1 bg-purple-50 text-purple-700 border border-purple-200 rounded text-xs font-bold hover:bg-purple-100 disabled:opacity-50 flex items-center gap-1">
              {aiRunning ? <Loader2 size={12} className="animate-spin" /> : <Bot size={12} />}
              AI Improve
            </button>
          </div>
        </div>

        {/* Summary bar */}
        {suggestions.length > 0 && (
          <div className="px-4 py-2 border-b border-slate-100 flex items-center gap-3 text-xs text-slate-500 bg-slate-50/30 flex-wrap">
            <span><b className="text-slate-700">{suggestions.length}</b> stocks scanned</span>
            <span>·</span>
            <span><b className="text-emerald-600">{atLow}</b> at a period low</span>
            <span>·</span>
            <span><b className="text-purple-600">{suggestions.filter(s => s.is_oversold).length}</b> oversold</span>
            <span>·</span>
            <span><b className="text-blue-600">{reports.length}</b> research reports</span>
            <div className="ml-auto flex items-center gap-2">
              <label className="text-slate-400">Min score:</label>
              <select value={filterMin} onChange={e => setFilterMin(Number(e.target.value))}
                className="border border-slate-200 rounded px-1 py-0.5 text-xs focus:outline-none focus:ring-1 focus:ring-emerald-500">
                <option value={0}>All</option>
                <option value={20}>20+</option>
                <option value={40}>40+</option>
                <option value={60}>60+</option>
              </select>
            </div>
          </div>
        )}

        {/* Tabs */}
        <div className="flex border-b border-slate-100 bg-slate-50/50">
          {[
            ['signals', 'Buy Signals', atLow],
            ['reports', `Research (${reports.length})`, null],
            ['account', isConnected ? 'Account' : 'Connect RH', null],
            ['insights', 'AI Insights', null],
          ].map(([id, label, badge]) => (
            <button key={id} onClick={() => setActiveTab(id)}
              className={`px-4 py-2.5 text-xs font-bold uppercase tracking-wider border-b-2 transition-all hover:bg-slate-100 focus:outline-none whitespace-nowrap ${activeTab === id ? 'border-emerald-500 text-emerald-700 bg-emerald-50/30' : 'border-transparent text-slate-400'}`}>
              {label}
              {badge > 0 && (
                <span className="ml-1.5 px-1.5 py-0.5 bg-emerald-100 text-emerald-700 text-[10px] rounded-full">{badge}</span>
              )}
            </button>
          ))}
        </div>

        {/* Tab: Buy Signals */}
        {activeTab === 'signals' && (
          <div className="overflow-auto max-h-[600px]">
            {displayed.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-slate-400">
                {status?.is_scanning ? (
                  <>
                    <Loader2 size={32} className="animate-spin text-emerald-500 mb-3" />
                    <p className="text-sm font-medium text-slate-500">Scanning {DEFAULT_UNIVERSE_COUNT} stocks…</p>
                    <p className="text-xs mt-1">This takes 1-2 minutes on first run</p>
                  </>
                ) : (
                  <>
                    <BarChart2 size={32} className="mb-3 opacity-30" />
                    <p className="text-sm font-medium text-slate-500">No results yet</p>
                    <p className="text-xs mt-1">Click "Scan Now" to start</p>
                  </>
                )}
              </div>
            ) : (
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-slate-500 text-xs font-medium sticky top-0 z-10 shadow-sm">
                  <tr>
                    <th className="px-3 py-2 w-8 text-center">#</th>
                    <th className="px-3 py-2">Ticker</th>
                    <th className="px-3 py-2 text-right">Price</th>
                    <th className="px-3 py-2 text-center cursor-pointer hover:bg-slate-100 select-none"
                      onClick={() => setSortDir(d => d === 'desc' ? 'asc' : 'desc')}>
                      <span className="flex items-center justify-center gap-1">
                        Score {sortDir === 'desc' ? <ArrowDown size={10} /> : <ArrowUp size={10} />}
                      </span>
                    </th>
                    <th className="px-3 py-2 text-center">↑ 1Y Low</th>
                    <th className="px-3 py-2 text-center">↑ 6M Low</th>
                    <th className="px-3 py-2 text-center">↑ 1M Low</th>
                    <th className="px-3 py-2 text-center">RSI</th>
                    <th className="px-3 py-2 text-center">Research</th>
                    <th className="w-5"></th>
                  </tr>
                </thead>
                <tbody>
                  {displayed.map((s, i) => (
                    <SuggestionRow
                      key={s.ticker}
                      s={s}
                      rank={i + 1}
                      onViewReport={handleViewReport}
                      onGenerateReport={handleGenerateReport}
                    />
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}

        {/* Tab: Research Reports */}
        {activeTab === 'reports' && (
          <div className="overflow-auto max-h-[600px]">
            <ReportsList
              reports={reports}
              onView={handleViewReport}
              onGenerate={handleGenerateReport}
              generating={generating}
            />
          </div>
        )}

        {/* Tab: Account */}
        {activeTab === 'account' && (
          <div className="p-6">
            {isConnected ? (
              <div className="space-y-4">
                <div className="flex items-center gap-3 p-4 bg-emerald-50 border border-emerald-200 rounded-lg">
                  <Unlock size={20} className="text-emerald-600" />
                  <div>
                    <div className="font-bold text-emerald-800 text-sm">Robinhood Connected</div>
                    <div className="text-xs text-emerald-600 mt-0.5">
                      Scanning your watchlist + holdings alongside the default 100-stock universe
                    </div>
                  </div>
                </div>
                {status?.account && Object.keys(status.account).length > 0 && (
                  <div className="grid grid-cols-3 gap-3">
                    {[
                      ['Portfolio Value', status.account.equity ? `$${Number(status.account.equity).toFixed(2)}` : '—'],
                      ['Cash Available', status.account.cash ? `$${Number(status.account.cash).toFixed(2)}` : '—'],
                      ['AH Equity', status.account.extended_hours_equity ? `$${Number(status.account.extended_hours_equity).toFixed(2)}` : '—'],
                    ].map(([label, val]) => (
                      <div key={label} className="text-center px-3 py-3 bg-slate-50 border border-slate-200 rounded-lg">
                        <div className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</div>
                        <div className="text-sm font-bold text-slate-700 mt-0.5">{val}</div>
                      </div>
                    ))}
                  </div>
                )}
                <button onClick={handleLogout}
                  className="px-4 py-2 bg-red-50 text-red-600 border border-red-200 rounded-lg text-xs font-bold hover:bg-red-100">
                  Disconnect Robinhood
                </button>
              </div>
            ) : (
              <LoginForm onLogin={fetchAll} />
            )}
          </div>
        )}

        {/* Tab: AI Insights */}
        {activeTab === 'insights' && (
          <div className="p-4">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Bot size={16} className="text-purple-600" />
                <span className="font-bold text-slate-700 text-sm">AI Self-Improvement Loop</span>
              </div>
              <div className="text-xs text-slate-400">
                {status?.ai_run_count ?? 0} cycles · runs every 4h
              </div>
            </div>
            <div className="mb-4 p-3 bg-purple-50 border border-purple-200 rounded-lg text-xs text-purple-800 leading-relaxed">
              Every 4 hours, the AI analyzes which past suggestions were profitable after 30 days,
              identifies patterns in winners vs. losers, and automatically adjusts scoring weights.
              It also generates insights about market conditions and what factors to watch.
            </div>
            <InsightPanel insights={insights} weights={status?.weights} />
          </div>
        )}

        {/* Footer */}
        <div className="px-4 py-2 border-t border-slate-100 bg-slate-50/30 flex items-center gap-3 text-[10px] text-slate-400">
          <TrendingUp size={10} />
          <span>Scans {suggestions.length || '—'} stocks every {SCAN_INTERVAL_MINUTES_DISPLAY} min · Reports powered by Claude + yfinance · AI self-improves every 4h</span>
          <span className="ml-auto">Scans: {status?.scan_count ?? 0} · Reports: {reports.length}</span>
        </div>
      </div>
    </>
  );
}

// Constants referenced in JSX
const DEFAULT_UNIVERSE_COUNT = 100;
const SCAN_INTERVAL_MINUTES_DISPLAY = 30;
