import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { bondxApi } from '../services/api';
import { Badge, Button, Card, NoticeBanner, SectionHeader, StatCard, inputClassName } from '../components/ui';
import { fmtNum } from '../utils/format';
import type { DemandElasticityResponse } from '../types/bond';

export function DemandElasticityPage() {
  const [basePrice, setBasePrice] = useState(100);
  const [baseDemand, setBaseDemand] = useState(50000);
  const [priceChangePct, setPriceChangePct] = useState(-3.0);
  const [demandChangePct, setDemandChangePct] = useState(4.5);
  const [assumedElasticity, setAssumedElasticity] = useState(-1.5);
  const [scenario, setScenario] = useState('Institutional Rate-Cut Demand Shift');
  const [demandModel, setDemandModel] = useState<'CONSTANT_ELASTICITY' | 'LINEAR_DEMAND'>('CONSTANT_ELASTICITY');
  const [result, setResult] = useState<DemandElasticityResponse | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      bondxApi.simulateDemandElasticity({
        base_price: basePrice,
        base_demand: baseDemand,
        price_change_pct: priceChangePct,
        demand_change_pct: demandChangePct,
        assumed_elasticity: assumedElasticity,
        market_scenario: scenario,
        demand_model: demandModel,
      }),
    onSuccess: (res) => setResult(res),
  });

  const curveData = (result?.demand_curve || []).map((pt) => ({
    price: Number(pt.price.toFixed(2)),
    demand: Number(pt.estimated_demand.toFixed(0)),
  }));

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Price Elasticity of Demand"
        subtitle="Analyze simulated bond demand responsiveness: PED = (% Change in Quantity Demanded) / (% Change in Price)."
      />

      <NoticeBanner tone="warning" title="Illustrative Demand Simulation">
        This subsystem models assumed analytical demand relationships and does not represent empirical investor order-book liquidity.
      </NoticeBanner>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-4">
          <h2 className="mb-3 text-sm font-semibold">Simulation Assumptions</h2>
          <div className="space-y-3 text-xs">
            <div>
              <label className="mb-1 block font-medium text-slate-500">Market Scenario</label>
              <input value={scenario} onChange={(e) => setScenario(e.target.value)} className={inputClassName} />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-500">Base Bond Price</label>
                <input type="number" step="0.1" value={basePrice} onChange={(e) => setBasePrice(Number(e.target.value))} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-500">Base Demand (Units)</label>
                <input type="number" step="100" value={baseDemand} onChange={(e) => setBaseDemand(Number(e.target.value))} className={inputClassName} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-500">Price Change (%)</label>
                <input type="number" step="0.25" value={priceChangePct} onChange={(e) => setPriceChangePct(Number(e.target.value))} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-500">Demand Change (%)</label>
                <input type="number" step="0.25" value={demandChangePct} onChange={(e) => setDemandChangePct(Number(e.target.value))} className={inputClassName} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-500">Curve Slope (Assumed E)</label>
                <input type="number" step="0.1" value={assumedElasticity} onChange={(e) => setAssumedElasticity(Number(e.target.value))} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-500">Demand Model</label>
                <select
                  value={demandModel}
                  onChange={(e) => setDemandModel(e.target.value as 'CONSTANT_ELASTICITY' | 'LINEAR_DEMAND')}
                  className={inputClassName}
                >
                  <option value="CONSTANT_ELASTICITY">Constant Elasticity</option>
                  <option value="LINEAR_DEMAND">Linear Demand</option>
                </select>
              </div>
            </div>
            {mutation.isError && (
              <div className="text-rose-500">{(mutation.error as Error).message}</div>
            )}
            <Button className="w-full" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
              {mutation.isPending ? 'Simulating...' : 'Simulate Elasticity & Demand Curve'}
            </Button>
          </div>
        </Card>

        <div className="space-y-6 lg:col-span-8">
          {!result ? (
            <Card className="flex h-64 items-center justify-center text-sm text-slate-500">
              Configure parameters and click &quot;Simulate Elasticity &amp; Demand Curve&quot; to compute PED and visualize simulated demand.
            </Card>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <StatCard
                  label="Elasticity Coefficient"
                  value={
                    result.elasticity_coefficient !== null && result.elasticity_coefficient !== undefined
                      ? fmtNum(result.elasticity_coefficient, 4)
                      : 'Undefined'
                  }
                  tone="sky"
                />
                <StatCard label="Classification" value={result.classification} tone="amber" />
                <StatCard
                  label="Simulated Price"
                  value={fmtNum(result.new_price, 2)}
                  subvalue={`${result.pct_price_change >= 0 ? '+' : ''}${fmtNum(result.pct_price_change, 2)}%`}
                />
                <StatCard
                  label="Estimated Demand"
                  value={fmtNum(result.new_demand, 0)}
                  subvalue={`${result.pct_demand_change >= 0 ? '+' : ''}${fmtNum(result.pct_demand_change, 2)}%`}
                  tone="emerald"
                />
              </div>

              <Card>
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-sm font-semibold">Simulated Demand Curve ({result.demand_model})</h3>
                  <Badge variant="warning">Simulated Model</Badge>
                </div>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={curveData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                      <XAxis dataKey="price" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '12px' }}
                      />
                      <Line type="monotone" dataKey="demand" stroke="#10b981" strokeWidth={2.5} dot={{ r: 3 }} name="Estimated Demand" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
                <p className="mt-2 text-[11px] text-slate-500">{result.disclaimer}</p>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
