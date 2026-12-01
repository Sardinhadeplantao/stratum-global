# 0019. Painel de Mercado dentro do Stratum Global

Data: 2026-12-01

## Contexto

O dono mantém, fora deste repositório, um Painel de Mercado (volatilidade, juros, crédito, valuation e um
termômetro de stress) que hoje roda num artefato do Muse, com coleta agendada por fora. Ele aprovou migrar o
painel para o GitHub como um sistema autossuficiente: o robô coleta e calcula sozinho, os painéis ficam sempre
atualizados e o analista (a camada de tese e Carta) continua manual, por cima dos dados medidos.

O plano inicial era um repositório irmão. O dono reviu no mesmo dia: **o mesmo repositório**. Motivos dele: é
leigo e não quer mais repositórios nem gestos repetidos (chaves e segredos colados uma vez só, num lugar só);
quer um sistema só, com tudo interligado — o elo direto entre o evento geopolítico que o Stratum mede e a
reação do mercado que o painel mede é justamente o valor de juntar os dois.

## Decisão

1. **Pacote irmão `jobs/painel/`**, com os mesmos padrões do `jobs/stratum/`: `domain/` com regras puras,
   `connectors/` um por fonte (Yahoo, FRED, CBOE, Shiller), `fontes.py` como lista única das séries,
   `robo_painel.py` para a rodada de fechamento e testes antes de cada rodada.
2. **Mesmo banco, mesma tabela de observações.** As séries do painel entram em `serie`/`observacao` com ids
   prefixados `painel_` e `grupo="painel"`. Entram com `ativa=False`: no Stratum, "ativa" significa "na lista
   do Stratum" — a régua única (decisão 0011) só lê séries ativas, então as do painel nunca se misturam à
   leitura geopolítica; o painel lê as suas pelo prefixo. O painel usa upserts próprios, escopados aos seus
   ids, e nunca chama `gravar_series`/`gravar_fontes` (que desativam o que não está na lista passada).
   Observações seguem a regra 2: só entra o novo ou a revisão, nada é apagado.
3. **Snapshot em tabela nova** `painel_snapshot` (migração 0010): o JSON calculado de cada rodada, com a data
   de referência e quando foi gerado. A tabela entra na cópia semanal como as demais (só dado de mercado
   público; conferido no teste da cópia).
4. **Rodada própria** (`.github/workflows/painel.yml`): testes → rodada de fechamento → monta o site → publica,
   nos moldes do `robo.yml`. Horários: dias úteis 22:43 UTC (19h43 de Brasília, depois do fechamento dos EUA)
   e 08:52 UTC (5h52, para pegar o que o FRED publica com um dia de atraso), mais disparo manual e push na
   branch de trabalho. Vale a regra 13: só a `main` grava no banco de produção; fora dela, banco temporário.
   O primeiro passo do workflow registra só a **presença** dos segredos (`FRED_API_KEY`, `LIQN_API_KEY`,
   `SUPABASE_SENHA`: "presente"/"ausente", nunca valores) — é a confirmação dos gestos do dono.
5. **Segredos reaproveitados**: `SUPABASE_SENHA` e `TELEGRAM_*` já existentes; novos só `FRED_API_KEY` e
   `LIQN_API_KEY`, lidos do ambiente. Sem a chave do FRED, o coletor usa o CSV público do FRED (mesmos
   números, rota registrada).
6. **Site**: seção `/painel/` com as abas Hoje, Juros & Macro, Stress & Vol e Valuation, lendo
   `web/public/dados/painel.json` (o site não calcula nada). O `robo.yml` exporta o último snapshot do banco
   antes de montar o site, para as duas metades saírem juntas. A camada do analista (Fase 3: tese, Carta,
   briefing) aparece rotulada **"Análise"** e visualmente separada dos dados medidos — a decisão 0006 (o que
   é medido não se mistura com opinião) vale por rótulo.
7. **Parâmetros próprios, declarados.** As séries do painel têm percentil contra o próprio histórico, como a
   régua (0011), mas com parâmetros do painel, escritos no código e testados contra a produção de 30/11/2026:
   percentil expansivo com mínimo de 252 observações; termômetros v1/v2/v3 na janela comum dos componentes;
   VRP com desvio amostral; vol de câmbio com desvio populacional; FedWatch pelo método de Kuttner com o
   contrato do mês anterior; valuation pelo registro do Shiller com cálculo próprio (o CAPE mensal reproduz a
   coluna oficial). Onde a fonte gratuita é mais curta que a do painel antigo (os OAS do FRED param em 3
   anos), a janela real aparece na tela e a divergência fica declarada — nunca escondida.
8. **Fases.** Fase 1 (esta): núcleo diário — coleta, cálculos, selo de frescor dos 38 blocos (20 medidos, 18
   marcados "Fase 2"), site. Fase 2: paridade completa (breadth, treemap, bandas do Nasdaq, COT, LIQN,
   Fear & Greed, faixa ao vivo). Fase 3: a camada "Análise". Fase 4: o elo com o Stratum (bloco de
   geopolítica no painel, stress exportado para a régua). O painel antigo segue oficial até a paridade da
   Fase 1 ser verificada número a número e o dono aprovar a troca.

## Consequências

- Um sistema só para o dono: um repositório, um banco, um site, um conjunto de segredos.
- O banco ganha ~70 séries novas (ids `painel_*`); a cópia semanal cresce junto, sem dado pessoal.
- O merge para a `main` espera a verificação de paridade e o OK do dono; até lá, o trabalho vive na branch
  `claude/painel-mercado` com banco temporário.
