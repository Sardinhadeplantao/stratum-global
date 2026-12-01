import CabecalhoPainel, { RodapePainel, Selo, SemRodada } from "@/components/painel/CabecalhoPainel";
import Treemap from "@/components/painel/Treemap";
import { dia } from "@/lib/formatar";
import { lerPainel, num } from "@/lib/painel";

export const metadata = { title: "Mapa do S&P 500 · Painel de Mercado" };

export default function Mapa() {
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const int = p.internos;
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/mapa/" />
      <section>
        <h2>Mapa dos constituintes do S&amp;P 500 <Selo p={p} bloco="internos" /></h2>
        {int?.mapa?.length ? (
          <>
            <p>
              {int.mapa.length} papéis no fechamento de {dia(int.data)}: {int.avancos}{" "}
              altas × {int.recuos} baixas. Passe o cursor sobre um retângulo para o
              detalhe do papel.
            </p>
            <Treemap mapa={int.mapa} pesos={int.mapa_pesos} />
            <div className="tabela-rolagem">
              <table>
                <thead><tr><th>Maiores altas</th><th>Dia</th><th>Maiores baixas</th><th>Dia</th></tr></thead>
                <tbody>
                  {[...int.mapa]
                    .sort((a: any, b: any) => b.var_pct - a.var_pct)
                    .slice(0, 8)
                    .map((alta: any, i: number) => {
                      const baixa = [...int.mapa].sort((a: any, b: any) => a.var_pct - b.var_pct)[i];
                      return (
                        <tr key={alta.t}>
                          <td>{alta.t} ({alta.setor ?? "—"})</td>
                          <td>+{num(alta.var_pct)}%</td>
                          <td>{baixa.t} ({baixa.setor ?? "—"})</td>
                          <td>{num(baixa.var_pct)}%</td>
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p className="sem-dado-texto">Mapa sem dado nesta rodada (constituintes indisponíveis).</p>
        )}
      </section>
      <RodapePainel p={p} />
    </main>
  );
}
