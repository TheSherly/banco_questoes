export type UltimoStatus = 'inedita' | 'acertou' | 'errou';
export type StatusFiltro = 'todas' | 'ineditas' | 'erradas' | 'acertadas';
export type OrdemFiltro = 'sequencial' | 'aleatoria';
export type AlternativaLetra = 'A' | 'B' | 'C' | 'D' | 'E';

export interface AreaCount {
  area_conhecimento: string;
  total_questoes: number;
}

export interface Questao {
  id: string;
  banca: string;
  orgao: string;
  ano: number;
  cargo: string;
  numero_questao: number;
  area_conhecimento: string;
  topicos: string[];
  texto_apoio: string | null;
  enunciado: string;
  imagem_path: string | null;
  alternativas: Record<AlternativaLetra, string>;
  gabarito: AlternativaLetra;
  pdf_origem_path: string;
  pagina_pdf: number;
  gabarito_pdf_path: string | null;
  pagina_gabarito: number | null;
  tem_problema: boolean;
  descricao_problema: string | null;
  ultimo_status: UltimoStatus;
  ultima_alternativa: AlternativaLetra | null;
  total_tentativas: number;
}

export interface QuestoesListResponse {
  total: number;
  items: Questao[];
}

export interface ResponderResponse {
  questao_id: string;
  alternativa_escolhida: AlternativaLetra;
  acertou: boolean;
  gabarito_correto: AlternativaLetra;
  total_tentativas: number;
  ultimo_status: UltimoStatus;
}

export interface DesempenhoDia {
  data: string;
  acertos: number;
  erros: number;
  total: number;
  taxa_acerto: number;
}

export interface DesempenhoArea {
  area_conhecimento: string;
  total_banco: number;
  respondidas: number;
  acertos: number;
  erros: number;
  taxa_acerto: number;
}

export interface DesempenhoResponse {
  total_questoes_banco: number;
  questoes_unicas_respondidas: number;
  total_respondidas: number;
  total_acertos: number;
  total_erros: number;
  taxa_acerto: number;
  fila_erradas: number;
  problemas_pendentes: number;
  evolucao_temporal: DesempenhoDia[];
  por_area: DesempenhoArea[];
}

export interface CorrigirQuestaoPayload {
  enunciado?: string;
  texto_apoio?: string | null;
  alternativas?: Record<AlternativaLetra, string>;
  gabarito?: AlternativaLetra;
  area_conhecimento?: string;
  topicos?: string[];
  imagem_path?: string | null;
  resolver_problema?: boolean;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Erro HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) {
        detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }

  return response.json() as Promise<T>;
}

export function getAssetUrl(imagemPath: string | null): string | null {
  if (!imagemPath) return null;
  const clean = imagemPath.replace(/^\/?(?:data\/)?(?:assets\/images\/|assets\/)?/, '');
  return `${API_BASE}/assets/${encodeURIComponent(clean)}`;
}

export function getPdfPageUrl(pdfOrigemPath: string, paginaPdf: number): string {
  const clean = pdfOrigemPath.replace(/^\/+/, '');
  const encoded = clean
    .split('/')
    .map((segment) => encodeURIComponent(segment))
    .join('/');
  return `${API_BASE}/pdfs/${encoded}#page=${paginaPdf}`;
}

export const api = {
  getAreas(): Promise<AreaCount[]> {
    return requestJson<AreaCount[]>('/api/areas');
  },

  getQuestoes(params: {
    area?: string;
    status?: StatusFiltro;
    busca?: string;
    ordem?: OrdemFiltro;
    orgao?: string;
    limit?: number;
    offset?: number;
  }): Promise<QuestoesListResponse> {
    const qs = new URLSearchParams();
    if (params.area) qs.set('area', params.area);
    if (params.status) qs.set('status', params.status);
    if (params.busca?.trim()) qs.set('busca', params.busca.trim());
    if (params.ordem) qs.set('ordem', params.ordem);
    if (params.orgao) qs.set('orgao', params.orgao);
    if (params.limit) qs.set('limit', String(params.limit));
    if (params.offset) qs.set('offset', String(params.offset));
    return requestJson<QuestoesListResponse>(`/api/questoes?${qs.toString()}`);
  },

  responderQuestao(questaoId: string, alternativa: AlternativaLetra): Promise<ResponderResponse> {
    return requestJson<ResponderResponse>(`/api/questoes/${encodeURIComponent(questaoId)}/responder`, {
      method: 'POST',
      body: JSON.stringify({ alternativa_escolhida: alternativa }),
    });
  },

  reportarProblema(questaoId: string, descricaoProblema: string): Promise<Questao> {
    return requestJson<Questao>(`/api/questoes/${encodeURIComponent(questaoId)}/reportar`, {
      method: 'PATCH',
      body: JSON.stringify({ descricao_problema: descricaoProblema }),
    });
  },

  corrigirQuestao(questaoId: string, payload: CorrigirQuestaoPayload): Promise<Questao> {
    return requestJson<Questao>(`/api/questoes/${encodeURIComponent(questaoId)}/corrigir`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  getDesempenho(): Promise<DesempenhoResponse> {
    return requestJson<DesempenhoResponse>('/api/desempenho');
  },

  getProblemas(): Promise<Questao[]> {
    return requestJson<Questao[]>('/api/problemas');
  },
};
