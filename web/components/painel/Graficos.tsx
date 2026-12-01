import { dia, linhaMinigrafico } from "@/lib/formatar";
import { num } from "@/lib/painel";

/** Gráfico de linha simples (SVG no servidor; o site não calcula números,
 *  só desenha os pontos do snapshot). */
export function GraficoLinha({
  pontos,
  rotulo,
  altura = 90,
}: {
  pontos?: [string, number][] | null;
  rotulo: string;
  altura?: number;
}) {
  const validos = (pontos ?? []).filter(([, v]) => v !== null && v !== undefined);
  const linha = linhaMinigrafico(validos.map(([, v]) => v), 640, altura);
  if (!linha || !validos.length) return null;
  const valores = validos.map(([, v]) => v);
  const min = Math.min(...valores);
  const max = Math.max(...valores);
  return (
    <figure className="grafico">
      <svg viewBox={`0 0 640 ${altura}`} role="img" aria-label={rotulo} preserveAspectRatio="none">
        <polyline points={linha} fill="none" stroke="var(--destaque)" strokeWidth="1.6" />
      </svg>
      <figcaption className="discreto">
        {rotulo}: {dia(validos[0][0])} a {dia(validos[validos.length - 1][0])} · mín{" "}
        {num(min)} · máx {num(max)} · último {num(valores[valores.length - 1])}
      </figcaption>
    </figure>
  );
}

/** Sparkline pequena para o catálogo. */
export function Sparkline({ valores }: { valores: number[] }) {
  const linha = linhaMinigrafico(valores, 120, 28);
  if (!linha) return <span className="discreto">—</span>;
  return (
    <svg className="sparkline" viewBox="0 0 120 28" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={linha} fill="none" stroke="var(--destaque)" strokeWidth="1.2" />
    </svg>
  );
}

type ItemRrg = {
  ticker: string;
  nome: string;
  rs_ratio: number;
  rs_momentum: number;
  quadrante: string;
  trail: [number, number][];
  data: string;
};

/** RRG: dispersão RS-Ratio × RS-Momentum com o rastro (trail) de cada ativo. */
export function GraficoRrg({ itens, rotulo }: { itens: ItemRrg[]; rotulo: string }) {
  if (!itens.length) return null;
  const todos = itens.flatMap((i) => i.trail);
  const xs = todos.map(([x]) => x);
  const ys = todos.map(([, y]) => y);
  const xMin = Math.min(96, ...xs) - 0.5;
  const xMax = Math.max(104, ...xs) + 0.5;
  const yMin = Math.min(96, ...ys) - 0.5;
  const yMax = Math.max(104, ...ys) + 0.5;
  const W = 640;
  const H = 380;
  const px = (x: number) => ((x - xMin) / (xMax - xMin)) * W;
  const py = (y: number) => H - ((y - yMin) / (yMax - yMin)) * H;
  const cores = ["#7fb069", "#e0a458", "#6ea8d8", "#c97b84", "#9b8bd4", "#5fc4b5",
    "#d4c45f", "#8a9a5b", "#b07d62", "#7d8597", "#e07a5f"];
  return (
    <figure className="grafico">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={rotulo} className="rrg-svg">
        <line x1={px(100)} y1={0} x2={px(100)} y2={H} stroke="var(--borda-forte)" strokeDasharray="4 3" />
        <line x1={0} y1={py(100)} x2={W} y2={py(100)} stroke="var(--borda-forte)" strokeDasharray="4 3" />
        <text x={W - 8} y={16} textAnchor="end" className="rrg-rotulo">liderando</text>
        <text x={W - 8} y={H - 8} textAnchor="end" className="rrg-rotulo">perdendo força</text>
        <text x={8} y={H - 8} className="rrg-rotulo">lanterna</text>
        <text x={8} y={16} className="rrg-rotulo">melhorando</text>
        {itens.map((item, i) => {
          const cor = cores[i % cores.length];
          const pontos = item.trail.map(([x, y]) => `${px(x)},${py(y)}`).join(" ");
          const [ux, uy] = item.trail[item.trail.length - 1];
          return (
            <g key={item.ticker}>
              <polyline points={pontos} fill="none" stroke={cor} strokeWidth="1" opacity="0.55" />
              <circle cx={px(ux)} cy={py(uy)} r="4" fill={cor} />
              <text x={px(ux) + 6} y={py(uy) - 4} className="rrg-nome" fill={cor}>
                {item.ticker}
              </text>
            </g>
          );
        })}
      </svg>
      <figcaption className="discreto">
        {rotulo} — RS-Ratio (eixo x) × RS-Momentum (eixo y) contra o SPY; o rastro
        mostra as últimas observações. Acima de 100 nos dois eixos = liderando.
      </figcaption>
    </figure>
  );
}
