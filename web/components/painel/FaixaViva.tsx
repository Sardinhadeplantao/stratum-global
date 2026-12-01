"use client";

import { useEffect, useState } from "react";

type ItemAgora = {
  id: string;
  nome: string;
  preco: number;
  fechamento: number;
  variacao: number;
  unidade: string;
  horario: string | null;
  fonte: string;
};

type Agora = {
  gerado_em: string;
  ref_fechamento: string;
  em_pregao: boolean;
  itens: ItemAgora[];
  nota: string;
};

function fmt(n: number, casas = 2): string {
  return n.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
}

function fmtSinal(n: number, casas = 2): string {
  const t = fmt(Math.abs(n), casas);
  return n > 0 ? `+${t}` : n < 0 ? `−${t}` : t;
}

/** Faixa ao vivo: lê o agora.json gerado pelo robô (15 min). A variação é
 *  contra o fechamento do snapshot — nunca contra a referência do Yahoo. */
export default function FaixaViva() {
  const [agora, setAgora] = useState<Agora | null>(null);
  useEffect(() => {
    let vivo = true;
    const buscar = async () => {
      try {
        const base = window.location.pathname.includes("/painel/")
          ? window.location.pathname.split("/painel/")[0]
          : "";
        const r = await fetch(`${base}/dados/agora.json`, { cache: "no-store" });
        if (r.ok && vivo) setAgora((await r.json()) as Agora);
      } catch {
        /* sem agora.json: a faixa simplesmente não aparece */
      }
    };
    buscar();
    const t = setInterval(buscar, 60000);
    return () => {
      vivo = false;
      clearInterval(t);
    };
  }, []);
  if (!agora || !agora.itens.length) return null;
  const gerado = new Date(agora.gerado_em);
  return (
    <section aria-label="Mercados agora">
      <h2>
        Mercados agora{" "}
        <span className="discreto">
          (atualizado {gerado.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })} ·
          variação contra o fechamento de {agora.ref_fechamento}
          {agora.em_pregao ? "" : " · fora do pregão, S&P 500 via futuro ES"})
        </span>
      </h2>
      <div className="faixa-mercados">
        {agora.itens.map((i) => (
          <div key={i.id} className="cartao">
            <span className="rotulo">{i.nome}</span>
            <strong>{fmt(i.preco)}</strong>
            <span className={i.variacao >= 0 ? "status-melhora" : "status-piora"}>
              {fmtSinal(i.variacao, i.unidade === "pp" ? 3 : 2)}
              {i.unidade === "%" ? "%" : " pp"} vs fechamento
            </span>
          </div>
        ))}
      </div>
      <p className="discreto">{agora.nota}</p>
    </section>
  );
}
