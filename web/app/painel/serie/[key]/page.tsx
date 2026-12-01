import Link from "next/link";
import CabecalhoPainel, { RodapePainel, SemRodada } from "@/components/painel/CabecalhoPainel";
import { GraficoLinha } from "@/components/painel/Graficos";
import { dia } from "@/lib/formatar";
import { lerPainel, lerSerie, listarSeries, num, sinal } from "@/lib/painel";

export function generateStaticParams() {
  const chaves = listarSeries();
  // Export estático exige ao menos um parâmetro: sem rodada ainda
  // (banco efêmero das branches), gera a página de reserva.
  return (chaves.length ? chaves : ["indisponivel"]).map((key) => ({ key }));
}

export default async function SerieDetalhe({
  params,
}: {
  // Next 16: params é uma Promise — ler .key sem await devolve
  // undefined e a página sai "sem dado" para toda série (defeito de
  // 01/12/2026). O tipo Promise faz o TypeScript barrar a leitura
  // síncrona.
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const s = lerSerie(key);
  if (!s) {
    return (
      <main className="pagina">
        <CabecalhoPainel p={p} aba="/painel/catalogo/" />
        <p className="sem-dado-texto">
          Série sem dado nesta rodada. Volte ao <Link href="/painel/catalogo/">catálogo</Link>.
        </p>
        <RodapePainel p={p} />
      </main>
    );
  }
  const entrada = (p.catalogo ?? []).find((c) => c.key === key);
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/catalogo/" />
      <section>
        <h2>{s.nome}</h2>
        <dl className="resumo">
          <dt>Valor atual</dt>
          <dd>
            {num(s.valor, s.valor !== null && Math.abs(s.valor) < 10 ? 3 : 2)} em{" "}
            {dia(s.data)}
          </dd>
          <dt>Percentil histórico</dt>
          <dd>{s.percentil !== null ? num(s.percentil, 1) : "— (histórico curto)"}</dd>
          {entrada && (
            <>
              <dt>Variações</dt>
              <dd>
                {entrada.var1 !== null ? `${sinal(entrada.var1)}%` : "—"} (1 obs) ·{" "}
                {entrada.var5 !== null ? `${sinal(entrada.var5)}%` : "—"} (5 obs)
              </dd>
            </>
          )}
          <dt>Fonte</dt>
          <dd>
            {s.fonte} · frequência {s.freq} · categoria {s.categoria}
          </dd>
          <dt>Histórico</dt>
          <dd>
            {s.n_obs} observações, de {dia(s.inicio)} a {dia(s.fim)}
          </dd>
        </dl>
        <GraficoLinha pontos={s.diario_2a} rotulo={`${s.nome} — diário (2 anos)`} altura={140} />
        <GraficoLinha pontos={s.semanal} rotulo={`${s.nome} — semanal (histórico completo)`} altura={140} />
        <p>
          <Link href="/painel/catalogo/">← Voltar ao catálogo</Link>
        </p>
      </section>
      <RodapePainel p={p} />
    </main>
  );
}
