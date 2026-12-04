import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  FileText,
  Save,
  Sparkles,
} from 'lucide-react';
import {
  AlternativaLetra,
  api,
  AreaCount,
  getAssetUrl,
  getPdfPageUrl,
  Questao,
} from '@/api/client';
import { cn } from '@/lib/utils';

const LETTERS: AlternativaLetra[] = ['A', 'B', 'C', 'D', 'E'];

interface ProblemasPageProps {
  areas: AreaCount[];
  onResolved: () => void;
}

export const ProblemasPage: React.FC<ProblemasPageProps> = ({ areas, onResolved }) => {
  const [problemas, setProblemas] = useState<Questao[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Editable form state
  const [enunciado, setEnunciado] = useState('');
  const [textoApoio, setTextoApoio] = useState('');
  const [areaConhecimento, setAreaConhecimento] = useState('');
  const [gabarito, setGabarito] = useState<AlternativaLetra>('A');
  const [imagemPath, setImagemPath] = useState('');
  const [alternativas, setAlternativas] = useState<Record<AlternativaLetra, string>>({
    A: '',
    B: '',
    C: '',
    D: '',
    E: '',
  });

  const loadQueue = () => {
    setLoading(true);
    api
      .getProblemas()
      .then((items) => {
        setProblemas(items);
        if (items.length > 0 && (!selectedId || !items.some((x) => x.id === selectedId))) {
          populateEditor(items[0]);
        } else if (items.length === 0) {
          setSelectedId(null);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Erro ao carregar fila.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadQueue();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const populateEditor = (q: Questao) => {
    setSelectedId(q.id);
    setEnunciado(q.enunciado);
    setTextoApoio(q.texto_apoio || '');
    setAreaConhecimento(q.area_conhecimento);
    setGabarito(q.gabarito);
    setImagemPath(q.imagem_path || '');
    setAlternativas({ ...q.alternativas });
    setError(null);
    setFeedback(null);
  };

  const activeQuestao = problemas.find((p) => p.id === selectedId) || null;

  const handleSaveFix = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeQuestao) return;
    setSaving(true);
    setError(null);
    setFeedback(null);

    try {
      await api.corrigirQuestao(activeQuestao.id, {
        enunciado,
        texto_apoio: textoApoio.trim() ? textoApoio : null,
        area_conhecimento: areaConhecimento,
        gabarito,
        imagem_path: imagemPath.trim() ? imagemPath.trim() : null,
        alternativas,
        resolver_problema: true,
      });

      const remaining = problemas.filter((p) => p.id !== activeQuestao.id);
      setProblemas(remaining);
      if (remaining.length > 0) {
        populateEditor(remaining[0]);
      } else {
        setSelectedId(null);
      }
      setFeedback('Questão atualizada no SQLite e removida da fila de pendências.');
      onResolved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao salvar correção.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="max-w-6xl mx-auto space-y-6 pb-14"
    >
      {/* Header */}
      <div className="border-b border-line pb-5">
        <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-amber-600 dark:text-amber-400 font-semibold">
          Curadoria de Qualidade
        </span>
        <h1 className="mt-1 font-serif text-3xl font-semibold tracking-tight text-ink">
          Fila de Problemas Reportados
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Revise questões sinalizadas comparando com a página exata do PDF original e salve ajustes diretamente no banco local.
        </p>
      </div>

      {feedback && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs font-medium text-emerald-700 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      {loading ? (
        <div className="h-64 rounded-2xl border border-line bg-surface animate-pulse" />
      ) : problemas.length === 0 ? (
        <div className="rounded-2xl border border-line bg-surface px-6 py-16 text-center space-y-3 shadow-editorial dark:shadow-editorial-dark">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
            <Sparkles className="h-6 w-6" />
          </div>
          <h3 className="font-serif text-xl font-semibold text-ink">
            Nenhuma questão com problema pendente
          </h3>
          <p className="text-sm text-ink-muted max-w-md mx-auto">
            Todas as questões sinalizadas foram revisadas. Caso encontre algum recorte ou texto truncado durante o estudo, use o botão “Reportar” no cartão da questão.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Queue List */}
          <div className="lg:col-span-4 space-y-2.5">
            {problemas.map((item) => {
              const isSelected = item.id === selectedId;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => populateEditor(item)}
                  className={cn(
                    'w-full rounded-2xl border p-4 text-left transition-all',
                    isSelected
                      ? 'border-amber-500/60 bg-surface shadow-editorial dark:shadow-editorial-dark ring-1 ring-amber-500/30'
                      : 'border-line bg-surface/70 hover:bg-surface',
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-ink">
                      Q.{String(item.numero_questao).padStart(2, '0')} · {item.orgao} {item.ano}
                    </span>
                    <span className="rounded bg-amber-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-700 dark:text-amber-300">
                      Pág. {item.pagina_pdf}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-ink-subtle truncate">{item.cargo}</p>
                  <div className="mt-2.5 flex items-start gap-1.5 rounded-lg bg-amber-500/10 px-2.5 py-1.5 text-xs text-amber-800 dark:text-amber-200">
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                    <span className="line-clamp-2">
                      {item.descricao_problema || 'Sinalizada para revisão manual'}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Right Inline Editor */}
          {activeQuestao && (
            <form
              onSubmit={handleSaveFix}
              className="lg:col-span-8 rounded-2xl border border-line bg-surface p-6 shadow-editorial dark:shadow-editorial-dark space-y-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
                <div>
                  <h2 className="font-serif text-xl font-semibold text-ink">
                    Editor Inline · Q.{String(activeQuestao.numero_questao).padStart(2, '0')} (
                    {activeQuestao.orgao} {activeQuestao.ano})
                  </h2>
                  <p className="font-mono text-xs text-ink-subtle">{activeQuestao.id}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <a
                    href={getPdfPageUrl(activeQuestao.pdf_origem_path, activeQuestao.pagina_pdf)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:border-accent/50 transition-colors"
                  >
                    <FileText className="h-3.5 w-3.5 text-accent" />
                    <span>Prova PDF (p.{activeQuestao.pagina_pdf})</span>
                    <ExternalLink className="h-3 w-3 text-ink-subtle" />
                  </a>

                  {activeQuestao.gabarito_pdf_path && (
                    <a
                      href={getPdfPageUrl(
                        activeQuestao.gabarito_pdf_path,
                        activeQuestao.pagina_gabarito ?? 1,
                      )}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:border-accent/50 transition-colors"
                    >
                      <FileCheck2 className="h-3.5 w-3.5 text-accent" />
                      <span>Gabarito PDF (p.{activeQuestao.pagina_gabarito ?? 1})</span>
                      <ExternalLink className="h-3 w-3 text-ink-subtle" />
                    </a>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-medium uppercase tracking-wider text-ink-subtle mb-1">
                    Área de Conhecimento
                  </label>
                  <input
                    type="text"
                    list="areas-datalist"
                    value={areaConhecimento}
                    onChange={(e) => setAreaConhecimento(e.target.value)}
                    className="w-full rounded-xl border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                  <datalist id="areas-datalist">
                    {areas.map((a) => (
                      <option key={a.area_conhecimento} value={a.area_conhecimento} />
                    ))}
                  </datalist>
                </div>

                <div>
                  <label className="block text-xs font-medium uppercase tracking-wider text-ink-subtle mb-1">
                    Gabarito Oficial
                  </label>
                  <select
                    value={gabarito}
                    onChange={(e) => setGabarito(e.target.value as AlternativaLetra)}
                    className="w-full rounded-xl border border-line bg-canvas px-3 py-2 font-mono text-sm font-bold text-ink focus:border-accent focus:outline-none"
                  >
                    {LETTERS.map((l) => (
                      <option key={l} value={l}>
                        Alternativa {l}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium uppercase tracking-wider text-ink-subtle mb-1">
                  Texto de Apoio (opcional)
                </label>
                <textarea
                  rows={4}
                  value={textoApoio}
                  onChange={(e) => setTextoApoio(e.target.value)}
                  placeholder="Deixe em branco caso a questão não possua texto de apoio..."
                  className="w-full rounded-xl border border-line bg-canvas px-3.5 py-2.5 font-serif text-sm text-ink focus:border-accent focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium uppercase tracking-wider text-ink-subtle mb-1">
                  Enunciado da Questão
                </label>
                <textarea
                  rows={5}
                  required
                  value={enunciado}
                  onChange={(e) => setEnunciado(e.target.value)}
                  className="w-full rounded-xl border border-line bg-canvas px-3.5 py-2.5 text-sm text-ink focus:border-accent focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium uppercase tracking-wider text-ink-subtle mb-1">
                  Arquivo de Imagem em data/assets/images/ (opcional)
                </label>
                <input
                  type="text"
                  value={imagemPath}
                  onChange={(e) => setImagemPath(e.target.value)}
                  placeholder="Ex.: 2024_ufgd_tec_ti_dev_q28.png (ou vazio para remover)"
                  className="w-full rounded-xl border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink focus:border-accent focus:outline-none"
                />
                {imagemPath.trim() && (
                  <div className="mt-2 rounded-xl border border-line bg-white p-2 inline-block">
                    <img
                      src={getAssetUrl(imagemPath) || ''}
                      alt="Preview do recorte"
                      className="max-h-36 object-contain"
                    />
                  </div>
                )}
              </div>

              <div className="space-y-2.5">
                <span className="block text-xs font-medium uppercase tracking-wider text-ink-subtle">
                  Alternativas (A – E)
                </span>
                {LETTERS.map((letra) => (
                  <div key={letra} className="flex items-start gap-2.5">
                    <span className="mt-2 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-line bg-canvas font-mono text-xs font-bold text-ink-muted">
                      {letra}
                    </span>
                    <textarea
                      rows={2}
                      value={alternativas[letra]}
                      onChange={(e) =>
                        setAlternativas((prev) => ({ ...prev, [letra]: e.target.value }))
                      }
                      className="flex-1 rounded-xl border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                    />
                  </div>
                ))}
              </div>

              {error && (
                <p className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-700 dark:text-rose-300">
                  {error}
                </p>
              )}

              <div className="flex items-center justify-end gap-3 border-t border-line pt-4">
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-2.5 text-sm font-semibold text-accent-foreground shadow-sm hover:opacity-95 disabled:opacity-50 transition-opacity"
                >
                  <Save className="h-4 w-4" />
                  <span>{saving ? 'Salvando...' : 'Salvar Correção & Resolver Problema'}</span>
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </motion.div>
  );
};
