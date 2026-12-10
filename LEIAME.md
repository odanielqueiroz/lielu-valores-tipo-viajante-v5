# Fábrica da lista do dia · Tipo de Viajante V5 (Espanha do Sul)

Publica `https://odanielqueiroz.github.io/lielu-valores-tipo-viajante-v5/sugestoes_v5.json` (GitHub Pages, pasta `docs/`).

- Roda todo dia às 6h30 e 8h30 de Brasília (`.github/workflows/diario.yml`), depois da fábrica da V2 (5h).
- Baixa a lista da V2 (`lieluenzo.github.io/lielu-valores-tipo-viajante/sugestoes_v2.json`).
- Lê no site da Lielu as saídas com `espanha-do-sul` no link, com dia marcado e preço (`site_lielu.py`, leitor do C-3PO).
  Hoje: Espanha do Sul (com e sem Barcelona) e Espanha do Sul e Marrocos (mesma regra da V4, 10/12/2026).
- Iniciante, Intermediário e Experiente: Espanha do Sul nos cartões 1 e 2 (regra no topo de `gerar_v5.py`). Cartões 3 a 6 = os da V2.
- Conferência antes de gravar: formato igual ao da página, Espanha do Sul só com saídas do site de hoje, sem preço.
  Se falhar, o passo sai com erro, nada é gravado e a lista de ontem continua no ar.

Teste local: `python3 -I gerar_v5.py --saida /tmp/teste.json`
