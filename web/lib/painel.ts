import fs from "fs";
import path from "path";

/** Formato do public/dados/painel.json gravado pelo robô do painel
 *  (jobs/painel/snapshot.py, decisão 0019). O site só mostra: nenhum
 *  número é calculado aqui. */

export type BlocoFrescor = {
  id: string;
  bloco: string;
  aba: string;
  fonte: string;
  status: "verde" | "ambar" | "vermelho" | "pendente";
  data: string | null;
  cadencia: string;
  lag_real_dias: number | null;
  lag_esperado: string;
  detalhe: string | null;
};

export type IndicadorPlacar = {
  id: string;
  nome: string;
  valor: number | string | null;
  data: string | null;
  var_5s_pct: number | null;
  var_5s: number | null;
  percentil: number | null;
  status: "Piora" | "Melhora" | "Neutro";
  leitura: string;
};

export type Painel = {
  meta: {
    refDate: string;
    gerado_em: string;
    pregao: { ultimo_pregoa: string; feriado: boolean; nota: string };
    referencia: string;
    fontes: string;
    aviso: string;
    fase: string;
  };
  frescor: BlocoFrescor[];
  frescor_resumo: { verde: number; ambar: number; vermelho: number; pendente: number };
  painel: {
    indicadores: IndicadorPlacar[];
    placar_piora: number;
    placar_melhora: number;
    classificacao: string;
    leitura: string;
  };
  termometro: number | null;
  termometro_v2: number | null;
  termometro_v2_detalhe: {
    componentes: Record<string, number | null>;
    divergencia: number | null;
    janela_desde: string | null;
  };
  termometro_v3: {
    valor: number | null;
    subscores: Record<string, number | null>;
    gap_vol_credito: number | null;
    janela_desde: string | null;
  };
  atribuicao: {
    fontes: { id: string; rotulo: string; score: number | null }[];
    veredito: string;
    tech_led: boolean;
    sistemico: boolean;
  };
  faixa: Record<string, { valor: number | null; delta_pct: number | null; delta: number | null }>;
  macro: Record<string, any>;
  macro2: Record<string, any>;
  curva_juros: Record<string, any>;
  funding: Record<string, any>;
  inflacao: Record<string, any>;
  trabalho: Record<string, any>;
  recessao: Record<string, any>;
  recessao_profunda: Record<string, any>;
  valuacao: Record<string, any> | null;
  valuacao2: Record<string, any> | null;
  curva_vol: Record<string, any>;
  credito: Record<string, any>;
  cross_asset: Record<string, any> | null;
  contexto: Record<string, any> | null;
  correlacao: Record<string, any> | null;
  internos: Record<string, any> | null;
  breadth: Record<string, any> | null;
  fear_greed: Record<string, any> | null;
  rrg: Record<string, any> | null;
  rrg_extras: Record<string, any> | null;
  rrg_cross: Record<string, any> | null;
  niveis: Record<string, any>[];
  v8: Record<string, any>;
  fed_probs: Record<string, any>;
  juros: Record<string, any>;
  cot: Record<string, any>[] | null;
  cot_nq: Record<string, any> | null;
  liqn: Record<string, any> | null;
  ici: Record<string, any> | null;
  cripto: Record<string, any> | null;
  calendario: { data: string; evento: string; tipo: string; fonte: string }[];
  boletim: { itens: string[] };
  catalogo: EntradaCatalogo[];
  volatilidade: Record<string, any>;
  graficos: Record<string, [string, number][]>;
  avisos?: string[];
  sondas: { fonte: string; status: string | number; detalhe: string }[];
  pendentes_fase2: string[];
};

export type EntradaCatalogo = {
  key: string;
  nome: string;
  categoria: string;
  fonte: string;
  freq: string;
  data: string;
  valor: number | null;
  percentil: number | null;
  var1: number | null;
  var5: number | null;
  spark: number[];
  n_obs: number;
  desde: string;
};

/** Família de volatilidade (volatilidade.familia do snapshot).
 *  Os campos de variação são var_1d_pct/var_5d_pct — a página lia
 *  var_1s_pct/var_5s_pct e mostrava "—%" com o dado presente
 *  (defeito de 01/12/2026). Tipo nomeado para o TypeScript barrar
 *  troca de nome de campo. */
