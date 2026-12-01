import Link from "next/link";
import { notFound } from "next/navigation";
import CabecalhoPainel, { RodapePainel, SemRodada } from "@/components/painel/CabecalhoPainel";
import { GraficoLinha } from "@/components/painel/Graficos";
import { dia } from "@/lib/formatar";
import { lerPainel, lerSerie, listarSeries, num, sinal } from "@/lib/painel";

export function generateStaticParams() {
  return listarSeries().map((key) => ({ key }));
}

export default function SerieDetalhe({ params }: { params: { key: string } }) {
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const s = lerSerie(params.key);
  if (!s) notFound();
  const entrada = p.catalogo.find((c) => c.key === params.key);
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
