import Link from "next/link";
import { dia } from "@/lib/formatar";
import { CLASSE_FRESCOR, TEXTO_FRESCOR, type Painel } from "@/lib/painel";

const ABAS: [string, string][] = [
  ["/painel/", "Hoje"],
  ["/painel/juros/", "Juros & Macro"],
  ["/painel/stress/", "Stress & Vol"],
  ["/painel/valuation/", "Valuation"],
  ["/painel/mapa/", "Mapa S&P 500"],
  ["/painel/catalogo/", "Catálogo"],
];

/** Cabeçalho comum das páginas do painel: referência, frescor e abas. */
export default function CabecalhoPainel({ p, aba }: { p: Painel; aba: string }) {
  return (
    <>
      <h1>Painel de Mercado</h1>
      <p className="lead">
        {p.meta.referencia} (último pregão normal: {dia(p.meta.pregao.ultimo_pregoa)}
        {p.meta.pregao.feriado ? " — feriado nos EUA" : ""}). Frescor:{" "}
        {p.frescor_resumo.verde} em dia, {p.frescor_resumo.ambar} atrasados,{" "}
        {p.frescor_resumo.vermelho} velhos/sem dado.
      </p>
      <nav className="painel-abas" aria-label="Abas do painel">
        {ABAS.map(([href, rotulo]) => (
          <Link key={href} href={href} className={href === aba ? "aba-ativa" : undefined}>
            {rotulo}
          </Link>
        ))}
      </nav>
    </>
  );
}

/** Selo de frescor de um bloco, com a data da observação. */
export function Selo({ p, bloco }: { p: Painel; bloco: string }) {
  const b = p.frescor.find((x) => x.id === bloco);
  if (!b) return null;
  return (
    <span className={`selo ${CLASSE_FRESCOR[b.status]}`} title={b.detalhe ?? undefined}>
      {TEXTO_FRESCOR[b.status]}
      {b.data ? ` · dado de ${dia(b.data)}` : ""}
    </span>
  );
}

/** Sem snapshot ainda (nenhuma rodada do painel gravada). */
export function SemRodada() {
  return (
    <main className="pagina">
      <h1>Painel de Mercado</h1>
      <p className="lead">
        Ainda não há rodada do painel gravada no banco. A primeira rodada de fechamento
        (dias úteis, 19h43 e 5h52 de Brasília) preenche esta página.
      </p>
    </main>
  );
}

/** Rodapé comum: fontes, fase e o aviso educacional. */
export function RodapePainel({ p }: { p: Painel }) {
  return (
    <footer className="rodape">
      <p className="discreto">
        Fontes: {p.meta.fontes}. {p.meta.fase}. Todo bloco mostra a data do dado e a
        fonte; bloco sem dado aparece como n/d, nunca com número inventado. {p.meta.aviso}
      </p>
      <section className="analise" aria-label="Análise (Fase 3)">
        <h2>Análise</h2>
        <p className="discreto">
          A camada do analista (tese, Carta e briefing do dia) entra na Fase 3, sempre
          rotulada como análise e separada dos dados medidos acima (decisão 0019).
        </p>
      </section>
    </footer>
  );
}
