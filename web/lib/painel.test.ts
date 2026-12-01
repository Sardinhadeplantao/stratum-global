import { test } from "node:test";
import assert from "node:assert/strict";
import { normalizarPainel } from "./painel.ts";

// Regressão (01/12/2026): o build do site quebrava com o snapshot da
// Fase 1 (sem catalogo/breadth) — p.catalogo.map em undefined derrubava
// o robô inteiro. Snapshot de vintage anterior tem que normalizar.

const fase1 = {
  meta: { refDate: "2026-11-30", gerado_em: "2026-12-01T16:09:00Z" },
  frescor: [{ id: "breadth", status: "pendente" }],
  valuacao: { pe: { valor: 24.85 } },
};

test("snapshot Fase 1 normaliza com defaults da Fase 2", () => {
  const p = normalizarPainel(fase1);
  assert.ok(p);
  assert.deepEqual(p.catalogo, []);
  assert.deepEqual(p.pendentes_fase2, []);
  assert.deepEqual(p.boletim, { itens: [] });
  assert.equal(p.breadth, null);
  assert.equal(p.liqn, null);
  assert.equal(p.meta.refDate, "2026-11-30");
});

test("valores presentes vencem os defaults", () => {
  const p = normalizarPainel({ ...fase1, catalogo: [{ key: "spx" }] });
  assert.ok(p);
  assert.equal(p.catalogo.length, 1);
});

test("sem meta/frescor não é snapshot do painel", () => {
  assert.equal(normalizarPainel({}), null);
  assert.equal(normalizarPainel(null), null);
  assert.equal(normalizarPainel("x"), null);
});