export type FamiliaVol = {
  id: string;
  nome: string;
  indice: string;
  detalhe: string;
  valor: number | null;
  data: string;
  var_1d_pct: number | null;
  var_5d_pct: number | null;
  percentil: number | null;
  desde: string;
};

export type SerieDetalhe = {
  key: string;
  nome: string;
  fonte: string;
  freq: string;
  categoria: string;
  valor: number | null;
  data: string;
  percentil: number | null;
  inicio: string;
  fim: string;
  n_obs: number;
  semanal: [string, number][];
  diario_2a: [string, number][];
};

/** Lê o detalhe de uma série (public/dados/series/<key>.json). */
export function lerSerie(key: string): SerieDetalhe | null {
  try {
    const arquivo = path.join(process.cwd(), "public", "dados", "series", `${key}.json`);
    return JSON.parse(fs.readFileSync(arquivo, "utf8")) as SerieDetalhe;
  } catch {
    return null;
  }
}

/** Lista as chaves de série disponíveis para as páginas estáticas. */
export function listarSeries(): string[] {
  try {
    const pasta = path.join(process.cwd(), "public", "dados", "series");
    return fs.readdirSync(pasta).filter((a) => a.endsWith(".json")).map((a) => a.slice(0, -5));
  } catch {
    return [];
  }
}

/** Lê o snapshot do painel; sem arquivo (nenhuma rodada ainda), devolve null. */
export function lerPainel(): Painel | null {
  try {
    const arquivo = path.join(process.cwd(), "public", "dados", "painel.json");
    return normalizarPainel(JSON.parse(fs.readFileSync(arquivo, "utf8")));
  } catch {
    return null;
  }
}

/** Normaliza chaves ausentes: um snapshot de vintage anterior (ex.:
 *  Fase 1, sem catálogo/breadth) não pode derrubar o build do site —
 *  bloco que falta vira vazio/null e a página mostra "sem dado".
 *  Sem meta/frescor não é um snapshot do painel: devolve null. */
export function normalizarPainel(bruto: unknown): Painel | null {
  if (!bruto || typeof bruto !== "object") return null;
  const parcial = bruto as Partial<Painel>;
  if (!parcial.meta || !Array.isArray(parcial.frescor)) return null;
  return {
    catalogo: [],
    calendario: [],
    boletim: { itens: [] },
    sondas: [],
    avisos: [],
    pendentes_fase2: [],
    graficos: {},
    niveis: [],
    macro: {},
    macro2: {},
    curva_juros: {},
    funding: {},
    inflacao: {},
    trabalho: {},
    recessao: {},
    recessao_profunda: null,
    curva_vol: {},
    credito: {},
    v8: {},
    fed_probs: {},
    juros: {},
    volatilidade: {},
    faixa: {},
    cross_asset: null,
    contexto: null,
    correlacao: null,
    internos: null,
    breadth: null,
    fear_greed: null,
    rrg: null,
    rrg_extras: null,
    rrg_cross: null,
    cot: null,
    cot_nq: null,
    liqn: null,
    ici: null,
    cripto: null,
    ...parcial,
  } as Painel;
}

/** Número em pt-BR com casas fixas; n/d vira "—". */
export function num(n: number | null | undefined, casas = 2): string {
  return n === null || n === undefined
    ? "—"
    : n.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
}

/** Número com sinal: "+0,65" / "−1,23" (só formatação). */
export function sinal(n: number | null | undefined, casas = 2): string {
  if (n === null || n === undefined) return "—";
  const t = Math.abs(n).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
  return n > 0 ? `+${t}` : n < 0 ? `−${t}` : t;
}

export const CLASSE_FRESCOR: Record<BlocoFrescor["status"], string> = {
  verde: "frescor-verde",
  ambar: "frescor-ambar",
  vermelho: "frescor-vermelho",
  pendente: "frescor-pendente",
};

export const TEXTO_FRESCOR: Record<BlocoFrescor["status"], string> = {
  verde: "em dia",
  ambar: "atrasado",
  vermelho: "velho/sem dado",
  pendente: "Fase 2",
};
