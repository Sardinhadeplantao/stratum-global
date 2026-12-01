import Link from "next/link";
import CabecalhoPainel, { RodapePainel, Selo, SemRodada } from "@/components/painel/CabecalhoPainel";
import FaixaViva from "@/components/painel/FaixaViva";
import { GraficoLinha, GraficoRrg } from "@/components/painel/Graficos";
import { dia } from "@/lib/formatar";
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
const ROTULOS_QUADRANTE: Record<string, string> = {
  liderando: "liderando", perdendo_forca: "perdendo força",
  lanterna: "lanterna", melhorando: "melhorando",
};
const ROTULOS_CONTEXTO: Record<string, string> = {
  us10y: "Juro 10a", hy_oas: "HY OAS", ccc_oas: "CCC OAS", baa10y: "Spread Baa",
  brent: "Brent", wti: "WTI", gold: "Ouro", btc: "Bitcoin", eth: "Ethereum",
  spx: "S&P 500", vix: "VIX", dxy: "DXY", qqq: "QQQ", soxx: "SOXX", nvda: "NVDA",
};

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
  const fg = p.fear_greed;
  const br = p.breadth;
  const int = p.internos;
  const ca = p.cross_asset;
  const ctx = p.contexto;
  const corr = p.correlacao;
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/" />

      <FaixaViva />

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
          <strong>{num(p.termometro_v3?.valor, 1)}</strong>. Percentil de cada componente
          contra o próprio histórico na janela comum desde{" "}
          {dia(p.termometro_v2_detalhe?.janela_desde)}; 100 = o mais estressado da janela.
        </p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Componente (v2)</th><th>Percentil</th><th>Subscore (v3)</th><th>Valor</th></tr></thead>
            <tbody>
              {Object.entries(p.termometro_v2_detalhe?.componentes ?? {}).map(([id, v], i) => {
                const sub = Object.entries(p.termometro_v3?.subscores ?? {})[i];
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
        <GraficoLinha pontos={p.graficos.termometro_v2} rotulo="Termômetro v2 (2 anos)" />
        <GraficoLinha pontos={p.graficos.spx} rotulo="S&P 500 (2 anos)" />
      </section>

      <section>
        <h2>Placar de risco do dia</h2>
        <p>
          <strong>{p.painel?.classificacao}</strong> — {p.painel?.placar_piora} em piora,{" "}
          {p.painel?.placar_melhora} em melhora. {p.painel?.leitura}
        </p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Indicador</th><th>Valor</th><th>5 sessões</th><th>Status</th><th>Regra</th></tr></thead>
            <tbody>
              {(p.painel?.indicadores ?? []).map((i) => (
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

      {fg && (
        <section>
          <h2>Fear &amp; Greed (cálculo próprio) <Selo p={p} bloco="fear_greed" /></h2>
          <p>
            <strong>{num(fg.valor, 0)}/100 — {fg.rotulo}</strong> (média de{" "}
            {fg.n_componentes} componentes, {dia(fg.data)}). {fg.metodo}
          </p>
          <div className="tabela-rolagem">
            <table>
              <thead><tr><th>Componente</th><th>Nota (0–100)</th><th>Como lê</th></tr></thead>
              <tbody>
                {fg.componentes.map((c: any) => (
                  <tr key={c.nome}>
                    <td>{c.nome}</td>
                    <td>{num(c.valor, 1)}</td>
                    <td className="discreto">{c.nota}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <GraficoLinha pontos={p.graficos.fear_greed} rotulo="Fear & Greed (janela dos internos)" />
          <GraficoLinha pontos={p.graficos.put_call} rotulo="Put/Call total CBOE (2 anos)" />
        </section>
      )}

      {br && int && (
        <section>
          <h2>Breadth e internos do S&amp;P 500 <Selo p={p} bloco="breadth" /></h2>
          <p>
            Acima da MM50: <strong>{num(br.acima_mm50, 1)}%</strong> ({sinal(br.var_5s_mm50, 1)} pp
            em 5 sessões, n={br.n_mm50}) · acima da MM200:{" "}
            <strong>{num(br.acima_mm200, 1)}%</strong> ({sinal(br.var_5s_mm200, 1)} pp,
            n={br.n_mm200}) · acima da MM20: {num(int.mm20.atual, 1)}%. No dia:{" "}
            {int.avancos} altas × {int.recuos} baixas ({int.inalteradas} inalteradas);
            McClellan {num(int.mcclellan, 1)}; {int.novas_maximas} novas máximas de 52
            semanas × {int.novas_minimas} novas mínimas.
          </p>
          <p className="discreto">
            {br.fonte} {br.membership}. {br.aviso}{" "}
            <Link href="/painel/mapa/">Ver o mapa dos 502 constituintes →</Link>
          </p>
          <GraficoLinha pontos={p.graficos.breadth_mm50} rotulo="% acima da MM50" />
          <GraficoLinha pontos={p.graficos.breadth_mm200} rotulo="% acima da MM200" />
          <GraficoLinha pontos={p.graficos.mcclellan} rotulo="Oscilador de McClellan" />
          <dl className="resumo">
            <dt>Hindenburg Omen</dt>
            <dd>
              {int.hindenburg.disparado ? "disparado" : "não disparado"} —{" "}
              {int.hindenburg.condicoes.map((c: any) => `${c.rotulo}: ${c.ok ? "sim" : "não"} (${c.detalhe})`).join(" · ")}
            </dd>
            <dt>Zweig (EMA10 de altas)</dt>
            <dd>
              {num(br.zweig.ema10_pct_avancos, 3)} — {br.zweig.leitura}. Base: {br.zweig.base}
            </dd>
            {int.rsp_spy && (
              <>
                <dt>RSP/SPY (equal × cap weight)</dt>
                <dd>
                  {num(int.rsp_spy.razao, 3)} ({sinal(int.rsp_spy.var_21d_pct)}% em 21
                  sessões) — subindo = breadth melhorando por baixo do índice.
                </dd>
              </>
            )}
            {int.peso_tech && (
              <>
                <dt>Peso de tecnologia</dt>
                <dd>
                  {num(int.peso_tech.pct, 1)}% do valor de mercado do índice (US${" "}
                  {num(int.peso_tech.tech_usd_tri)} tri de US${" "}
                  {num(int.peso_tech.total_usd_tri)} tri; {int.peso_tech.n_com_cik}{" "}
                  papéis com valor de mercado — {int.peso_tech.fonte}).
                </dd>
              </>
            )}
          </dl>
        </section>
      )}

      {p.rrg && (() => {
        const rrg = p.rrg;
        const extras = p.rrg_extras;
        const cross = p.rrg_cross;
        return (
        <section>
          <h2>Rotação setorial (RRG) <Selo p={p} bloco="rrg" /></h2>
          <GraficoRrg itens={rrg.semanal} rotulo="RRG setorial semanal (SPDR × SPY)" />
          <div className="tabela-rolagem">
            <table>
              <thead><tr><th>Setor</th><th>RS-Ratio</th><th>RS-Momentum</th><th>Quadrante</th><th>Diário</th></tr></thead>
              <tbody>
                {rrg.semanal.map((s: any) => {
                  const d = (rrg.diario as any[]).find((x) => x.ticker === s.ticker);
                  return (
                    <tr key={s.ticker}>
                      <td>{s.nome} ({s.ticker})</td>
                      <td>{num(s.rs_ratio, 1)}</td>
                      <td>{num(s.rs_momentum, 1)}</td>
                      <td>{ROTULOS_QUADRANTE[s.quadrante] ?? s.quadrante}</td>
                      <td>{d ? `${num(d.rs_ratio, 1)} / ${num(d.rs_momentum, 1)}` : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {extras && cross && (
            <p className="discreto">
              Extras (semanal):{" "}
              {(extras.semanal as any[]).map((s) => `${s.nome} ${num(s.rs_ratio, 1)}/${num(s.rs_momentum, 1)} (${ROTULOS_QUADRANTE[s.quadrante] ?? s.quadrante})`).join(" · ")}
              {" · "}Cross-asset:{" "}
              {(cross.semanal as any[]).map((s) => `${s.nome} ${num(s.rs_ratio, 1)}/${num(s.rs_momentum, 1)} (${ROTULOS_QUADRANTE[s.quadrante] ?? s.quadrante})`).join(" · ")}
            </p>
          )}
        </section>
        );
      })()}

      {ca && (
        <section>
          <h2>Cross-asset e contexto <Selo p={p} bloco="cross_asset" /></h2>
          <p>
            Cobre {num(ca.cobre.valor, 3)} ({sinal(ca.cobre.var_5s_pct)}% em 5 sessões) ·
            ouro {num(ca.ouro.valor, 1)} · razão ouro/cobre{" "}
            <strong>{num(ca.razao_ouro_cobre.valor, 0)}</strong> (percentil{" "}
            {num(ca.razao_ouro_cobre.percentil, 1)}). {ca.leitura}
          </p>
          <div className="tabela-rolagem">
            <table>
              <thead><tr><th>Ativo</th><th>Momentum 12−1m</th></tr></thead>
              <tbody>
                {ca.momentum.map((m: any) => (
                  <tr key={m.ativo}>
                    <td>{m.ativo}</td>
                    <td>{sinal(m.retorno_12_1m_pct, 1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {ctx && (
            <div className="tabela-rolagem">
              <table>
                <thead><tr><th>Contexto</th><th>Valor</th><th>Dado de</th><th>Percentil</th></tr></thead>
                <tbody>
                  {Object.entries(ctx).map(([k, v]: [string, any]) => (
                    <tr key={k}>
                      <td>{ROTULOS_CONTEXTO[k] ?? k}</td>
                      <td>{num(v.valor, v.valor !== null && Math.abs(v.valor) < 10 ? 3 : 2)}</td>
                      <td>{v.data ? dia(v.data) : "—"}</td>
                      <td>{v.percentil !== null ? num(v.percentil, 1) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {corr && (
            <p>
              Correlação implícita (CBOE): 1m {num(corr.cor1m.valor)} · 3m{" "}
              {num(corr.cor3m.valor)} · 6m {num(corr.cor6m.valor)} · 1a{" "}
              {num(corr.cor1y.valor)}. Realizadas 60d: SPX×TLT{" "}
              {num(corr.realizadas.spx_tlt)} · SPX×DXY {num(corr.realizadas.spx_dxy)} ·
              SPX×ouro {num(corr.realizadas.spx_gold)} · SPX×BTC{" "}
              {num(corr.realizadas.spx_btc)}. {corr.realizadas.leitura ?? corr.leitura}
            </p>
          )}
        </section>
      )}

      {(p.cot || p.cot_nq) && (
        <section>
          <h2>Posicionamento (COT/CFTC)</h2>
          {p.cot && (
            <div className="tabela-rolagem">
              <table>
                <thead><tr><th>Contrato (S&P 500)</th><th>Líquido não-comercial</th><th>Open interest</th><th>Data</th></tr></thead>
                <tbody>
                  {p.cot.map((c: any) => (
                    <tr key={c.mercado}>
                      <td>{c.mercado.replace(" - CHICAGO MERCANTILE EXCHANGE", "")}</td>
                      <td>{num(c.liquido_nao_comercial, 0)}</td>
                      <td>{num(c.open_interest, 0)}</td>
                      <td>{dia(c.data)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {p.cot_nq && (
            <>
              <p>
                Nasdaq-100 (TFF, {dia(p.cot_nq.data)}): todos ex-dealers somam US${" "}
                {num(p.cot_nq.ex_dealers_usd_bi, 1)} bi. {p.cot_nq.leitura}
              </p>
              <div className="tabela-rolagem">
                <table>
                  <thead><tr><th>Categoria</th><th>Contratos líquidos</th><th>US$ bi</th></tr></thead>
                  <tbody>
                    {p.cot_nq.linhas.map((l: any) => (
                      <tr key={l.categoria}>
                        <td>{l.categoria}</td>
                        <td>{num(l.liquido_contratos, 0)}</td>
                        <td>{num(l.liquido_usd_bi, 1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="discreto">{p.cot_nq.fonte}</p>
            </>
          )}
        </section>
      )}

      {(p.liqn || p.ici) && (
        <section>
          <h2>Fatores (LIQN) e fluxos (ICI) <Selo p={p} bloco="liqn" /></h2>
          {p.liqn ? (
            <dl className="resumo">
              <dt>Regime LIQN</dt><dd>{p.liqn.regime ?? "—"}</dd>
              <dt>Probabilidade de recessão (modelo)</dt>
              <dd>{num(p.liqn.recessao_pct, 1)}% (sessão {p.liqn.trading_date ? dia(p.liqn.trading_date) : "—"})</dd>
              {p.liqn.rotacao && (<><dt>Rotação de fatores</dt><dd>{p.liqn.rotacao}</dd></>)}
              <dt>Fonte</dt><dd>{p.liqn.fonte}</dd>
            </dl>
          ) : (
            <p className="sem-dado-texto">LIQN sem dado nesta rodada (o selo mostra a idade do último).</p>
          )}
          {p.ici && (
            <p>
              <Selo p={p} bloco="ici" /> {p.ici.fonte_detalhe}
              {p.ici.manual && (
                <>
                  {" "}Semana de {dia(p.ici.manual.data)}: saldo US${" "}
                  {num(p.ici.manual.fluxos.saldo, 0)} mi (entradas{" "}
                  {num(p.ici.manual.fluxos.entradas_total, 0)} × saídas{" "}
                  {num(p.ici.manual.fluxos.saidas_total, 0)}).
                </>
              )}
            </p>
          )}
        </section>
      )}

      {p.cripto && (
        <section>
          <h2>Cripto</h2>
          <p>
            Fear &amp; Greed cripto: <strong>{num(p.cripto.fear_greed, 0)}</strong> (
            {p.cripto.fear_greed_rotulo}, {dia(p.cripto.fear_greed_data)}) · dominância do
            BTC {num(p.cripto.dominancia_btc_pct, 1)}% · market cap total US${" "}
            {num(p.cripto.market_cap_total_tri)} tri. Fonte: {p.cripto.fonte}.
          </p>
        </section>
      )}

      <section>
        <h2>Boletim factual e calendário</h2>
        <ul>
          {(p.boletim?.itens ?? []).map((item, i) => (
            <li key={i}>{item}</li>
          ))}
        </ul>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Data</th><th>Evento</th><th>Tipo</th></tr></thead>
            <tbody>
              {(p.calendario ?? []).map((e) => (
                <tr key={`${e.data}-${e.evento}`}>
                  <td>{dia(e.data)}</td>
                  <td>{e.evento}</td>
                  <td>{e.tipo}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="discreto">
          FOMC: agenda oficial do Federal Reserve. Demais divulgações: janela esperada
          pela cadência da fonte (a data exata é a da agenda do órgão).
        </p>
      </section>

      <section>
        <h2>De onde vem o stress</h2>
        <p>{p.atribuicao?.veredito}</p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Fonte</th><th>Score (0–100)</th></tr></thead>
            <tbody>
              {(p.atribuicao?.fontes ?? []).map((fonte) => (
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
              {(p.niveis ?? []).map((n) => (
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
          Cada bloco com a data do dado que o alimenta, a fonte e o atraso esperado.
          Passe o cursor sobre o selo para o detalhe.
        </p>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Bloco</th><th>Estado</th><th>Dado de</th><th>Atraso</th><th>Fonte</th></tr></thead>
            <tbody>
              {p.frescor.map((b) => (
                <tr key={b.id}>
                  <td>{b.bloco}</td>
                  <td><Selo p={p} bloco={b.id} /></td>
                  <td>{b.data ? dia(b.data) : "—"}</td>
                  <td>{b.lag_real_dias === null ? "—" : `${b.lag_real_dias} dias úteis`}</td>
                  <td className="discreto">{b.fonte} · esperado: {b.lag_esperado}</td>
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
