"use client";

import { useMemo, useState } from "react";

type ItemMapa = { t: string; setor: string | null; var_pct: number; mktcap_bi: number | null };

type Retangulo = {
  item: ItemMapa;
  x: number;
  y: number;
  w: number;
  h: number;
};

const LARGURA = 960;
const ALTURA = 560;

function cor(varPct: number): string {
  const v = Math.max(-3, Math.min(3, varPct)) / 3;
  if (v >= 0) {
    const g = Math.round(90 + v * 110);
    return `rgb(${Math.round(40 + v * 20)}, ${g}, ${Math.round(60 + v * 10)})`;
  }
  const r = Math.round(120 + -v * 120);
  return `rgb(${r}, ${Math.round(60 + v * 20)}, ${Math.round(60 + v * 15)})`;
}

/** Treemap squarified simples: área ∝ valor de mercado, cor = variação do dia. */
function squarify(itens: { item: ItemMapa; peso: number }[]): Retangulo[] {
  const total = itens.reduce((s, i) => s + i.peso, 0);
  if (!total) return [];
  const escala = (LARGURA * ALTURA) / total;
  const fila = itens.map((i) => ({ item: i.item, area: i.peso * escala }));
  const saida: Retangulo[] = [];
  let x = 0;
  let y = 0;
  let w = LARGURA;
  let h = ALTURA;

  const pior = (areas: number[], lado: number) => {
    const soma = areas.reduce((s, a) => s + a, 0);
    const max = Math.max(...areas);
    const min = Math.min(...areas);
    return Math.max((lado * lado * max) / (soma * soma), (soma * soma) / (lado * lado * min));
  };

  let linha: { item: ItemMapa; area: number }[] = [];
  const fecharLinha = () => {
    if (!linha.length) return;
    const soma = linha.reduce((s, i) => s + i.area, 0);
    if (w >= h) {
      const larguraLinha = soma / h;
      let cy = y;
      for (const i of linha) {
        const alturaItem = i.area / larguraLinha;
        saida.push({ item: i.item, x, y: cy, w: larguraLinha, h: alturaItem });
        cy += alturaItem;
      }
      x += larguraLinha;
      w -= larguraLinha;
    } else {
      const alturaLinha = soma / w;
      let cx = x;
      for (const i of linha) {
        const larguraItem = i.area / alturaLinha;
        saida.push({ item: i.item, x: cx, y, w: larguraItem, h: alturaLinha });
        cx += larguraItem;
      }
      y += alturaLinha;
      h -= alturaLinha;
    }
    linha = [];
  };

  for (const atual of fila) {
    const lado = Math.min(w, h);
    if (
      linha.length &&
      pior([...linha.map((i) => i.area), atual.area], lado) >
        pior(linha.map((i) => i.area), lado)
    ) {
      fecharLinha();
    }
    linha.push(atual);
  }
  fecharLinha();
  return saida;
}

export default function Treemap({ mapa }: { mapa: ItemMapa[] }) {
  const [setor, setSetor] = useState<string>("todos");
  const setores = useMemo(
    () => [...new Set(mapa.map((m) => m.setor ?? "—"))].sort(),
    [mapa],
  );
  const filtrados = useMemo(
    () => (setor === "todos" ? mapa : mapa.filter((m) => (m.setor ?? "—") === setor)),
    [mapa, setor],
  );
  const retangulos = useMemo(() => {
    const comPeso = filtrados
      .map((item) => ({ item, peso: item.mktcap_bi ?? 1 }))
      .sort((a, b) => b.peso - a.peso);
    return squarify(comPeso);
  }, [filtrados]);
  const semCap = mapa.some((m) => m.mktcap_bi === null);
  return (
    <div>
      <p>
        <label>
          Setor:{" "}
          <select value={setor} onChange={(e) => setSetor(e.target.value)}>
            <option value="todos">Todos (S&P 500)</option>
            {setores.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
      </p>
      <svg
        viewBox={`0 0 ${LARGURA} ${ALTURA}`}
        className="treemap-svg"
        role="img"
        aria-label="Treemap dos constituintes do S&P 500"
      >
        {retangulos.map(({ item, x, y, w, h }) => (
          <g key={item.t}>
            <rect
              x={x}
              y={y}
              width={Math.max(0, w - 1)}
              height={Math.max(0, h - 1)}
              fill={cor(item.var_pct)}
            >
              <title>
                {item.t} · {item.setor ?? "—"} · {item.var_pct > 0 ? "+" : ""}
                {item.var_pct.toLocaleString("pt-BR")}% no dia
                {item.mktcap_bi ? ` · US$ ${item.mktcap_bi.toLocaleString("pt-BR")} bi` : ""}
              </title>
            </rect>
            {w > 34 && h > 16 && (
              <text x={x + 3} y={y + 12} className="treemap-rotulo">
                {item.t}
              </text>
            )}
            {w > 44 && h > 30 && (
              <text x={x + 3} y={y + 25} className="treemap-var">
                {item.var_pct > 0 ? "+" : ""}
                {item.var_pct.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%
              </text>
            )}
          </g>
        ))}
      </svg>
      <p className="discreto">
        Área proporcional ao valor de mercado (preço × ações do EDGAR); cor = variação
        do dia (verde alta, vermelho queda; saturação em ±3%).
        {semCap ? " Papéis sem ações no EDGAR entram com peso mínimo." : ""}
      </p>
    </div>
  );
}
