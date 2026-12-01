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
              {p.curva_juros.pontos.map((pt: any) => (
                <tr key={pt.tenor}><td>{pt.tenor}</td><td>{num(pt.valor, 3)}%</td><td>{dia(pt.data)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          10a−2a: <strong>{num(p.curva_juros.spread_10y_2y.valor, 3)} pp</strong>{" "}
          ({sinal(p.curva_juros.spread_10y_2y.var_5s, 3)} em 5 sessões) · 10a−3m:{" "}
          <strong>{num(p.curva_juros.spread_10y_3m.valor, 3)} pp</strong>.{" "}
          {p.curva_juros.leitura}
        </p>
      </section>

      <section>
        <h2>Prêmio de prazo (10 anos, Kim-Wright) <Selo p={p} bloco="premio_prazo" /></h2>
        <p>
          <strong>{num(pp.valor, 4)}%</strong> em {dia(pp.data)} — percentil{" "}
          {num(pp.percentil, 1)} desde 1990; {sinal(pp.var_5s_pp, 3)} pp em 5 sessões,{" "}
          {sinal(pp.var_1m_pp, 2)} pp em ~1 mês; pico de 2026: {num(pp.pico_2026.valor, 4)}%{" "}
          em {dia(pp.pico_2026.data)}. Publicação semanal do Fed, com atraso estrutural
          de ~1 semana.
        </p>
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
          {p.juros.taxa_terminal_vencimento}. Kalshi e Polymarket entram na Fase 2.
        </p>
      </section>

      <section>
        <h2>Funding e condições financeiras <Selo p={p} bloco="funding" /></h2>
        <dl className="resumo">
          <dt>Fed funds efetivo</dt><dd>{num(p.funding.effr.valor)}% ({dia(p.funding.effr.data)})</dd>
          <dt>SOFR</dt><dd>{num(p.funding.sofr.valor)}% ({dia(p.funding.sofr.data)})</dd>
          <dt>IORB</dt><dd>{num(p.funding.iorb.valor)}% ({dia(p.funding.iorb.data)})</dd>
          <dt>NFCI (Chicago Fed)</dt>
          <dd>{num(p.macro.nfci.valor, 3)} ({dia(p.macro.nfci.data)}, percentil {num(p.macro.nfci.percentil, 1)})</dd>
        </dl>
      </section>

      <section>
        <h2>Inflação e juros reais <Selo p={p} bloco="inflacao" /></h2>
        <div className="tabela-rolagem">
          <table>
            <thead><tr><th>Série</th><th>12 meses</th><th>Mês</th><th>3m anualizado</th><th>6m anualizado</th><th>Dado de</th></tr></thead>
            <tbody>
              {[["CPI", infl.cpi], ["CPI núcleo", infl.cpi_nucleo], ["PCE", infl.pce],
                ["PCE núcleo", infl.pce_nucleo], ["PPI", infl.ppi]].map(([nome, s]: any) => (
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
          oficial do CPI: {num(infl.ultimo_yoy_oficial.yoy)}% em {dia(infl.ultimo_yoy_oficial.data)}.
        </p>
        <dl className="resumo">
          <dt>Breakeven 10a</dt><dd>{num(p.macro.breakeven_10y.valor)}% (percentil {num(p.macro.breakeven_10y.percentil, 1)})</dd>
          <dt>Breakeven 5a5a</dt><dd>{num(p.macro.breakeven_5y5y.valor)}% (percentil {num(p.macro.breakeven_5y5y.percentil, 1)})</dd>
          <dt>Juro real 10a (TIPS)</dt><dd>{num(p.macro.yield_real_10y.valor)}% (percentil {num(p.macro.yield_real_10y.percentil, 1)})</dd>
        </dl>
      </section>

      <section>
        <h2>Trabalho <Selo p={p} bloco="claims" /></h2>
        <dl className="resumo">
          <dt>Claims iniciais</dt>
          <dd>{num(p.trabalho.claims_iniciais.valor, 0)} (semana de {dia(p.trabalho.claims_iniciais.data)})</dd>
          <dt>Claims continuados</dt>
          <dd>{num(p.trabalho.claims_continuados.valor, 0)} ({dia(p.trabalho.claims_continuados.data)})</dd>
          <dt>Payroll</dt>
          <dd>
            {sinal(p.trabalho.payrolls.var_mes_mil, 0)} mil no mês ·{" "}
            {sinal(p.trabalho.payrolls.var_12m_mil, 0)} mil em 12 meses ({dia(p.trabalho.payrolls.data)})
          </dd>
          <dt>Desemprego</dt>
          <dd>{num(p.trabalho.desemprego.valor, 1)}% · amplo (U6) {num(p.trabalho.u6.valor, 1)}%</dd>
          <dt>Regra de Sahm</dt>
          <dd>{num(p.trabalho.sahm.valor)} pp ({dia(p.trabalho.sahm.data)})</dd>
        </dl>
      </section>

      <RodapePainel p={p} />
    </main>
  );
}
