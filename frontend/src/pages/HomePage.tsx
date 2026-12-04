import React, { useState, useEffect, useCallback } from 'react';
import { RotateCcw, BookOpen } from 'lucide-react';
import {
  AlternativaLetra,
  api,
  AreaCount,
  getPdfPageUrl,
  OrdemFiltro,
  Questao,
  ResponderResponse,
  StatusFiltro,
} from '@/api/client';
import { SearchFilterBar } from '@/components/SearchFilterBar';
import { QuestionCard } from '@/components/QuestionCard';
import { ReportModal } from '@/components/ReportModal';

interface HomePageProps {
  areas: AreaCount[];
  selectedArea: string;
  onChangeArea: (area: string) => void;
  selectedStatus: StatusFiltro;
  onChangeStatus: (status: StatusFiltro) => void;
  erradasCount: number;
  onStatsChanged: () => void;
}

export const HomePage: React.FC<HomePageProps> = ({
  areas,
  selectedArea,
  onChangeArea,
  selectedStatus,
  onChangeStatus,
  erradasCount,
  onStatsChanged,
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [ordem, setOrdem] = useState<OrdemFiltro>('sequencial');
  const [shuffleTick, setShuffleTick] = useState(0);

  const [questoes, setQuestoes] = useState<Questao[]>([]);
  const [totalFiltered, setTotalFiltered] = useState(0);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [direction, setDirection] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedOption, setSelectedOption] = useState<AlternativaLetra | null>(null);
  const [answerMap, setAnswerMap] = useState<Record<string, ResponderResponse>>({});
  const [submitting, setSubmitting] = useState(false);
  const [reportingQuestao, setReportingQuestao] = useState<Questao | null>(null);

  // Debounce text search
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchQuery);
    }, 240);
    return () => window.clearTimeout(timer);
  }, [searchQuery]);

  // Fetch filtered queue
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    api
      .getQuestoes({
        area: selectedArea,
        status: selectedStatus,
        busca: debouncedSearch,
        ordem,
        limit: 1000,
      })
      .then((res) => {
        if (cancelled) return;
        setQuestoes(res.items);
        setTotalFiltered(res.total);
        setCurrentIndex(0);
        setSelectedOption(null);
        setAnswerMap({});
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : 'Erro ao carregar questões.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedArea, selectedStatus, debouncedSearch, ordem, shuffleTick]);

  const currentQuestao = questoes[currentIndex] || null;
  const currentAnswer = currentQuestao ? answerMap[currentQuestao.id] || null : null;

  useEffect(() => {
    if (currentQuestao) {
      const prevAns = answerMap[currentQuestao.id];
      setSelectedOption(prevAns ? prevAns.alternativa_escolhida : null);
    }
  }, [currentIndex, currentQuestao, answerMap]);

  const handlePrev = useCallback(() => {
    if (currentIndex > 0) {
      setDirection(-1);
      setCurrentIndex((idx) => idx - 1);
    }
  }, [currentIndex]);

  const handleNext = useCallback(() => {
    if (currentIndex < questoes.length - 1) {
      setDirection(1);
      setCurrentIndex((idx) => idx + 1);
    }
  }, [currentIndex, questoes.length]);

  const handleConfirmAnswer = useCallback(async () => {
    if (!currentQuestao || !selectedOption || currentAnswer || submitting) return;
    setSubmitting(true);
    try {
      const res = await api.responderQuestao(currentQuestao.id, selectedOption);
      setAnswerMap((prev) => ({ ...prev, [currentQuestao.id]: res }));
      setQuestoes((prev) =>
        prev.map((q) =>
          q.id === currentQuestao.id
            ? {
                ...q,
                ultimo_status: res.ultimo_status,
                ultima_alternativa: res.alternativa_escolhida,
                total_tentativas: res.total_tentativas,
              }
            : q,
        ),
      );
      onStatsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao registrar tentativa.');
    } finally {
      setSubmitting(false);
    }
  }, [currentQuestao, selectedOption, currentAnswer, submitting, onStatsChanged]);

  // Global Keyboard Shortcuts (A-E, Enter, ArrowLeft, ArrowRight, P, R)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (reportingQuestao) return;
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return;
      }
      if (!currentQuestao || e.metaKey || e.ctrlKey || e.altKey) return;

      const upper = e.key.toUpperCase();
      if (['A', 'B', 'C', 'D', 'E'].includes(upper) && !currentAnswer) {
        e.preventDefault();
        setSelectedOption(upper as AlternativaLetra);
        return;
      }
      if (e.key === 'Enter') {
        e.preventDefault();
        if (currentAnswer) {
          handleNext();
        } else if (selectedOption) {
          void handleConfirmAnswer();
        }
        return;
      }
      if (e.key === 'ArrowRight') {
        e.preventDefault();
        handleNext();
        return;
      }
      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handlePrev();
        return;
      }
      if (upper === 'P') {
        e.preventDefault();
        window.open(
          getPdfPageUrl(currentQuestao.pdf_origem_path, currentQuestao.pagina_pdf),
          '_blank',
          'noopener,noreferrer',
        );
        return;
      }
      if (upper === 'G' && currentQuestao.gabarito_pdf_path) {
        e.preventDefault();
        window.open(
          getPdfPageUrl(currentQuestao.gabarito_pdf_path, currentQuestao.pagina_gabarito ?? 1),
          '_blank',
          'noopener,noreferrer',
        );
        return;
      }
      if (upper === 'R') {
        e.preventDefault();
        setReportingQuestao(currentQuestao);
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    currentQuestao,
    currentAnswer,
    selectedOption,
    reportingQuestao,
    handleConfirmAnswer,
    handleNext,
    handlePrev,
  ]);

  const handleToggleShuffle = () => {
    if (ordem === 'sequencial') {
      setOrdem('aleatoria');
    } else {
      setOrdem('sequencial');
    }
    setShuffleTick((t) => t + 1);
  };

  return (
    <div className="space-y-6 pb-12">
      <SearchFilterBar
        areas={areas}
        selectedArea={selectedArea}
        onChangeArea={onChangeArea}
        selectedStatus={selectedStatus}
        onChangeStatus={onChangeStatus}
        searchQuery={searchQuery}
        onChangeSearch={setSearchQuery}
        ordem={ordem}
        onToggleShuffle={handleToggleShuffle}
        erradasCount={erradasCount}
      />

      {/* Progress Strip */}
      {!loading && questoes.length > 0 && (
        <div className="w-full max-w-[960px] mx-auto flex items-center gap-3">
          <span className="font-mono text-xs font-medium text-ink-muted shrink-0">
            {currentIndex + 1} <span className="text-ink-subtle">/ {questoes.length}</span>
          </span>
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-muted">
            <div
              className="h-full rounded-full bg-accent transition-all duration-300"
              style={{ width: `${Math.min(100, ((currentIndex + 1) / questoes.length) * 100)}%` }}
            />
          </div>
          {ordem === 'aleatoria' && (
            <button
              type="button"
              onClick={() => setShuffleTick((t) => t + 1)}
              className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted hover:text-ink transition-colors shrink-0"
              title="Reembaralhar fila atual"
            >
              <RotateCcw className="h-3 w-3" />
              <span>Reembaralhar</span>
            </button>
          )}
          <span className="font-mono text-xs text-ink-subtle shrink-0">
            {totalFiltered} {totalFiltered === 1 ? 'questão filtrada' : 'questões filtradas'}
          </span>
        </div>
      )}

      {/* Main Workspace State */}
      {loading ? (
        <div className="w-full max-w-[960px] mx-auto rounded-2xl border border-line bg-surface p-8 space-y-5 animate-pulse">
          <div className="h-6 w-1/3 rounded bg-surface-muted" />
          <div className="space-y-2.5">
            <div className="h-4 w-full rounded bg-surface-muted" />
            <div className="h-4 w-11/12 rounded bg-surface-muted" />
            <div className="h-4 w-3/4 rounded bg-surface-muted" />
          </div>
          <div className="space-y-2.5 pt-4">
            {[1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="h-12 w-full rounded-xl bg-surface-muted" />
            ))}
          </div>
        </div>
      ) : error ? (
        <div className="w-full max-w-[960px] mx-auto rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-center">
          <p className="text-sm font-medium text-rose-700 dark:text-rose-300">{error}</p>
        </div>
      ) : !currentQuestao ? (
        <div className="w-full max-w-[960px] mx-auto rounded-2xl border border-line bg-surface px-6 py-14 text-center space-y-4 shadow-editorial dark:shadow-editorial-dark">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-accent-soft text-accent">
            <BookOpen className="h-6 w-6" />
          </div>
          <div className="space-y-1">
            <h3 className="font-serif text-xl font-semibold text-ink">
              Nenhuma questão encontrada para este filtro
            </h3>
            <p className="text-sm text-ink-muted max-w-md mx-auto">
              {selectedStatus === 'erradas'
                ? 'Excelente! Você não possui questões pendentes na fila de erradas para esta seleção.'
                : 'Experimente limpar o termo de busca ou selecionar outra área de conhecimento.'}
            </p>
          </div>
          <div className="pt-2 flex items-center justify-center gap-2.5">
            <button
              type="button"
              onClick={() => {
                onChangeArea('aleatoria');
                onChangeStatus('todas');
                setSearchQuery('');
              }}
              className="rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-accent-foreground hover:opacity-95 transition-opacity"
            >
              Limpar Filtros
            </button>
          </div>
        </div>
      ) : (
        <QuestionCard
          questao={currentQuestao}
          selectedOption={selectedOption}
          onSelectOption={setSelectedOption}
          answerResult={currentAnswer}
          submitting={submitting}
          onConfirmAnswer={() => void handleConfirmAnswer()}
          onPrev={handlePrev}
          onNext={handleNext}
          hasPrev={currentIndex > 0}
          hasNext={currentIndex < questoes.length - 1}
          onOpenReport={(q) => setReportingQuestao(q)}
          direction={direction}
        />
      )}

      <ReportModal
        questao={reportingQuestao}
        onClose={() => setReportingQuestao(null)}
        onReported={(updated) => {
          setQuestoes((prev) => prev.map((q) => (q.id === updated.id ? updated : q)));
          onStatsChanged();
        }}
      />
    </div>
  );
};
