import CabecalhoPainel, { RodapePainel, Selo, SemRodada } from "@/components/painel/CabecalhoPainel";
import { dia, linhaMinigrafico } from "@/lib/formatar";
import { lerPainel, num, sinal } from "@/lib/painel";

export const metadata = { title: "Painel de Mercado · Stratum Global" };

const ROTULOS_COMPONENTE: Record<string, string> = {
  vix: "VIX", vvix: "VVIX", move: "MOVE", cor3m: "COR3M",
  vix_vix3m: "VIX/VIX3M", skew: "SKEW", baa10y: "Spread Baa",
};
const ROTULOS_SUBSCORE: Record<string, string> = {
  vol_acoes: "Vol de ações", vol_vol: "Vol da vol", vol_bonds: "Vol de bonds",
  correlacao: "Correlação", cauda: "Cauda (SKEW)", credito: "Crédito",
  estrutura: "Estrutura VIX/VIX3M",
};

function Grafico({ pontos, rotulo }: { pontos?: [string, number][]; rotulo: string }) {
  const valores = (pontos ?? []).map(([, v]) => v);
  const linha = linhaMinigrafico(valores, 640, 90);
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

export default function PainelHoje() {
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const f = p.faixa;
  const faixa: [string, string, string][] = [
    ["VIX", num(f.vix.valor), `${sinal(f.vix.delta_pct)}%`],
    ["S&P 500", num(f.spx.valor), `${sinal(f.spx.delta_pct)}%`],
    ["Juro 10a (EUA)", `${num(f.us10y.valor, 3)}%`, `${sinal(f.us10y.delta, 3)} pp`],
    ["HY OAS", num(f.hy_oas.valor), `${sinal(f.hy_oas.delta, 2)} pp`],
  ];
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/" />

      <section aria-label="Mercados no fechamento">
        <div className="faixa-mercados">
          {faixa.map(([nome, valor, delta]) => (
            <div key={nome} className="cartao">
              <span className="rotulo">{nome}</span>
              <strong>{valor}</strong>
              <span className="discreto">{delta} no dia</span>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2>Termômetros de stress <Selo p={p} bloco="termometro" /></h2>
        <p>
          v1 <strong>{num(p.termometro, 1)}</strong> · v2 (com SKEW e spread Baa){" "}
          <strong>{num(p.termometro_v2, 1)}</strong> · v3 (7 subscores){" "}
          <strong>{num(p.termometro_v3.valor, 1)}</strong>. Percentil de cada componente
          contra o próprio histórico na janela comum desde{" "}
          {dia(p.termometro_v2_detalhe.janela_desde)}; 100 = o mais estressado da janela.
        </p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Componente (v2)</th><th>Percentil</th><th>Subscore (v3)</th><th>Valor</th></tr></thead>
            <tbody>
              {Object.entries(p.termometro_v2_detalhe.componentes).map(([id, v], i) => {
                const sub = Object.entries(p.termometro_v3.subscores)[i];
                return (
                  <tr key={id}>
                    <td>{ROTULOS_COMPONENTE[id] ?? id}</td>
                    <td>{num(v, 1)}</td>
                    <td>{sub ? (ROTULOS_SUBSCORE[sub[0]] ?? sub[0]) : "—"}</td>
                    <td>{sub ? num(sub[1], 1) : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <Grafico pontos={p.graficos.termometro_v2} rotulo="Termômetro v2 (2 anos)" />
        <Grafico pontos={p.graficos.spx} rotulo="S&P 500 (2 anos)" />
      </section>

      <section>
        <h2>Placar de risco do dia</h2>
        <p>
          <strong>{p.painel.classificacao}</strong> — {p.painel.placar_piora} em piora,{" "}
          {p.painel.placar_melhora} em melhora. {p.painel.leitura}
        </p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Indicador</th><th>Valor</th><th>5 sessões</th><th>Status</th><th>Regra</th></tr></thead>
            <tbody>
              {p.painel.indicadores.map((i) => (
                <tr key={i.id}>
                  <td>{i.nome}</td>
                  <td>{typeof i.valor === "number" ? num(i.valor, 2) : (i.valor ?? "—")}</td>
                  <td>{i.var_5s_pct !== null ? `${sinal(i.var_5s_pct)}%` : sinal(i.var_5s, 3)}</td>
                  <td><span className={`status-${i.status.toLowerCase()}`}>{i.status}</span></td>
                  <td className="discreto">{i.leitura}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>De onde vem o stress</h2>
        <p>{p.atribuicao.veredito}</p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Fonte</th><th>Score (0–100)</th></tr></thead>
            <tbody>
              {p.atribuicao.fontes.map((fonte) => (
                <tr key={fonte.id}><td>{fonte.rotulo}</td><td>{num(fonte.score, 1)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Níveis do analista <Selo p={p} bloco="niveis" /></h2>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Nível</th><th>Atual</th><th>Distância</th><th>Atingido?</th></tr></thead>
            <tbody>
              {p.niveis.map((n) => (
                <tr key={n.id}>
                  <td>{n.nome} ({num(n.nivel, n.nivel < 10 ? 1 : 0)})</td>
                  <td>{num(n.atual)}</td>
                  <td>{sinal(n.distancia_pct, 1)}%</td>
                  <td>{n.atingido ? "sim" : "não"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Frescor dos blocos</h2>
        <p className="discreto">
          Cada bloco com a data do dado que o alimenta e o atraso esperado da fonte.
          “Fase 2” = bloco ainda não medido nesta fase.
        </p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Bloco</th><th>Estado</th><th>Dado de</th><th>Atraso</th></tr></thead>
            <tbody>
              {p.frescor.map((b) => (
                <tr key={b.id}>
                  <td>{b.rotulo}</td>
                  <td><Selo p={p} bloco={b.id} /></td>
                  <td>{b.data_obs ? dia(b.data_obs) : "—"}</td>
                  <td>{b.lag_real_dias === null ? "—" : `${b.lag_real_dias} dias úteis`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <RodapePainel p={p} />
    </main>
  );
}
