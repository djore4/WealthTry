# Hipóteses

**Estado: rascunho v2.** Fica pré-registado quando o dono aprovar o Gate 0. O v1 foi escrito antes de ler os
resultados do CryptoScan; as direções abaixo são as do v1 e **não foram alteradas** depois dessa leitura.

## Regras comuns

- **Métrica principal:** retorno líquido médio por trade, em bp.
- **Horizonte primário:** 24h. Outros contam como tentativas e não salvam a hipótese.
- **Rejeição:** limite inferior do IC a 95% <= 0; ou não sobrevive a Benjamini-Hochberg (q = 0,10); ou sinal contrário ao esperado; ou negativa com custos a 1,5x.
- **Thresholds:** só percentis móveis de dados passados.
- **Eventos do mesmo episódio de 24h** contam como um.
- **Sem poder não é aprovado:** se o IC incluir zero e um efeito relevante, regista-se "sem poder" e não há sinal.

## Resumo

| | Hipótese | Direção (v1) | Evidência no CryptoScan | Proposta |
|---|---|---|---|---|
| H1 | Funding squeeze | Funding alto → baixa; baixo → alta | Contra: −0,27 R no f2c; sem informação a 24h no scan | Não testar |
| H2 | Divergência de OI | Preço sobe, OI cai → baixa; preço cai, OI sobe → alta | Contra: +0,1 bp e −9,5 bp a 24h, o oposto do esperado | Não testar |
| H3 | Cascade fade | Contra a cascata (4h) | Rejeitada com pré-registo: bruto zero em 11 674 trades | Não testar |
| H4 | Compressão de basis | Prémio alto → baixa; baixo → alta | Contra: o basis piorou o modelo (15 min a 4h) | Não testar |
| H5 | Momentum por regime de volatilidade | Vol. baixa/média → continuação; vol. alta com movimento extremo → reversão | A favor, fraca: tendência a 3 dias com Sharpe 0,57 numa carteira de várias moedas | Único candidato |

A evidência do CryptoScan é sobretudo de 20 moedas em conjunto. Não é uma prova sobre BTC isolado a 24h, que nunca
foi testado. É, no entanto, a melhor informação disponível antes de gastar tentativas.

## Mecanismos e limites

**H1. Funding squeeze.** O lado que paga funding extremo é forçado a fechar. Funding acima de 5 bp por 8h ocorreu 200
vezes em 2021 e nenhuma entre 2025 e junho de 2026: o mecanismo pode ter desaparecido.

**H2. Divergência de OI.** Movimento com OI a cair é fecho de posições e esgota-se. Inverter agora a direção para
coincidir com os resultados do CryptoScan seria escolher depois de ver.

**H3. Cascade fade.** Liquidações deslocam o preço além do justo. Só há liquidações completas na Bybit desde
2025-02-20, por isso o histórico testa um proxy, já rejeitado.

**H4. Compressão de basis.** A arbitragem fecha prémios extremos. O desvio-padrão do prémio caiu de 8,5 bp (2021)
para 1,3 bp (2026), muito abaixo dos 13 bp de custos.

**H5. Momentum e reversão por regime.** Com volatilidade baixa ou média a informação difunde-se devagar; após choques
domina a pressão de liquidez.
- Features: retorno de 24h e 72h, volatilidade de 7 dias, tercil face ao último ano.
- Tercis baixo e médio: posição no sentido do retorno de 72h.
- Tercil alto: contra o retorno de 24h, só se |retorno| > p90 móvel; caso contrário, sem posição.
- Rejeição específica: não bater buy-and-hold e momentum simples em termos ajustados ao risco.
