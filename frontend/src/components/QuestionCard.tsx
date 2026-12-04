import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FileText,
  FileCheck2,
  Flag,
  ChevronDown,
  ChevronUp,
  ZoomIn,
  X,
  CheckCircle2,
  XCircle,
  Sparkles,
  ArrowRight,
  ArrowLeft,
  Check,
} from 'lucide-react';
import {
  AlternativaLetra,
  getAssetUrl,
  getPdfPageUrl,
  Questao,
  ResponderResponse,
} from '@/api/client';
import { SupportTextView } from '@/components/SupportTextView';
import { cn } from '@/lib/utils';

const LETTERS: AlternativaLetra[] = ['A', 'B', 'C', 'D', 'E'];

interface QuestionCardProps {
  questao: Questao;
  selectedOption: AlternativaLetra | null;
  onSelectOption: (opt: AlternativaLetra) => void;
  answerResult: ResponderResponse | null;
  submitting: boolean;
  onConfirmAnswer: () => void;
  onPrev: () => void;
  onNext: () => void;
  hasPrev: boolean;
  hasNext: boolean;
  onOpenReport: (questao: Questao) => void;
  direction: number;
}

export const QuestionCard: React.FC<QuestionCardProps> = ({
  questao,
  selectedOption,
  onSelectOption,
  answerResult,
  submitting,
  onConfirmAnswer,
  onPrev,
  onNext,
  hasPrev,
  hasNext,
  onOpenReport,
  direction,
}) => {
  const [supportOpen, setSupportOpen] = useState(true);
  const [zoomOpen, setZoomOpen] = useState(false);

  useEffect(() => {
    // Keep support text open by default if modest length, or open so student never misses context
    setSupportOpen(true);
    setZoomOpen(false);
  }, [questao.id]);

  const imageUrl = getAssetUrl(questao.imagem_path);
  const pdfUrl = getPdfPageUrl(questao.pdf_origem_path, questao.pagina_pdf);
  const gabaritoUrl = questao.gabarito_pdf_path
    ? getPdfPageUrl(questao.gabarito_pdf_path, questao.pagina_gabarito ?? 1)
    : null;

  const renderHistoryBadge = () => {
    if (questao.ultimo_status === 'acertou') {
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
          <CheckCircle2 className="h-3 w-3" />
          Acertou na última
        </span>
      );
    }
    if (questao.ultimo_status === 'errou') {
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/10 px-2.5 py-0.5 text-[11px] font-medium text-rose-700 dark:text-rose-300">
          <XCircle className="h-3 w-3" />
          Errou na última
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-line bg-surface-muted/70 px-2.5 py-0.5 text-[11px] font-medium text-ink-muted">
        <Sparkles className="h-3 w-3 text-accent" />
        Inédita
      </span>
    );
  };

  return (
    <>
      <AnimatePresence mode="wait" initial={false}>
        <motion.article
          key={questao.id}
          initial={{ opacity: 0, x: direction >= 0 ? 10 : -10, y: 6 }}
          animate={{ opacity: 1, x: 0, y: 0 }}
          exit={{ opacity: 0, x: direction >= 0 ? -10 : 10, y: -4 }}
          transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
          className="w-full max-w-[960px] mx-auto rounded-2xl border border-line bg-surface shadow-editorial dark:shadow-editorial-dark overflow-hidden"
        >
          {/* Editorial Top Hairline */}
          <div className="h-1 w-full bg-gradient-to-r from-accent via-accent/60 to-transparent" />

          {/* Header */}
          <header className="border-b border-line px-5 py-4 sm:px-8 sm:py-5">
            <div className="flex flex-wrap sm:flex-nowrap items-center justify-between gap-3">
              <div className="flex min-w-0 flex-wrap sm:flex-nowrap items-center gap-2">
                <span className="inline-flex shrink-0 items-center rounded-lg bg-ink px-2.5 py-1 font-mono text-xs font-bold tracking-tight text-surface">
                  Q.{String(questao.numero_questao).padStart(2, '0')}
                </span>
                <span className="shrink-0 font-mono text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  {questao.orgao} · {questao.ano}
                </span>
                <span className="shrink-0 text-ink-subtle">•</span>
                <span className="truncate rounded-md bg-accent-soft px-2.5 py-0.5 text-xs font-semibold text-accent">
                  {questao.area_conhecimento}
                </span>
                <span className="shrink-0">{renderHistoryBadge()}</span>
              </div>

              <div className="flex shrink-0 items-center gap-1.5">
                <a
                  href={pdfUrl}
                  target="_blank"
                  rel="noreferrer"
                  title={`Abrir PDF da prova na página ${questao.pagina_pdf} (Atalho: P)`}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas/70 px-2.5 py-1.5 text-xs font-medium text-ink-muted hover:border-accent/40 hover:text-ink transition-colors"
                >
                  <FileText className="h-3.5 w-3.5 text-accent" />
                  <span>Prova</span>
                  <span className="font-mono text-[10px] text-ink-subtle">p.{questao.pagina_pdf}</span>
                </a>

                {gabaritoUrl && (
                  <a
                    href={gabaritoUrl}
                    target="_blank"
                    rel="noreferrer"
                    title={`Abrir PDF do gabarito oficial na página ${questao.pagina_gabarito ?? 1} (Atalho: G)`}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas/70 px-2.5 py-1.5 text-xs font-medium text-ink-muted hover:border-accent/40 hover:text-ink transition-colors"
                  >
                    <FileCheck2 className="h-3.5 w-3.5 text-accent" />
                    <span>Gabarito</span>
                    <span className="font-mono text-[10px] text-ink-subtle">
                      p.{questao.pagina_gabarito ?? 1}
                    </span>
                  </a>
                )}

                <button
                  type="button"
                  onClick={() => onOpenReport(questao)}
                  title="Reportar defeito na questão (Atalho: R)"
                  className={cn(
                    'inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors',
                    questao.tem_problema
                      ? 'border-amber-500/40 bg-amber-500/15 text-amber-700 dark:text-amber-300'
                      : 'border-line bg-canvas/70 text-ink-muted hover:border-amber-500/40 hover:text-amber-600 dark:hover:text-amber-400',
                  )}
                >
                  <Flag className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">
                    {questao.tem_problema ? 'Sinalizada' : 'Reportar'}
                  </span>
                </button>
              </div>
            </div>

            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-subtle">
              <span className="truncate max-w-xl" title={questao.cargo}>
                Cargo: <strong className="font-medium text-ink-muted">{questao.cargo}</strong>
              </span>

              {questao.topicos.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {questao.topicos.map((topico) => (
                    <span
                      key={topico}
                      className="rounded border border-line bg-surface-muted/50 px-1.5 py-0.5 font-mono text-[10px] text-ink-muted"
                    >
                      #{topico}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </header>

          {/* Body */}
          <div className="px-5 py-6 sm:px-8 sm:py-7 space-y-6">
            {/* Collapsible Support Text */}
            {questao.texto_apoio && (
              <div className="rounded-xl border border-line bg-canvas/65 overflow-hidden">
                <button
                  type="button"
                  onClick={() => setSupportOpen((prev) => !prev)}
                  className="flex w-full items-center justify-between px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wider text-ink-muted hover:bg-surface-muted/50 transition-colors"
                >
                  <span>Texto de Apoio Associado</span>
                  <span className="inline-flex items-center gap-1 font-mono text-[11px] text-ink-subtle">
                    {supportOpen ? 'Recolher' : 'Expandir'}
                    {supportOpen ? (
                      <ChevronUp className="h-3.5 w-3.5" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5" />
                    )}
                  </span>
                </button>

                <AnimatePresence initial={false}>
                  {supportOpen && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden"
                    >
                      <div className="border-t border-line px-4 py-4 sm:px-6 sm:py-5">
                        <SupportTextView text={questao.texto_apoio} />
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            )}

            {/* Question Stem */}
            <div className="text-[16px] sm:text-[16.5px] leading-[1.72] text-ink font-normal whitespace-pre-line">
              {questao.enunciado}
            </div>

            {/* Cropped Figure / Diagram */}
            {imageUrl && (
              <div className="flex flex-col items-center">
                <button
                  type="button"
                  onClick={() => setZoomOpen(true)}
                  className="group relative overflow-hidden rounded-xl border border-line bg-white p-3 shadow-sm hover:border-accent/50 transition-all"
                  title="Clique para ampliar a imagem"
                >
                  <img
                    src={imageUrl}
                    alt={`Figura da questão ${questao.numero_questao}`}
                    className="max-h-80 w-auto object-contain mx-auto"
                  />
                  <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-md bg-black/70 px-2 py-1 text-[11px] font-medium text-white opacity-0 group-hover:opacity-100 transition-opacity">
                    <ZoomIn className="h-3 w-3" />
                    Ampliar
                  </span>
                </button>
              </div>
            )}

            {/* Alternatives A - E */}
            <div className="space-y-2.5 pt-1" role="radiogroup" aria-label="Alternativas">
              {LETTERS.map((letra) => {
                const texto = questao.alternativas[letra];
                const isSelected = selectedOption === letra;
                const isConfirmed = answerResult !== null;
                const isOfficialCorrect = isConfirmed && answerResult.gabarito_correto === letra;
                const isChosenWrong =
                  isConfirmed && !answerResult.acertou && answerResult.alternativa_escolhida === letra;

                return (
                  <motion.button
                    key={letra}
                    type="button"
                    whileTap={!isConfirmed ? { scale: 0.995 } : undefined}
                    onClick={() => {
                      if (!isConfirmed) onSelectOption(letra);
                    }}
                    disabled={isConfirmed}
                    className={cn(
                      'group relative flex w-full items-start gap-3.5 rounded-xl border px-4 py-3.5 text-left transition-all',
                      !isConfirmed &&
                        !isSelected &&
                        'border-line bg-canvas/40 hover:border-ink-subtle/50 hover:bg-surface-muted/45',
                      !isConfirmed &&
                        isSelected &&
                        'border-accent bg-accent-soft/75 ring-1 ring-accent/40',
                      isOfficialCorrect &&
                        'border-emerald-500 bg-emerald-500/15 ring-1 ring-emerald-500/40',
                      isChosenWrong &&
                        'border-rose-500/80 bg-rose-500/10 ring-1 ring-rose-500/30',
                      isConfirmed &&
                        !isOfficialCorrect &&
                        !isChosenWrong &&
                        'border-line/70 bg-canvas/25 opacity-65',
                    )}
                  >
                    <span
                      className={cn(
                        'mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg font-mono text-xs font-bold transition-colors',
                        !isConfirmed &&
                          !isSelected &&
                          'border border-line bg-surface text-ink-muted group-hover:border-ink-subtle group-hover:text-ink',
                        !isConfirmed && isSelected && 'bg-accent text-accent-foreground',
                        isOfficialCorrect && 'bg-emerald-600 text-white',
                        isChosenWrong && 'bg-rose-600 text-white',
                        isConfirmed &&
                          !isOfficialCorrect &&
                          !isChosenWrong &&
                          'border border-line bg-surface text-ink-subtle',
                      )}
                    >
                      {letra}
                    </span>

                    <span className="flex-1 text-[15px] leading-[1.62] text-ink whitespace-pre-line">
                      {texto || <em className="text-ink-subtle">(Vide representação gráfica acima / PDF)</em>}
                    </span>

                    {isOfficialCorrect && (
                      <motion.span
                        initial={{ scale: 0.6, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        className="mt-0.5 shrink-0 inline-flex items-center gap-1 rounded-full bg-emerald-600/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-700 dark:text-emerald-300"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Gabarito
                      </motion.span>
                    )}

                    {isChosenWrong && (
                      <motion.span
                        initial={{ scale: 0.6, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        className="mt-0.5 shrink-0 inline-flex items-center gap-1 rounded-full bg-rose-600/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-700 dark:text-rose-300"
                      >
                        <X className="h-3.5 w-3.5" />
                        Sua escolha
                      </motion.span>
                    )}
                  </motion.button>
                );
              })}
            </div>
          </div>

          {/* Footer Action & Feedback Bar */}
          <footer className="border-t border-line bg-canvas/50 px-5 py-4 sm:px-8 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onPrev}
                disabled={!hasPrev}
                className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3 py-2 text-xs font-semibold text-ink-muted hover:bg-surface-muted hover:text-ink disabled:opacity-40 transition-colors"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Anterior</span>
              </button>

              <button
                type="button"
                onClick={onNext}
                disabled={!hasNext}
                className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3 py-2 text-xs font-semibold text-ink-muted hover:bg-surface-muted hover:text-ink disabled:opacity-40 transition-colors"
              >
                <span>Próxima</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="flex items-center gap-3">
              <AnimatePresence mode="wait">
                {answerResult ? (
                  <motion.div
                    key="feedback"
                    initial={{ opacity: 0, y: 4 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center gap-3"
                  >
                    <span
                      className={cn(
                        'inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold',
                        answerResult.acertou
                          ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30'
                          : 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/30',
                      )}
                    >
                      {answerResult.acertou ? (
                        <>
                          <CheckCircle2 className="h-4 w-4" />
                          Resposta Correta! ({answerResult.gabarito_correto})
                        </>
                      ) : (
                        <>
                          <XCircle className="h-4 w-4" />
                          Incorreta · Gabarito Oficial: {answerResult.gabarito_correto}
                        </>
                      )}
                    </span>

                    {hasNext && (
                      <button
                        type="button"
                        onClick={onNext}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-accent-foreground shadow-sm hover:opacity-95 transition-opacity"
                      >
                        <span>Avançar</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </motion.div>
                ) : (
                  <motion.button
                    key="confirm-btn"
                    type="button"
                    disabled={!selectedOption || submitting}
                    onClick={onConfirmAnswer}
                    className="inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-2.5 text-sm font-semibold text-accent-foreground shadow-sm hover:opacity-95 disabled:opacity-40 transition-all"
                  >
                    <span>{submitting ? 'Registrando...' : 'Responder Questão'}</span>
                    <span className="rounded bg-black/15 px-1.5 py-0.5 font-mono text-[10px] opacity-85">
                      Enter
                    </span>
                  </motion.button>
                )}
              </AnimatePresence>
            </div>
          </footer>
        </motion.article>
      </AnimatePresence>

      {/* Keyboard Legend Strip */}
      <div className="w-full max-w-[960px] mx-auto mt-3 hidden sm:flex flex-wrap items-center justify-center gap-x-5 gap-y-1 text-[11px] text-ink-subtle">
        <span className="inline-flex items-center gap-1.5">
          <kbd className="kbd-cap">A</kbd>–<kbd className="kbd-cap">E</kbd> selecionar opção
        </span>
        <span className="inline-flex items-center gap-1.5">
          <kbd className="kbd-cap">Enter</kbd> confirmar / avançar
        </span>
        <span className="inline-flex items-center gap-1.5">
          <kbd className="kbd-cap">←</kbd> <kbd className="kbd-cap">→</kbd> navegar
        </span>
        <span className="inline-flex items-center gap-1.5">
          <kbd className="kbd-cap">P</kbd> abrir prova
        </span>
        <span className="inline-flex items-center gap-1.5">
          <kbd className="kbd-cap">G</kbd> abrir gabarito
        </span>
        <span className="inline-flex items-center gap-1.5">
          <kbd className="kbd-cap">R</kbd> reportar defeito
        </span>
      </div>

      {/* Image Lightbox Modal */}
      <AnimatePresence>
        {zoomOpen && imageUrl && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setZoomOpen(false)}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm"
          >
            <div className="relative max-h-[90vh] max-w-[92vw] rounded-2xl bg-white p-4 shadow-2xl">
              <button
                type="button"
                onClick={() => setZoomOpen(false)}
                className="absolute -right-3 -top-3 flex h-8 w-8 items-center justify-center rounded-full bg-ink text-surface shadow-md"
                aria-label="Fechar zoom"
              >
                <X className="h-4 w-4" />
              </button>
              <img
                src={imageUrl}
                alt={`Figura ampliada Q.${questao.numero_questao}`}
                className="max-h-[82vh] max-w-[86vw] object-contain"
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
};
