import CabecalhoPainel, { RodapePainel, Selo, SemRodada } from "@/components/painel/CabecalhoPainel";
import { dia, linhaMinigrafico } from "@/lib/formatar";
import { lerPainel, num, sinal } from "@/lib/painel";

export const metadata = { title: "Stress & Vol · Painel de Mercado" };

function Grafico({ pontos, rotulo }: { pontos?: [string, number][]; rotulo: string }) {
  const linha = linhaMinigrafico((pontos ?? []).map(([, v]) => v), 640, 90);
  if (!linha || !pontos?.length) return null;
  return (
    <figure className="grafico">
      <svg viewBox="0 0 640 90" role="img" aria-label={rotulo} preserveAspectRatio="none">
        <polyline points={linha} fill="none" stroke="var(--destaque)" strokeWidth="1.6" />
      </svg>
      <figcaption className="discreto">
        {rotulo}: {dia(pontos[0][0])} a {dia(pontos[pontos.length - 1][0])}
      </figcaption>
    </figure>
  );
}

export default function StressVol() {
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const v = p.volatilidade;
  const vrp = v.vrp;
  const cred = p.credito;
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/stress/" />

      <section>
        <h2>Família de volatilidade <Selo p={p} bloco="volatilidade" /></h2>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Índice</th><th>Valor</th><th>Percentil (histórico)</th><th>1 sessão</th><th>5 sessões</th></tr></thead>
            <tbody>
              {v.familia.map((f: any) => (
                <tr key={f.id}>
                  <td>{f.nome}</td>
                  <td>{num(f.valor)}</td>
                  <td>{num(f.percentil, 1)}</td>
                  <td>{sinal(f.var_1s_pct)}%</td>
                  <td>{sinal(f.var_5s_pct)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Dispersão entre índices: <strong>{num(v.dispersao.amplitude_pp, 1)} pp</strong> —{" "}
          {v.dispersao.leitura}. Spreads contra o VIX: VXN−VIX {num(v.spreads_detalhe.vxn_menos_vix.valor)}{" "}
          (percentil {num(v.spreads_detalhe.vxn_menos_vix.percentil, 1)}), RVX−VIX{" "}
          {num(v.spreads_detalhe.rvx_menos_vix.valor)}, VXD−VIX {num(v.spreads_detalhe.vxd_menos_vix.valor)},
          VIXEQ−VIX {num(v.spreads_detalhe.vixeq_menos_vix.valor)}.
        </p>
        <Grafico pontos={p.graficos.vix} rotulo="VIX (2 anos)" />
      </section>

      <section>
        <h2>Curva de volatilidade <Selo p={p} bloco="curva_vol" /></h2>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Prazo</th><th>Vol implícita</th></tr></thead>
            <tbody>
              {p.curva_vol.pontos.map((pt: any) => (
                <tr key={pt.tenor}><td>{pt.tenor}</td><td>{num(pt.valor)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Forma: <strong>{p.curva_vol.forma}</strong> · ponta curta (9d) menos 1 ano:{" "}
          {sinal(p.curva_vol.front_menos_1y)} (percentil {num(p.curva_vol.front_1y_percentil, 1)}) ·
          VIX menos VIX3M: {sinal(p.curva_vol.vix_menos_vix3m)}.
        </p>
      </section>

      <section>
        <h2>Prêmio de risco de vol (VRP) <Selo p={p} bloco="vrp" /></h2>
        <dl className="resumo">
          <dt>Vol realizada 21 sessões</dt><dd>{num(vrp.rv21)}% (há 5 sessões: {num(vrp.rv21_ha_5s)}%)</dd>
          <dt>Vol realizada 10 sessões</dt><dd>{num(vrp.rv10)}%</dd>
          <dt>VRP (VIX − RV21)</dt><dd>{sinal(vrp.vrp)} — z {sinal(vrp.vrp_z)}, percentil {num(vrp.vrp_percentil, 1)} desde 1990</dd>
          <dt>Exposição vol-target 10%</dt><dd>{num(vrp.exposicao_vol_target_pct, 1)}%</dd>
        </dl>
        <p className="discreto">
          VRP negativo = a vol realizada está acima da implícita: vender vol não está
          pagando; fundos de vol-control reduzem exposição (regra do bloco).
        </p>
      </section>

      <section>
        <h2>Vol de câmbio (realizada) <Selo p={p} bloco="fx_vol" /></h2>
        <p>
          Composto (EUR/USD, USD/JPY, GBP/USD): <strong>{num(v.fx_vol.composto.valor_pct)}%</strong>{" "}
          ao ano — percentil {num(v.fx_vol.composto.percentil, 1)} de 2 anos (mediana{" "}
          {num(v.fx_vol.composto.mediana_pct)}%). {v.fx_vol.rotulo}
        </p>
      </section>

      <section>
        <h2>Crédito <Selo p={p} bloco="credito" /></h2>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Spread (OAS)</th><th>Valor</th><th>Percentil</th><th>Mediana</th><th>Pico da janela</th><th>Janela</th></tr></thead>
            <tbody>
              {[["High yield", cred.hy_oas], ["CCC", cred.ccc_oas], ["Investment grade", cred.ig_oas],
                ["HY − IG", cred.spread_hy_ig]].map(([nome, s]: any) => (
                <tr key={nome}>
                  <td>{nome}</td>
                  <td>{num(s.valor)} pp</td>
                  <td>{num(s.percentil, 1)}</td>
                  <td>{num(s.mediana)}</td>
                  <td>{num(s.pico)} ({dia(s.pico_data)})</td>
                  <td className="discreto">{s.janela ? `${dia(s.janela[0])} a ${dia(s.janela[1])}` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Em 5 sessões: HY {sinal(cred.hy_ig_5s.hy_var_bp, 0)} bp, IG {sinal(cred.hy_ig_5s.ig_var_bp, 0)} bp
          (dado de {dia(cred.hy_oas.data)}). Vol realizada do HY OAS:{" "}
          {num(cred.vol_realizada.hy_oas.valor_bp, 0)} bp/ano (percentil{" "}
          {num(cred.vol_realizada.hy_oas.percentil, 1)}); do HYG:{" "}
          {num(cred.vol_realizada.hyg.valor_pct, 1)}%/ano. {cred.leitura}
        </p>
        <p className="discreto">
          Janela dos OAS: o FRED limita as séries ICE a 3 anos; percentil, mediana e
          pico valem para a janela mostrada na tabela (o painel anterior usava uma
          janela mais longa de outra fonte — divergência declarada na decisão 0019).
        </p>
        <Grafico pontos={p.graficos.hy_oas} rotulo="HY OAS (3 anos)" />
      </section>

      <RodapePainel p={p} />
    </main>
  );
}
