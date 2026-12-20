import React, { useEffect, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { CheckCircle2, Sliders } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { DemoBanner, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';

export function WhatIfLabPage() {
  const [filterPct, setFilterPct] = useState(55);
  const [coilPct, setCoilPct] = useState(5);
  const [airflowPct, setAirflowPct] = useState(78);

  const wiMut = useMutation({
    mutationFn: () =>
      apiRequest<any>('/simulation/what-if', {
        method: 'POST',
        body: JSON.stringify({
          filter_restriction_pct: filterPct,
          coil_degradation_pct: coilPct,
          airflow_pct: airflowPct,
          valve_response_lag_pct: 0,
          fan_power_multiplier: 1.18,
          operating_hours_per_day: 12,
          ambient_temp_c: 28,
        }),
      }),
  });

  useEffect(() => {
    wiMut.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const data = wiMut.data;
  const options = data?.options || [];

  return (
    <div className="animate-fade-in">
      <DemoBanner label="HYPOTHETICAL COUNTERFACTUAL COMPARISON — NOT GUARANTEED SAVINGS" />
      <PageHeader
        title="Prevention What-If Lab"
        subtitle="Compare maintenance intervention scenarios (Options A–E) side by side across cost, downtime, energy delta, and assumed risk reduction."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Prevention What-If Lab' }]}
      />

      <div className="pq-card mb-5 grid gap-4 p-5 sm:grid-cols-4 sm:items-end">
        <div>
          <label className="mb-1 flex justify-between text-xs text-[#9AAAC0]"><span>Current Filter Restriction</span><span className="font-mono text-[#00D5FF]">{filterPct}%</span></label>
          <input type="range" min={10} max={90} value={filterPct} onChange={(e) => setFilterPct(Number(e.target.value))} className="w-full accent-[#00D5FF]" />
        </div>
        <div>
          <label className="mb-1 flex justify-between text-xs text-[#9AAAC0]"><span>Coil Degradation</span><span className="font-mono text-[#00D5FF]">{coilPct}%</span></label>
          <input type="range" min={0} max={75} value={coilPct} onChange={(e) => setCoilPct(Number(e.target.value))} className="w-full accent-[#00D5FF]" />
        </div>
        <div>
          <label className="mb-1 flex justify-between text-xs text-[#9AAAC0]"><span>Current Airflow</span><span className="font-mono text-[#00D5FF]">{airflowPct}%</span></label>
          <input type="range" min={45} max={100} value={airflowPct} onChange={(e) => setAirflowPct(Number(e.target.value))} className="w-full accent-[#00D5FF]" />
        </div>
        <button onClick={() => wiMut.mutate()} disabled={wiMut.isPending} className="pq-btn-primary text-xs">
          <Sliders className="h-3.5 w-3.5" /> {wiMut.isPending ? 'Comparing...' : 'Recalculate Scenarios'}
        </button>
      </div>

      {data && (
        <div className="space-y-5">
          <div className="rounded-xl border border-[#00E0B8]/40 bg-[#00E0B8]/10 p-4 flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-[#00E0B8]" />
            <div className="text-xs">
              <div className="text-sm font-bold text-white">Explainable Recommendation: Option {data.recommended_option_code}</div>
              <p className="mt-1 text-[#D1FAE5]">{data.recommendation_rationale}</p>
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-5">
            {options.map((o: any) => {
              const isRec = o.code === data.recommended_option_code;
              return (
                <div key={o.code} className={`pq-card p-4 flex flex-col justify-between ${isRec ? 'border-[#00E0B8] shadow-glow-teal' : ''}`}>
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-[#00D5FF]">OPT {o.code}</span>
                      {isRec ? <StatusBadge status="approved" /> : <StatusBadge status={o.priority} />}
                    </div>
                    <h4 className="mt-2 text-sm font-semibold text-white">{o.name}</h4>
                    <p className="mt-1 text-[11px] text-[#9AAAC0]">{o.note}</p>
                  </div>
                  <div className="mt-4 space-y-1.5 border-t border-[#27354A] pt-3 font-mono text-[11px]">
                    <div className="flex justify-between"><span className="text-[#9AAAC0]">Cost</span><span className="text-white">${o.estimated_cost_usd}</span></div>
                    <div className="flex justify-between"><span className="text-[#9AAAC0]">Downtime</span><span className="text-white">{o.estimated_downtime_hours} h</span></div>
                    <div className="flex justify-between"><span className="text-[#9AAAC0]">Energy Δ/mo</span><span className={o.projected_monthly_energy_delta_usd <= 0 ? 'text-[#23C98A]' : 'text-[#FFB547]'}>{o.projected_monthly_energy_delta_usd > 0 ? '+' : ''}${o.projected_monthly_energy_delta_usd}</span></div>
                    <div className="flex justify-between"><span className="text-[#9AAAC0]">Residual Stress</span><span className="text-[#00D5FF]">{o.residual_stress_index}</span></div>
                    <div className="flex justify-between"><span className="text-[#9AAAC0]">Risk Red. (est)</span><span className="text-[#00E0B8]">{o.assumed_risk_reduction_pct}%</span></div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="pq-card p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">Estimated Cost ($) vs Residual Stress Index</h3>
            <div className="h-[240px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={options}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                  <XAxis dataKey="code" tickFormatter={(v) => `Option ${v}`} tick={{ fill: '#9AAAC0', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                  <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                  <Bar dataKey="estimated_cost_usd" name="Est. Cost ($)" fill="#3578FF" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="residual_stress_index" name="Residual Stress" fill="#FFB547" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3">
              <TrustNote text="Cost, downtime, and energy deltas represent directional planning assumptions — NOT guaranteed savings." />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
