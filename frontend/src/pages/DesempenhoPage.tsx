import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import {
  Target,
  CheckCircle2,
  XCircle,
  Layers,
  ArrowRight,
  RotateCcw,
  TrendingUp,
} from 'lucide-react';
import { api, DesempenhoResponse } from '@/api/client';
import { cn } from '@/lib/utils';

interface DesempenhoPageProps {
  onPracticeErradas: () => void;
  onPracticeArea: (area: string) => void;
}

export const DesempenhoPage: React.FC<DesempenhoPageProps> = ({
  onPracticeErradas,
  onPracticeArea,
}) => {
  const [data, setData] = useState<DesempenhoResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchMetrics = () => {
    setLoading(true);
    setError(null);
    api
      .getDesempenho()
      .then((res) => setData(res))
      .catch((err) => setError(err instanceof Error ? err.message : 'Erro ao carregar métricas.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchMetrics();
  }, []);

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto space-y-6 animate-pulse">
        <div className="h-10 w-64 rounded-xl bg-surface-muted" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-2xl bg-surface border border-line" />
          ))}
        </div>
        <div className="h-80 rounded-2xl bg-surface border border-line" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="max-w-3xl mx-auto rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-center">
        <p className="text-sm text-rose-700 dark:text-rose-300">
          {error || 'Dados indisponíveis.'}
        </p>
      </div>
    );
  }

  const chartData = data.evolucao_temporal.map((d) => {
    const [, m, day] = d.data.split('-');
    return {
      ...d,
      label: day && m ? `${day}/${m}` : d.data,
    };
  });

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="max-w-5xl mx-auto space-y-7 pb-14"
    >
      {/* Header + Action CTA */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-accent font-semibold">
            Painel Analítico
          </span>
          <h1 className="mt-1 font-serif text-3xl font-semibold tracking-tight text-ink">
            Desempenho & Evolução
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Acompanhamento consolidado sobre {data.total_questoes_banco} questões oficiais FAPEC.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={fetchMetrics}
            className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Atualizar</span>
          </button>

          <button
            type="button"
            onClick={onPracticeErradas}
            disabled={data.fila_erradas === 0}
            className={cn(
              'inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-semibold shadow-sm transition-all',
              data.fila_erradas > 0
                ? 'bg-rose-600 text-white hover:bg-rose-500'
                : 'border border-line bg-surface-muted text-ink-subtle cursor-not-allowed',
            )}
          >
            <span>Praticar Questões Erradas ({data.fila_erradas})</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl border border-line bg-surface p-5 shadow-editorial dark:shadow-editorial-dark">
          <div className="flex items-center justify-between text-ink-subtle">
            <span className="text-xs font-medium uppercase tracking-wider">Respondidas</span>
            <Layers className="h-4 w-4 text-accent" />
          </div>
          <div className="mt-3 font-mono text-3xl font-bold text-ink">
            {data.total_respondidas}
          </div>
          <p className="mt-1 text-xs text-ink-subtle">
            {data.questoes_unicas_respondidas} de {data.total_questoes_banco} questões únicas
          </p>
        </div>

        <div className="rounded-2xl border border-line bg-surface p-5 shadow-editorial dark:shadow-editorial-dark">
          <div className="flex items-center justify-between text-ink-subtle">
            <span className="text-xs font-medium uppercase tracking-wider">Taxa de Acerto</span>
            <Target className="h-4 w-4 text-accent" />
          </div>
          <div className="mt-3 font-mono text-3xl font-bold text-accent">
            {data.taxa_acerto.toFixed(1)}%
          </div>
          <p className="mt-1 text-xs text-ink-subtle">Aproveitamento global acumulado</p>
        </div>

        <div className="rounded-2xl border border-line bg-surface p-5 shadow-editorial dark:shadow-editorial-dark">
          <div className="flex items-center justify-between text-ink-subtle">
            <span className="text-xs font-medium uppercase tracking-wider">Total de Acertos</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-3 font-mono text-3xl font-bold text-emerald-600 dark:text-emerald-400">
            {data.total_acertos}
          </div>
          <p className="mt-1 text-xs text-ink-subtle">Respostas confirmadas com sucesso</p>
        </div>

        <div className="rounded-2xl border border-line bg-surface p-5 shadow-editorial dark:shadow-editorial-dark">
          <div className="flex items-center justify-between text-ink-subtle">
            <span className="text-xs font-medium uppercase tracking-wider">Total de Erros</span>
            <XCircle className="h-4 w-4 text-rose-500" />
          </div>
          <div className="mt-3 font-mono text-3xl font-bold text-rose-600 dark:text-rose-400">
            {data.total_erros}
          </div>
          <p className="mt-1 text-xs text-ink-subtle">
            {data.fila_erradas} pendente(s) na fila de revisão
          </p>
        </div>
      </div>

      {/* Temporal Evolution Chart */}
      <section className="rounded-2xl border border-line bg-surface p-6 shadow-editorial dark:shadow-editorial-dark">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
          <div>
            <h2 className="font-serif text-xl font-semibold text-ink">
              Evolução Temporal (Acertos vs. Erros)
            </h2>
            <p className="text-xs text-ink-subtle">
              Volume diário de tentativas registradas ao longo das sessões de estudo
            </p>
          </div>
          <div className="flex items-center gap-4 text-xs font-medium text-ink-muted">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" />
              Acertos
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" />
              Erros
            </span>
          </div>
        </div>

        {chartData.length === 0 ? (
          <div className="flex h-60 flex-col items-center justify-center rounded-xl border border-dashed border-line bg-canvas/50 px-4 text-center">
            <TrendingUp className="h-7 w-7 text-ink-subtle mb-2" />
            <p className="text-sm font-medium text-ink-muted">
              Ainda não há tentativas registradas no histórico temporal.
            </p>
            <p className="text-xs text-ink-subtle mt-1">
              Responda questões na aba Home para visualizar sua curva diária de evolução.
            </p>
          </div>
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--line))" vertical={false} />
                <XAxis
                  dataKey="label"
                  tick={{ fill: 'hsl(var(--ink-subtle))', fontSize: 12 }}
                  axisLine={{ stroke: 'hsl(var(--line))' }}
                  tickLine={false}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: 'hsl(var(--ink-subtle))', fontSize: 12 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ fill: 'hsl(var(--surface-muted) / 0.45)' }}
                  contentStyle={{
                    backgroundColor: 'hsl(var(--surface))',
                    borderColor: 'hsl(var(--line))',
                    borderRadius: '12px',
                    fontSize: '12px',
                    color: 'hsl(var(--ink))',
                  }}
                />
                <Bar dataKey="acertos" name="Acertos" stackId="a" fill="#10b981" radius={[0, 0, 4, 4]} />
                <Bar dataKey="erros" name="Erros" stackId="a" fill="#f43f5e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {/* Breakdown by Knowledge Area */}
      <section className="rounded-2xl border border-line bg-surface p-6 shadow-editorial dark:shadow-editorial-dark">
        <div className="mb-5">
          <h2 className="font-serif text-xl font-semibold text-ink">
            Aproveitamento por Área de Conhecimento
          </h2>
          <p className="text-xs text-ink-subtle">
            Clique em uma disciplina para praticar diretamente suas questões na tela Home
          </p>
        </div>

        <div className="space-y-4">
          {data.por_area.map((area) => {
            const hasAttempts = area.respondidas > 0;
            return (
              <div
                key={area.area_conhecimento}
                className="group rounded-xl border border-line/80 bg-canvas/45 p-4 hover:border-accent/40 transition-colors"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-2.5">
                    <button
                      type="button"
                      onClick={() => onPracticeArea(area.area_conhecimento)}
                      className="text-sm font-semibold text-ink group-hover:text-accent transition-colors text-left"
                    >
                      {area.area_conhecimento}
                    </button>
                    <span className="rounded bg-surface-muted px-1.5 py-0.5 font-mono text-[10px] text-ink-subtle">
                      {area.total_banco} no banco
                    </span>
                  </div>

                  <div className="flex items-center gap-3 font-mono text-xs">
                    <span className="text-emerald-600 dark:text-emerald-400">
                      {area.acertos}C
                    </span>
                    <span className="text-rose-600 dark:text-rose-400">{area.erros}E</span>
                    <span className="font-bold text-ink min-w-[48px] text-right">
                      {hasAttempts ? `${area.taxa_acerto.toFixed(1)}%` : '—'}
                    </span>
                  </div>
                </div>

                <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                  <div
                    className={cn(
                      'h-full rounded-full transition-all duration-500',
                      !hasAttempts && 'w-0',
                      hasAttempts && area.taxa_acerto >= 70 && 'bg-emerald-500',
                      hasAttempts && area.taxa_acerto >= 50 && area.taxa_acerto < 70 && 'bg-amber-500',
                      hasAttempts && area.taxa_acerto < 50 && 'bg-rose-500',
                    )}
                    style={{ width: hasAttempts ? `${Math.max(4, area.taxa_acerto)}%` : '0%' }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </motion.div>
  );
};
