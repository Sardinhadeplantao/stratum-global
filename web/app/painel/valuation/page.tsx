import CabecalhoPainel, { RodapePainel, Selo, SemRodada } from "@/components/painel/CabecalhoPainel";
import { dia, linhaMinigrafico } from "@/lib/formatar";
import { lerPainel, num, sinal } from "@/lib/painel";

export const metadata = { title: "Valuation · Painel de Mercado" };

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

export default function Valuation() {
  const p = lerPainel();
  if (!p) return <SemRodada />;
  const v = p.valuacao;
  const v2 = p.valuacao2;
  if (!v || !v2) {
    return (
      <main className="pagina">
        <CabecalhoPainel p={p} aba="/painel/valuation/" />
        <p className="sem-dado-texto">Valuation sem dado nesta rodada (registro Shiller indisponível).</p>
        <RodapePainel p={p} />
      </main>
    );
  }
  const d = v2.decomposicao;
  const b = v2.sp_bandas;
  return (
    <main className="pagina">
      <CabecalhoPainel p={p} aba="/painel/valuation/" />

      <section>
        <h2>S&P 500 — cálculo próprio (Shiller) <Selo p={p} bloco="valuacao" /></h2>
        {v.fonte_status?.preservado && (
          <p className="aviso-atraso" role="alert">
            {v.fonte_status.aviso} Os valores abaixo são os últimos bons
            calculados (preço de {dia(v.fonte_status.preco_data)}), não um
            cálculo de hoje.
          </p>
        )}
        <dl className="resumo">
          <dt>P/E (12 meses)</dt>
          <dd>{num(v.pe.valor, 4)} (percentil {num(v.pe.percentil, 1)})</dd>
          <dt>CAPE (Shiller)</dt>
          <dd>{num(v.cape.valor, 4)} (percentil {num(v.cape.percentil, 1)})</dd>
          <dt>Dividend yield</dt>
          <dd>{num(v.dividend_yield.valor, 4)}% (percentil {num(v.dividend_yield.percentil, 1)})</dd>
          <dt>Lucro por ação (TTM)</dt>
          <dd>US$ {num(v.earnings_ttm.valor, 4)} — mês {v.fonte_status.lucro_mes} (percentil {num(v.earnings_ttm.percentil, 1)})</dd>
          <dt>P/S</dt>
          <dd>{num(v.fonte_status.ps_valor)} — congelado em {dia(v.fonte_status.ps_data)} <Selo p={p} bloco="valuacao_ps" /></dd>
          <dt>Prêmio de risco (ERP)</dt>
          <dd>
            {v.erp ? (
              <>
                earnings yield {num(v.erp.ey_ttm_pct)}% − juro real {num(v.erp.juro_real_10y)}% ={" "}
                {sinal(v.erp.erp_ttm_pp)} pp; pelo CAPE: {sinal(v.erp.erp_cape_pp)} pp
              </>
            ) : "— (juro real indisponível nesta rodada)"}
          </dd>
        </dl>
        <p className="discreto">{v.fonte_status.rotulo}. O CAPE mensal do cálculo próprio reproduz a coluna oficial do Shiller (conferência nos testes).</p>
        <Grafico pontos={p.graficos.pe_mensal} rotulo="P/E mensal (20 anos)" />
      </section>

      <section>
        <h2>Bandas de preço (P/E dos últimos 120 meses) <Selo p={p} bloco="bandas_sp" /></h2>
        <dl className="resumo">
          <dt>Piso (P/E {num(b.pe_p25)})</dt><dd>{num(b.piso_preco)}</dd>
          <dt>Típico (P/E {num(b.pe_mediana)})</dt><dd>{num(b.tipico_preco)}</dd>
          <dt>Teto (P/E {num(b.pe_p75)})</dt><dd>{num(b.teto_preco)}</dd>
          <dt>Posição atual</dt><dd>{b.posicao}</dd>
        </dl>
        <p className="discreto">
          Bandas = quartis do P/E mensal dos últimos 120 meses × lucro atual.
        </p>
      </section>

      <section>
        <h2>Nasdaq-100 — bandas (agregação EDGAR)</h2>
        {v2.ndx_bandas ? (
          <>
            <dl className="resumo">
              <dt>P/E atual (NDX)</dt>
              <dd>
                {num(v2.ndx_bandas.pe_atual)} (preço {num(v2.ndx_bandas.preco)} em{" "}
                {dia(v2.ndx_bandas.data)})
              </dd>
              <dt>Piso (P/E {num(v2.ndx_bandas.pe_p25)})</dt>
              <dd>{num(v2.ndx_bandas.piso_preco)}</dd>
              <dt>Típico (P/E {num(v2.ndx_bandas.pe_mediana)})</dt>
              <dd>{num(v2.ndx_bandas.tipico_preco)}</dd>
              <dt>Teto (P/E {num(v2.ndx_bandas.pe_p75)})</dt>
              <dd>{num(v2.ndx_bandas.teto_preco)}</dd>
              <dt>Posição atual</dt><dd>{v2.ndx_bandas.posicao}</dd>
              {v2.ndx_lucros && (
                <>
                  <dt>Lucro TTM agregado</dt>
                  <dd>
                    US$ {num(v2.ndx_lucros.ttm_bi, 1)} bi ({sinal(v2.ndx_lucros.yoy_pct)}% em
                    12 meses, {dia(v2.ndx_lucros.data)})
                  </dd>
                </>
              )}
              <dt>Cobertura</dt>
              <dd>
                {num(v2.ndx_estado.cobertura_pct, 1)}% do valor de mercado (
                {v2.ndx_estado.n_cobertos} empresas com lucro TTM positivo e dado EDGAR
                fresco); série desde {dia(v2.ndx_estado.serie_desde)}.
              </dd>
            </dl>
            <p className="discreto">{v2.ndx_estado.detalhe} Fonte: {v2.ndx_estado.fonte}.</p>
            <Grafico pontos={p.graficos.ndx_pe_mensal} rotulo="P/E mensal do Nasdaq-100 (EDGAR)" />
            {v2.divergencia && <p>{v2.divergencia}</p>}
          </>
        ) : (
          <p className="sem-dado-texto">
            Bandas do Nasdaq-100 sem dado nesta rodada (agregação EDGAR indisponível).
          </p>
        )}
      </section>

      <section>
        <h2>Decomposição desde o topo</h2>
        <p>
          Topo de {dia(d.topo_data)} ({num(d.topo_preco)}): preço {sinal(d.var_preco_pct)}% =
          lucro {sinal(d.var_lucro_pct)}% × múltiplo {sinal(d.var_multiplo_pct)}% (P/E{" "}
          {num(d.pe_topo, 4)} → {num(d.pe_atual, 4)}). No mês: P/E de{" "}
          {num(d.pe_inicio_mes, 4)} ({dia(d.pe_inicio_mes_data)}) para {num(d.pe_atual, 4)} (
          {sinal(d.var_pe_mes_pct)}%).
        </p>
        <p>{d.leitura}</p>
      </section>

      <section>
        <h2>Lucros</h2>
        <dl className="resumo">
          <dt>S&P 500 (TTM)</dt>
          <dd>US$ {num(v2.lucros.sp_ttm_usd, 4)} em {dia(v2.lucros.sp_ttm_data)} ({sinal(v2.lucros.sp_yoy_pct)}% em 12 meses)</dd>
          <dt>Lucros corporativos (BEA)</dt>
          <dd>US$ {num(v2.lucros.bea_cpatax_usd_bi, 1)} bi ({sinal(v2.lucros.bea_cpatax_yoy_pct)}% em 12 meses)</dd>
          <dt>Lucros / PIB</dt>
          <dd>{num(v2.lucros.lucros_pib_pct)}% (percentil {num(v2.lucros.lucros_pib_percentil, 1)})</dd>
        </dl>
      </section>

      <RodapePainel p={p} />
    </main>
  );
}
