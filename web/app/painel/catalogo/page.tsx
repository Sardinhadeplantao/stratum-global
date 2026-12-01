import Link from "next/link";
import CabecalhoPainel, { RodapePainel, SemRodada } from "@/components/painel/CabecalhoPainel";
import { Sparkline } from "@/components/painel/Graficos";
import { dia } from "@/lib/formatar";
import { lerPainel, num, sinal } from "@/lib/painel";

export const metadata = { title: "Catálogo de séries · Painel de Mercado" };

export default function Catalogo() {
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const categorias = [...new Set((p.catalogo ?? []).map((c) => c.categoria))];
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/catalogo/" />
      <section>
        <h2>Catálogo de séries</h2>
        <p className="discreto">
          Todas as séries do painel com valor atual, percentil contra o próprio
          histórico, variações e fonte. Clique numa série para o gráfico e o histórico.
          Percentil expansivo sobre as observações disponíveis (mínimo de 252).
        </p>
        {categorias.map((categoria) => (
          <div key={categoria}>
            <h3>{categoria}</h3>
            <div className="tabela-rolagem">
              <table>
                <thead>
                  <tr>
                    <th>Série</th><th>Valor</th><th>Dado de</th><th>Percentil</th>
                    <th>1 obs</th><th>5 obs</th><th>Histórico</th><th>Fonte</th>
                  </tr>
                </thead>
                <tbody>
                  {(p.catalogo ?? [])
                    .filter((c) => c.categoria === categoria)
                    .map((c) => (
                      <tr key={c.key}>
                        <td>
                          <Link href={`/painel/serie/${c.key}/`}>{c.nome}</Link>
                        </td>
                        <td>{num(c.valor, c.valor !== null && Math.abs(c.valor) < 10 ? 3 : 2)}</td>
                        <td>{dia(c.data)}</td>
                        <td>{c.percentil !== null ? num(c.percentil, 1) : "—"}</td>
                        <td>{c.var1 !== null ? `${sinal(c.var1)}%` : "—"}</td>
                        <td>{c.var5 !== null ? `${sinal(c.var5)}%` : "—"}</td>
                        <td><Sparkline valores={c.spark} /></td>
                        <td className="discreto">{c.fonte} · {c.freq} · desde {dia(c.desde)}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </section>
      <RodapePainel p={p} />
    </main>
  );
}
