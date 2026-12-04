import React, { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Search,
  Shuffle,
  ListOrdered,
  X,
  Sparkles,
  ChevronDown,
  Check,
  BookMarked,
} from 'lucide-react';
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
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [focusedIdx, setFocusedIdx] = useState<number>(-1);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const totalAll = areas.reduce((acc, a) => acc + a.total_questoes, 0);

  const allOptions = [
    { value: 'aleatoria', label: 'Aleatória · Todas as Áreas', count: totalAll, isAll: true },
    ...areas.map((a) => ({
      value: a.area_conhecimento,
      label: a.area_conhecimento,
      count: a.total_questoes,
      isAll: false,
    })),
  ];

  const activeOption =
    allOptions.find((opt) => opt.value === selectedArea) || allOptions[0];

  // Close on click outside
  useEffect(() => {
    if (!dropdownOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [dropdownOpen]);

  // Keyboard navigation inside custom dropdown
  const handleTriggerKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      if (dropdownOpen) {
        e.preventDefault();
        e.stopPropagation();
        setDropdownOpen(false);
      }
      return;
    }

    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      e.stopPropagation();
      if (!dropdownOpen) {
        const currentIdx = Math.max(
          0,
          allOptions.findIndex((o) => o.value === selectedArea),
        );
        setFocusedIdx(currentIdx);
        setDropdownOpen(true);
      } else {
        setFocusedIdx((prev) => {
          const delta = e.key === 'ArrowDown' ? 1 : -1;
          return (prev + delta + allOptions.length) % allOptions.length;
        });
      }
      return;
    }

    if (e.key === 'Enter' || e.key === ' ') {
      if (dropdownOpen && focusedIdx >= 0 && focusedIdx < allOptions.length) {
        e.preventDefault();
        e.stopPropagation();
        onChangeArea(allOptions[focusedIdx].value);
        setDropdownOpen(false);
      }
    }
  };

  return (
    <div className="w-full max-w-[780px] mx-auto space-y-3">
      {/* Row 1: Custom Editorial Area Dropdown + Search Input + Shuffle */}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
        {/* Custom Knowledge Area Dropdown */}
        <div
          ref={dropdownRef}
          className="sm:col-span-5 relative"
          onKeyDown={handleTriggerKeyDown}
        >
          <button
            type="button"
            id="area-select"
            aria-haspopup="listbox"
            aria-expanded={dropdownOpen}
            onClick={() => {
              setDropdownOpen((open) => {
                if (!open) {
                  setFocusedIdx(
                    Math.max(
                      0,
                      allOptions.findIndex((o) => o.value === selectedArea),
                    ),
                  );
                }
                return !open;
              });
            }}
            className={cn(
              'flex h-10 w-full items-center justify-between gap-2 rounded-xl border bg-surface px-3 text-left text-sm font-medium text-ink shadow-sm transition-all',
              dropdownOpen
                ? 'border-accent ring-2 ring-accent/20'
                : 'border-line hover:border-ink-subtle/60',
            )}
          >
            <span className="flex min-w-0 items-center gap-2">
              {activeOption.isAll ? (
                <Sparkles className="h-3.5 w-3.5 shrink-0 text-accent" />
              ) : (
                <BookMarked className="h-3.5 w-3.5 shrink-0 text-accent" />
              )}
              <span className="truncate">{activeOption.label}</span>
            </span>

            <span className="flex shrink-0 items-center gap-1.5">
              <span className="rounded-md bg-surface-muted px-1.5 py-0.5 font-mono text-[11px] font-semibold text-ink-muted">
                {activeOption.count}
              </span>
              <ChevronDown
                className={cn(
                  'h-3.5 w-3.5 text-ink-subtle transition-transform duration-200',
                  dropdownOpen && 'rotate-180 text-accent',
                )}
              />
            </span>
          </button>

          <AnimatePresence>
            {dropdownOpen && (
              <motion.div
                role="listbox"
                aria-labelledby="area-select"
                initial={{ opacity: 0, y: -4, scale: 0.985 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -4, scale: 0.985 }}
                transition={{ duration: 0.14, ease: [0.22, 1, 0.36, 1] }}
                className="absolute left-0 right-0 z-40 mt-2 overflow-hidden rounded-2xl border border-line bg-surface/95 backdrop-blur-md shadow-editorial dark:shadow-editorial-dark"
              >
                <div className="border-b border-line/70 px-3.5 py-2 flex items-center justify-between">
                  <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-subtle">
                    Área de Conhecimento
                  </span>
                  <span className="font-mono text-[10px] text-ink-subtle">
                    {areas.length} disciplinas
                  </span>
                </div>

                <div className="max-h-72 overflow-y-auto p-1.5 space-y-0.5">
                  {allOptions.map((opt, idx) => {
                    const isSelected = opt.value === selectedArea;
                    const isFocused = idx === focusedIdx;

                    return (
                      <React.Fragment key={opt.value}>
                        <button
                          type="button"
                          role="option"
                          aria-selected={isSelected}
                          onMouseEnter={() => setFocusedIdx(idx)}
                          onClick={() => {
                            onChangeArea(opt.value);
                            setDropdownOpen(false);
                          }}
                          className={cn(
                            'flex w-full items-center justify-between gap-2.5 rounded-xl px-2.5 py-2 text-left text-[13.5px] transition-colors',
                            isSelected
                              ? 'bg-accent-soft text-accent font-semibold'
                              : isFocused
                                ? 'bg-surface-muted/85 text-ink'
                                : 'text-ink-muted hover:bg-surface-muted/70 hover:text-ink',
                          )}
                        >
                          <span className="flex min-w-0 items-center gap-2">
                            <span className="flex h-4 w-4 shrink-0 items-center justify-center">
                              {isSelected ? (
                                <Check className="h-3.5 w-3.5 text-accent" />
                              ) : opt.isAll ? (
                                <Sparkles className="h-3.5 w-3.5 text-ink-subtle" />
                              ) : (
                                <span className="h-1.5 w-1.5 rounded-full bg-ink-subtle/40" />
                              )}
                            </span>
                            <span className="truncate">{opt.label}</span>
                          </span>

                          <span
                            className={cn(
                              'shrink-0 rounded-md px-1.5 py-0.5 font-mono text-[11px] tabular-nums',
                              isSelected
                                ? 'bg-accent/15 text-accent font-semibold'
                                : 'bg-surface-muted/80 text-ink-subtle',
                            )}
                          >
                            {opt.count}
                          </span>
                        </button>

                        {opt.isAll && areas.length > 0 && (
                          <div className="my-1.5 border-t border-line/70 mx-2" />
                        )}
                      </React.Fragment>
                    );
                  })}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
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
                ? 'Ordem aleatória ativa (clique para alternar para sequencial)'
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
