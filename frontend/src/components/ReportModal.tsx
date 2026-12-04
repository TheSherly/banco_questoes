import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AlertTriangle, X, CheckCircle2 } from 'lucide-react';
import { api, Questao } from '@/api/client';

interface ReportModalProps {
  questao: Questao | null;
  onClose: () => void;
  onReported: (updated: Questao) => void;
}

const PRESET_REASONS = [
  'Imagem ou diagrama ausente / cortado',
  'Texto de apoio não vinculado ou truncado',
  'Alternativa com quebra de linha incorreta',
  'Área de conhecimento classificada incorretamente',
  'Divergência no gabarito oficial',
];

export const ReportModal: React.FC<ReportModalProps> = ({ questao, onClose, onReported }) => {
  const [descricao, setDescricao] = useState(questao?.descricao_problema || '');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  React.useEffect(() => {
    if (questao) {
      setDescricao(questao.descricao_problema || '');
      setError(null);
    }
  }, [questao]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!questao) return;
    if (descricao.trim().length < 3) {
      setError('Descreva brevemente o defeito encontrado (mín. 3 caracteres).');
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const updated = await api.reportarProblema(questao.id, descricao.trim());
      onReported(updated);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao reportar problema.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AnimatePresence>
      {questao && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/55 backdrop-blur-sm"
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 10 }}
            transition={{ duration: 0.18 }}
            className="relative z-10 w-full max-w-lg rounded-2xl border border-line bg-surface p-6 shadow-editorial dark:shadow-editorial-dark"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15 text-amber-600 dark:text-amber-400">
                  <AlertTriangle className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="font-serif text-xl font-semibold text-ink">
                    Sinalizar Problema na Questão
                  </h3>
                  <p className="font-mono text-xs text-ink-subtle">
                    Q.{String(questao.numero_questao).padStart(2, '0')} · {questao.orgao}{' '}
                    {questao.ano}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={onClose}
                className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <div>
                <span className="block text-xs font-medium uppercase tracking-wider text-ink-subtle mb-2">
                  Motivos frequentes
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {PRESET_REASONS.map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() =>
                        setDescricao((prev) =>
                          prev.includes(preset) ? prev : prev ? `${prev}; ${preset}` : preset,
                        )
                      }
                      className="rounded-lg border border-line bg-surface-muted/60 px-2.5 py-1 text-xs text-ink-muted hover:border-amber-500/40 hover:bg-amber-500/10 hover:text-ink transition-colors"
                    >
                      + {preset}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label
                  htmlFor="report-desc"
                  className="block text-xs font-medium uppercase tracking-wider text-ink-subtle mb-1.5"
                >
                  Descrição do defeito
                </label>
                <textarea
                  id="report-desc"
                  rows={3}
                  autoFocus
                  value={descricao}
                  onChange={(e) => setDescricao(e.target.value)}
                  placeholder="Ex.: Imagem cortada na alternativa D ou texto de apoio ausente..."
                  className="w-full rounded-xl border border-line bg-canvas px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none"
                />
              </div>

              {error && (
                <p className="rounded-lg bg-rose-500/10 border border-rose-500/25 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
                  {error}
                </p>
              )}

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-xl border border-line px-4 py-2 text-sm font-medium text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 rounded-xl bg-amber-600 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-500 disabled:opacity-50 transition-colors"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {submitting ? 'Enviando...' : 'Enviar para Curadoria'}
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
};
