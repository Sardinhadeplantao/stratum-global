import fs from "fs";
import path from "path";

/** Formato do public/dados/painel.json gravado pelo robô do painel
 *  (jobs/painel/snapshot.py, decisão 0019). O site só mostra: nenhum
 *  número é calculado aqui. */

export type BlocoFrescor = {
  id: string;
  rotulo: string;
  status: "verde" | "ambar" | "vermelho" | "pendente";
  data_obs: string | null;
  lag_real_dias: number | null;
  lag_esperado_dias: number | null;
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
  curva_juros: Record<string, any>;
  funding: Record<string, any>;
  inflacao: Record<string, any>;
  trabalho: Record<string, any>;
  valuacao: Record<string, any> | null;
  valuacao2: Record<string, any> | null;
  curva_vol: Record<string, any>;
  credito: Record<string, any>;
  niveis: Record<string, any>[];
  fed_probs: Record<string, any>;
  juros: Record<string, any>;
  volatilidade: Record<string, any>;
  graficos: Record<string, [string, number][]>;
  avisos?: string[];
  sondas: { fonte: string; status: string | number; detalhe: string }[];
  pendentes_fase2: string[];
};

/** Lê o snapshot do painel; sem arquivo (nenhuma rodada ainda), devolve null. */
export function lerPainel(): Painel | null {
  try {
    const arquivo = path.join(process.cwd(), "public", "dados", "painel.json");
    return JSON.parse(fs.readFileSync(arquivo, "utf8")) as Painel;
  } catch {
    return null;
  }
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
