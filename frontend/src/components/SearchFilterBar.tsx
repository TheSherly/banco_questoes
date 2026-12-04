import React from 'react';
import { Search, Shuffle, ListOrdered, X, Sparkles } from 'lucide-react';
import { AreaCount, OrdemFiltro, StatusFiltro } from '@/api/client';
import { cn } from '@/lib/utils';

interface SearchFilterBarProps {
  areas: AreaCount[];
  selectedArea: string;
  onChangeArea: (area: string) => void;
  selectedStatus: StatusFiltro;
  onChangeStatus: (status: StatusFiltro) => void;
  searchQuery: string;
  onChangeSearch: (q: string) => void;
  ordem: OrdemFiltro;
  onToggleShuffle: () => void;
  erradasCount: number;
  totalFiltered: number;
}

const STATUS_OPTIONS: Array<{ value: StatusFiltro; label: string }> = [
  { value: 'todas', label: 'Todas' },
  { value: 'ineditas', label: 'Inéditas' },
  { value: 'erradas', label: 'Apenas Erradas' },
  { value: 'acertadas', label: 'Acertadas' },
];

export const SearchFilterBar: React.FC<SearchFilterBarProps> = ({
  areas,
  selectedArea,
  onChangeArea,
  selectedStatus,
  onChangeStatus,
  searchQuery,
  onChangeSearch,
  ordem,
  onToggleShuffle,
  erradasCount,
  totalFiltered,
}) => {
  const totalAll = areas.reduce((acc, a) => acc + a.total_questoes, 0);

  return (
    <div className="w-full max-w-[780px] mx-auto space-y-3">
      {/* Row 1: Area Selector + Search Input + Shuffle */}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
        {/* Knowledge Area Dropdown */}
        <div className="sm:col-span-5 relative">
          <label htmlFor="area-select" className="sr-only">
            Área de Conhecimento
          </label>
          <select
            id="area-select"
            value={selectedArea}
            onChange={(e) => onChangeArea(e.target.value)}
            className="h-10 w-full appearance-none rounded-xl border border-line bg-surface px-3.5 pr-8 text-sm font-medium text-ink shadow-sm focus:border-accent focus:outline-none transition-colors cursor-pointer"
          >
            <option value="aleatoria">
              Aleatória · Todas as Áreas ({totalAll})
            </option>
            {areas.map((item) => (
              <option key={item.area_conhecimento} value={item.area_conhecimento}>
                {item.area_conhecimento} ({item.total_questoes})
              </option>
            ))}
          </select>
          <Sparkles className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-ink-subtle" />
        </div>

        {/* Keyword Search */}
        <div className="sm:col-span-5 relative">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-ink-subtle" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onChangeSearch(e.target.value)}
            placeholder="Buscar enunciado, tópico ou cargo..."
            className="h-10 w-full rounded-xl border border-line bg-surface pl-9 pr-8 text-sm text-ink placeholder:text-ink-subtle shadow-sm focus:border-accent focus:outline-none transition-colors"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => onChangeSearch('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-ink-subtle hover:text-ink"
              aria-label="Limpar busca"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        {/* Shuffle / Order Button */}
        <div className="sm:col-span-2">
          <button
            type="button"
            onClick={onToggleShuffle}
            title={
              ordem === 'aleatoria'
                ? 'Ordem aleatória ativa (clique para reembaralhar ou voltar à sequencial)'
                : 'Embaralhar fila de questões'
            }
            className={cn(
              'flex h-10 w-full items-center justify-center gap-1.5 rounded-xl border px-3 text-xs font-semibold transition-all',
              ordem === 'aleatoria'
                ? 'border-accent/40 bg-accent-soft text-accent'
                : 'border-line bg-surface text-ink-muted hover:bg-surface-muted hover:text-ink',
            )}
          >
            {ordem === 'aleatoria' ? (
              <>
                <Shuffle className="h-3.5 w-3.5" />
                <span>Aleatória</span>
              </>
            ) : (
              <>
                <ListOrdered className="h-3.5 w-3.5" />
                <span>Sequencial</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Row 2: Status Filter Pills + Active Count */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-line bg-surface p-1">
          {STATUS_OPTIONS.map((opt) => {
            const active = selectedStatus === opt.value;
            const isErradas = opt.value === 'erradas';

            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => onChangeStatus(opt.value)}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-all',
                  active
                    ? isErradas
                      ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300 font-semibold border border-rose-500/30'
                      : 'bg-accent text-accent-foreground font-semibold shadow-sm'
                    : 'text-ink-muted hover:bg-surface-muted/70 hover:text-ink',
                )}
              >
                <span>{opt.label}</span>
                {isErradas && erradasCount > 0 && (
                  <span
                    className={cn(
                      'rounded-full px-1.5 py-0.5 font-mono text-[10px]',
                      active
                        ? 'bg-rose-500/20 text-rose-800 dark:text-rose-200'
                        : 'bg-rose-500/15 text-rose-600 dark:text-rose-400',
                    )}
                  >
                    {erradasCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div className="font-mono text-xs text-ink-subtle">
          {totalFiltered} {totalFiltered === 1 ? 'questão filtrada' : 'questões filtradas'}
        </div>
      </div>
    </div>
  );
};
