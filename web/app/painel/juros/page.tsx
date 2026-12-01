import CabecalhoPainel, { RodapePainel, Selo, SemRodada } from "@/components/painel/CabecalhoPainel";
import { dia } from "@/lib/formatar";
import { lerPainel, num, sinal } from "@/lib/painel";

export const metadata = { title: "Juros & Macro · Painel de Mercado" };

export default function JurosMacro() {
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const cme = p.fed_probs.cme;
  const pp = p.macro.premio_prazo;
  const infl = p.inflacao;
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/juros/" />

      <section>
        <h2>Curva de juros (EUA) <Selo p={p} bloco="juros_curva" /></h2>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Prazo</th><th>Juro</th><th>Dado de</th></tr></thead>
            <tbody>
              {(p.curva_juros?.pontos ?? []).map((pt: any) => (
                <tr key={pt.tenor}><td>{pt.tenor}</td><td>{num(pt.valor, 3)}%</td><td>{dia(pt.data)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          10a−2a: <strong>{num(p.curva_juros?.spread_10y_2y?.valor, 3)} pp</strong>{" "}
          ({sinal(p.curva_juros?.spread_10y_2y?.var_5s, 3)} em 5 sessões) · 10a−3m:{" "}
          <strong>{num(p.curva_juros?.spread_10y_3m?.valor, 3)} pp</strong>.{" "}
          {p.curva_juros?.leitura}
        </p>
      </section>

      <section>
        <h2>Prêmio de prazo (10 anos, Kim-Wright) <Selo p={p} bloco="premio_prazo" /></h2>
        {pp ? (
          <p>
            <strong>{num(pp.valor, 4)}%</strong> em {dia(pp.data)} — percentil{" "}
            {num(pp.percentil, 1)} desde 1990; {sinal(pp.var_5s_pp, 3)} pp em 5 sessões,{" "}
            {sinal(pp.var_1m_pp, 2)} pp em ~1 mês; pico de 2026: {num(pp.pico_2026?.valor, 4)}%{" "}
            em {dia(pp.pico_2026?.data)}. Publicação semanal do Fed, com atraso estrutural
            de ~1 semana.
          </p>
        ) : (
          <p className="sem-dado-texto">Prêmio de prazo sem dado nesta rodada (FRED indisponível).</p>
        )}
      </section>

      <section>
        <h2>FedWatch (derivado dos futuros ZQ) <Selo p={p} bloco="fed_probs" /></h2>
        {cme ? (
          <>
            <p>
              Reunião de {dia(cme.reuniao_data)} · faixa atual {cme.faixa_atual_bps} bp ·
              fed funds efetivo {num(cme.fed_funds_efetivo)}%. Método de Kuttner: taxa
              pré {num(cme.taxa_pre, 3)}% ({cme.contrato_anterior}), taxa do mês{" "}
              {num(cme.taxa_mes, 3)}% ({cme.contrato_mes}), taxa pós{" "}
              {num(cme.taxa_pos, 3)}%.
            </p>
            <div className="tabela-rolagem">
              <table>
                <thead><tr><th>Cenário</th><th>Probabilidade</th></tr></thead>
                <tbody>
                  {cme.p_alta_50 !== null && <tr><td>Alta de 50 bp</td><td>{num(cme.p_alta_50, 1)}%</td></tr>}
                  {cme.p_alta_25 !== null && <tr><td>Alta de 25 bp</td><td>{num(cme.p_alta_25, 1)}%</td></tr>}
                  {cme.p_sem_mudanca !== null && <tr><td>Sem mudança</td><td>{num(cme.p_sem_mudanca, 1)}%</td></tr>}
                  {cme.p_corte_25 !== null && <tr><td>Corte de 25 bp</td><td>{num(cme.p_corte_25, 1)}%</td></tr>}
                  {cme.p_corte_50 !== null && <tr><td>Corte de 50 bp</td><td>{num(cme.p_corte_50, 1)}%</td></tr>}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p className="sem-dado-texto">Sem strip ZQ completo nesta rodada (o Kuttner precisa do contrato do mês anterior).</p>
        )}
        <p className="discreto">
          Taxa terminal precificada: {num(p.juros.taxa_terminal_precificada, 3)}% em{" "}
          {p.juros.taxa_terminal_vencimento}. Kalshi e Polymarket: fora por ora (retomada pendente de decisão).
        </p>
      </section>

      <section>
        <h2>Funding e condições financeiras <Selo p={p} bloco="funding" /></h2>
        <dl className="resumo">
          <dt>Fed funds efetivo</dt><dd>{num(p.funding.effr?.valor)}% ({dia(p.funding.effr?.data)})</dd>
          <dt>SOFR</dt><dd>{num(p.funding.sofr?.valor)}% ({dia(p.funding.sofr?.data)})</dd>
          <dt>IORB</dt><dd>{num(p.funding.iorb?.valor)}% ({dia(p.funding.iorb?.data)})</dd>
          <dt>NFCI (Chicago Fed)</dt>
          <dd>{num(p.macro.nfci?.valor, 3)} ({dia(p.macro.nfci?.data)}, percentil {num(p.macro.nfci?.percentil, 1)})</dd>
        </dl>
      </section>

      <section>
        <h2>Inflação e juros reais <Selo p={p} bloco="inflacao" /></h2>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Série</th><th>12 meses</th><th>Mês</th><th>3m anualizado</th><th>6m anualizado</th><th>Dado de</th></tr></thead>
            <tbody>
              {[["CPI", infl.cpi], ["CPI núcleo", infl.cpi_nucleo], ["PCE", infl.pce],
                ["PCE núcleo", infl.pce_nucleo], ["PPI", infl.ppi]]
                .filter(([, s]: any) => s)
                .map(([nome, s]: any) => (
                <tr key={nome}>
                  <td>{nome}</td>
                  <td>{num(s.yoy)}%{s.yoy_estimado ? " (estimado)" : ""}</td>
                  <td>{sinal(s.mom)}%</td>
                  <td>{num(s.anual_3m)}%</td>
                  <td>{num(s.anual_6m)}%</td>
                  <td>{dia(s.data)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="discreto">
          “Estimado”: a base de 12 meses atrás não existe no FRED (shutdown do BLS); o
          painel estima a base por interpolação geométrica e marca. Último 12 meses
          oficial do CPI: {num(infl.ultimo_yoy_oficial?.yoy)}% em {dia(infl.ultimo_yoy_oficial?.data)}.
        </p>
        <dl className="resumo">
          <dt>Breakeven 10a</dt><dd>{num(p.macro.breakeven_10y?.valor)}% (percentil {num(p.macro.breakeven_10y?.percentil, 1)})</dd>
          <dt>Breakeven 5a5a</dt><dd>{num(p.macro.breakeven_5y5y?.valor)}% (percentil {num(p.macro.breakeven_5y5y?.percentil, 1)})</dd>
          <dt>Juro real 10a (TIPS)</dt><dd>{num(p.macro.yield_real_10y?.valor)}% (percentil {num(p.macro.yield_real_10y?.percentil, 1)})</dd>
        </dl>
      </section>

      {infl.decomposicao && (
        <section>
          <h2>Decomposição do CPI <Selo p={p} bloco="expectativas" /></h2>
          <p className="discreto">
            Contribuição = peso × variação 12m. Pesos: {infl.decomposicao.pesos_fonte}.
            “Estimado”: base de 12m atrás ausente no FRED (shutdown do BLS) — interpolada
            geometricamente e marcada.
          </p>
          <div className="tabela-rolagem">
            <table>
              <thead><tr><th>Componente</th><th>Peso</th><th>12m</th><th>Mês</th><th>Contribuição</th></tr></thead>
              <tbody>
                {infl.decomposicao.componentes.map((c: any) => (
                  <tr key={c.id}>
                    <td>{c.sub ? "↳ " : ""}{c.nome}</td>
                    <td>{num(c.peso)}%</td>
                    <td>{c.yoy !== null ? `${num(c.yoy)}%${c.yoy_estimado ? " (est.)" : ""}` : "—"}</td>
                    <td>{c.mom !== null ? `${sinal(c.mom)}%` : "—"}</td>
                    <td>{num(c.contribuicao)} pp</td>
                  </tr>
                ))}
                {infl.decomposicao.recortes.map((c: any) => (
                  <tr key={c.id}>
                    <td className="discreto">recorte: {c.nome}</td>
                    <td>{num(c.peso)}%</td>
                    <td>{num(c.yoy)}%{c.yoy_estimado ? " (est.)" : ""}</td>
                    <td>{sinal(c.mom)}%</td>
                    <td>{num(c.contribuicao)} pp</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {infl.subjacente && (
            <p>
              Subjacente (Cleveland Fed): CPI mediano {num(infl.subjacente.mediana.mom)}% no
              mês, {num(infl.subjacente.mediana.media6m_anualizada)}% em 6m anualizado ·
              média aparada 16%: {num(infl.subjacente.media_aparada.mom)}% no mês,{" "}
              {num(infl.subjacente.media_aparada.media6m_anualizada)}% em 6m anualizado (
              {dia(infl.subjacente.mediana.data)}).
            </p>
          )}
          {p.macro2.breakeven_decomp && (
            <dl className="resumo">
              <dt>BE 5a × esperado (Cleveland)</dt>
              <dd>
                {num(p.macro2.breakeven_decomp.p5.be)}% ×{" "}
                {num(p.macro2.breakeven_decomp.p5.esperado)}% → prêmio{" "}
                {sinal(p.macro2.breakeven_decomp.p5.premio)} pp
              </dd>
              <dt>BE 10a × esperado</dt>
              <dd>
                {num(p.macro2.breakeven_decomp.p10.be)}% ×{" "}
                {num(p.macro2.breakeven_decomp.p10.esperado)}% → prêmio{" "}
                {sinal(p.macro2.breakeven_decomp.p10.premio)} pp
              </dd>
              <dt>Desinflação esperada (1a)</dt>
              <dd>
                CPI 12m {num(p.macro2.breakeven_decomp.um_ano.cpi_realizado)}% → esperado{" "}
                {num(p.macro2.breakeven_decomp.um_ano.esperado)}% (
                {sinal(p.macro2.breakeven_decomp.um_ano.desinflacao_esperada)} pp)
              </dd>
            </dl>
          )}
          {infl.realizado_precificado && (
            <div className="tabela-rolagem">
              <table>
                <thead><tr><th>Realizado × precificado</th><th>Realizado</th><th>Breakeven</th><th>Gap</th></tr></thead>
                <tbody>
                  {infl.realizado_precificado.linhas.map((l: any) => (
                    <tr key={l.rotulo}>
                      <td>{l.rotulo}</td>
                      <td>{num(l.realizado)}%</td>
                      <td>{l.be_rotulo} {num(l.precificado)}%</td>
                      <td>{sinal(l.gap)} pp</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {infl.divergencia_cpi_be && (
            <p>
              Divergência CPI × BE10a: em {num(infl.divergencia_cpi_be.pct_divergente, 0)}%
              dos {infl.divergencia_cpi_be.n_meses} meses o gap passou de 1 pp; hoje o gap
              é {sinal(infl.divergencia_cpi_be.atual?.gap)} pp (CPI 12m de{" "}
              {dia(infl.divergencia_cpi_be.atual?.data)}:{" "}
              {num(infl.divergencia_cpi_be.atual?.cpi)}% × BE10a de{" "}
              {dia(infl.divergencia_cpi_be.atual?.be_data)}:{" "}
              {num(infl.divergencia_cpi_be.atual?.be)}% — o mesmo BE da tabela
              acima). Episódio atual (médias mensais do BE):{" "}
              {infl.divergencia_cpi_be.episodios.length
                ? `desde ${dia(infl.divergencia_cpi_be.episodios[infl.divergencia_cpi_be.episodios.length - 1].inicio)} — ${infl.divergencia_cpi_be.episodios[infl.divergencia_cpi_be.episodios.length - 1].resolucao}`
                : "nenhum episódio aberto"}
              .
            </p>
          )}
        </section>
      )}

      <section>
        <h2>Trabalho <Selo p={p} bloco="claims" /></h2>
        <dl className="resumo">
          <dt>Claims iniciais</dt>
          <dd>{num(p.trabalho.claims_iniciais?.valor, 0)} (semana de {dia(p.trabalho.claims_iniciais?.data)})</dd>
          <dt>Claims continuados</dt>
          <dd>{num(p.trabalho.claims_continuados?.valor, 0)} ({dia(p.trabalho.claims_continuados?.data)})</dd>
          <dt>Payroll</dt>
          <dd>
            {sinal(p.trabalho.payrolls?.var_mes_mil, 0)} mil no mês ·{" "}
            {sinal(p.trabalho.payrolls?.var_12m_mil, 0)} mil em 12 meses ({dia(p.trabalho.payrolls?.data)})
          </dd>
          <dt>Desemprego</dt>
          <dd>{num(p.trabalho.desemprego?.valor, 1)}% · amplo (U6) {num(p.trabalho.u6?.valor, 1)}%</dd>
          <dt>Regra de Sahm</dt>
          <dd>{num(p.trabalho.sahm?.valor)} pp ({dia(p.trabalho.sahm?.data)})</dd>
        </dl>
        {p.macro2.trabalho && (
          <dl className="resumo">
            <dt>Vagas abertas (JOLTS)</dt>
            <dd>
              {num(p.macro2.trabalho.jolts.valor_mil, 0)} mil (
              {sinal(p.macro2.trabalho.jolts.var_12m_mil, 0)} mil em 12m,{" "}
              {dia(p.macro2.trabalho.jolts.data)})
            </dd>
            <dt>Quits (demissões voluntárias)</dt>
            <dd>
              {num(p.macro2.trabalho.quits.valor, 1)}% (mediana histórica{" "}
              {num(p.macro2.trabalho.quits.mediana, 1)}%)
            </dd>
            <dt>Claims (média 4s)</dt>
            <dd>{num(p.macro2.trabalho.claims.media_4s, 0)}</dd>
          </dl>
        )}
        {p.v8.trabalho_amplo && <p>{p.v8.trabalho_amplo.leitura}</p>}
      </section>

      <section>
        <h2>Consumo e habitação <Selo p={p} bloco="consumo" /></h2>
        {p.macro2.consumo && (
          <dl className="resumo">
            <dt>Varejo nominal</dt>
            <dd>
              US$ {num(p.macro2.consumo.varejo.valor_usd_mi, 0)} mi · {sinal(p.macro2.consumo.varejo.mom_pct)}%
              no mês · {num(p.macro2.consumo.varejo.yoy_pct)}% em 12m (
              {num(p.macro2.consumo.varejo.yoy_real_pct)}% real, {dia(p.macro2.consumo.varejo.data)})
            </dd>
            <dt>Confiança Michigan</dt>
            <dd>
              {num(p.macro2.consumo.michigan.valor, 1)} (percentil{" "}
              {num(p.macro2.consumo.michigan.percentil, 1)}; mediana histórica{" "}
              {num(p.macro2.consumo.michigan.mediana, 1)})
            </dd>
          </dl>
        )}
        {p.macro2.consumo?.leitura && <p>{p.macro2.consumo.leitura}</p>}
        {p.macro2.habitacao && (
          <dl className="resumo">
            <dt>Housing starts</dt>
            <dd>
              {num(p.macro2.habitacao.starts.valor_mil, 0)} mil (
              {sinal(p.macro2.habitacao.starts.yoy_pct, 1)}% em 12m; mediana{" "}
              {num(p.macro2.habitacao.starts.mediana_mil, 0)} mil)
            </dd>
            <dt>Alvarás (permits)</dt>
            <dd>
              {num(p.macro2.habitacao.permits.valor_mil, 0)} mil (
              {sinal(p.macro2.habitacao.permits.yoy_pct, 1)}% em 12m)
            </dd>
            <dt>Hipoteca 30a</dt>
            <dd>{num(p.macro2.habitacao.mortgage.valor)}% ({dia(p.macro2.habitacao.mortgage.data)})</dd>
          </dl>
        )}
      </section>

      <section>
        <h2>Liquidez, fiscal e crédito bancário <Selo p={p} bloco="liquidez" /></h2>
        {p.macro2.liquidez && (
          <p>
            Liquidez líquida (balanço − TGA − ON RRP):{" "}
            <strong>US$ {num(p.macro2.liquidez.liquida_usd_mi / 1000, 0)} bi</strong> em{" "}
            {dia(p.macro2.liquidez.data)} ({sinal(p.macro2.liquidez.var_3m_usd_mi / 1000, 0)}{" "}
            bi em 3m; {sinal(p.macro2.liquidez.var_12m_usd_mi / 1000, 0)} bi em 12m).
            Balanço US$ {num(p.macro2.liquidez.balanco_fed_usd_mi / 1000, 0)} bi · TGA US${" "}
            {num(p.macro2.liquidez.tga_usd_mi / 1000, 0)} bi · ON RRP US${" "}
            {num(p.macro2.liquidez.rrp_usd_bi, 1)} bi · reservas US${" "}
            {num(p.macro2.liquidez.reservas_usd_mi / 1000, 0)} bi.
          </p>
        )}
        {p.v8.fiscal && <p>{p.v8.fiscal.leitura} (dívida de {dia(p.v8.fiscal.divida_data)}).</p>}
        {p.v8.credito_bancario && (
          <p>
            {p.v8.credito_bancario.leitura} Inadimplência{" "}
            {num(p.v8.credito_bancario.inadimplencia?.valor)}% · empréstimos bancários US${" "}
            {num(p.v8.credito_bancario.emprestimos_usd_bi, 0)} bi (
            {dia(p.v8.credito_bancario.emprestimos_data)}).
          </p>
        )}
        <dl className="resumo">
          <dt>M2</dt>
          <dd>
            US$ {num(p.v8.m2?.valor, 0)} bi ({sinal(p.v8.m2?.yoy_pct)}% em 12m, percentil{" "}
            {num(p.v8.m2?.percentil, 1)})
          </dd>
          <dt>Case-Shiller (nacional)</dt>
          <dd>
            {num(p.v8.case_shiller?.valor, 1)} ({sinal(p.v8.case_shiller?.yoy_pct)}% em 12m,{" "}
            {dia(p.v8.case_shiller?.data)})
          </dd>
          <dt>WTI</dt>
          <dd>US$ {num(p.v8.wti?.valor, 1)} (percentil {num(p.v8.wti?.percentil, 1)})</dd>
        </dl>
      </section>

      {p.recessao && (
        <section>
          <h2>Recessão — modelos clássicos <Selo p={p} bloco="gdpnow" /></h2>
          <p>{p.recessao.leitura}</p>
          <dl className="resumo">
            <dt>Sahm</dt>
            <dd>
              {num(p.recessao.sahm?.valor)} pp (média 3m {num(p.recessao.sahm?.media_3m)}% ×
              mínima 12m {num(p.recessao.sahm?.minima_12m)}%; gatilho 0,50) —{" "}
              {p.recessao.sahm?.sinaliza ? "SINALIZA" : "não sinaliza"}
            </dd>
            <dt>Curva 3m–10a</dt>
            <dd>{num(p.recessao.curva_3m10y?.valor, 3)} pp ({dia(p.recessao.curva_3m10y?.data)})</dd>
            <dt>GDPNow (Atlanta Fed)</dt>
            <dd>
              {num(p.recessao.gdpnow?.valor, 1)}% ({p.recessao.gdpnow?.trimestre}; lido em{" "}
              {dia(p.recessao.gdpnow?.lido_em)})
            </dd>
            <dt>Produção industrial</dt>
            <dd>{num(p.recessao.indpro?.valor, 1)} ({sinal(p.recessao.indpro?.var_3m_pct)}% em 3m)</dd>
            <dt>Sinais clássicos</dt>
            <dd>{p.recessao.sinais_classicos} de 5</dd>
          </dl>
        </section>
      )}

      {p.recessao_profunda && (
        <section>
          <h2>Recessão — placar profundo (27 indicadores) <Selo p={p} bloco="recessao_profunda" /></h2>
          <p>
            <strong>
              {p.recessao_profunda.sinais_total} de {p.recessao_profunda.total_indicadores} sinalizam
              recessão.
            </strong>
          </p>
          {p.recessao_profunda.camadas.map((camada: any) => (
            <div key={camada.id}>
              <h3>
                {camada.nome} — {camada.sinalizam}/{camada.total}
              </h3>
              <div className="tabela-rolagem">
                <table>
                  <thead><tr><th>Indicador</th><th>Valor</th><th>Regra de sinalização</th><th>Sinaliza?</th></tr></thead>
                  <tbody>
                    {camada.indicadores.map((ind: any) => (
                      <tr key={ind.id}>
                        <td>{ind.nome}</td>
                        <td>
                          {ind.valor !== null ? `${num(ind.valor, ind.dec ?? 2)}${ind.unidade ?? ""}` : "—"}
                          {ind.detalhe ? <span className="discreto"> · {ind.detalhe}</span> : null}
                        </td>
                        <td className="discreto">{ind.regra}</td>
                        <td>{ind.sinaliza ? <span className="status-piora">sim</span> : "não"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
          <p>{p.recessao_profunda.veredito}</p>
          <p className="discreto">
            Probabilidade NY Fed nas recessões passadas (12m antes → no início):{" "}
            {p.recessao_profunda.probabilidades.historico_nyfed.map(
              (h: any) => `${h.rotulo}: ${num(h.prob_12m_antes, 1)}% → ${num(h.prob_no_inicio, 1)}%`,
            ).join(" · ")}
            . {p.recessao_profunda.probabilidades.leitura}
          </p>
          <h3>Como estavam os indicadores no início de cada recessão</h3>
          <div className="tabela-rolagem">
            <table>
              <thead>
                <tr>
                  <th>Indicador</th><th>Hoje</th>
                  {p.recessao_profunda.episodios.colunas.map((c: string) => <th key={c}>{c}</th>)}
                </tr>
              </thead>
              <tbody>
                {p.recessao_profunda.episodios.linhas.map((l: any) => (
                  <tr key={l.id}>
                    <td>{l.nome}</td>
                    <td>{l.atual !== null ? `${num(l.atual, l.dec)}${l.unidade ?? ""}` : "—"}</td>
                    {l.valores.map((v: number | null, i: number) => (
                      <td key={i}>{v !== null ? `${num(v, l.dec)}${l.unidade ?? ""}` : "n/d"}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="discreto">{p.recessao_profunda.episodios.nota}</p>
        </section>
      )}

      <RodapePainel p={p} />
    </main>
  );
}
