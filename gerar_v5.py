#!/usr/bin/env python3
"""Fábrica da lista do dia do Tipo de Viajante V5 (Espanha do Sul).

O que faz, todo dia, DEPOIS da fábrica da V2 (que roda às 5h de Brasília):
  1. baixa a lista do dia da V2 (sugestoes_v2.json, pública);
  2. lê no site da Lielu as saídas com "espanha-do-sul" no link, com preço (leitor do C-3PO: site_lielu.py);
  3. Iniciante, Intermediário e Experiente: põe a Espanha do Sul nos cartões 1 e 2 (regra abaixo);
     cartões 3 a 6 = os da V2, na ordem da V2;
  4. confere tudo; só grava docs/sugestoes_v5.json se a conferência passar. Se falhar, sai com erro e a lista
     de ontem continua publicada (o GitHub Actions não faz commit).

Regra da indução (pedido do usuário, 10/12/2026; mesma regra da V4, trocando a Itália do Norte pela Espanha do Sul):
  - Contam as saídas com "espanha-do-sul" no link do site (hoje: Espanha do Sul, com e sem Barcelona,
    e Espanha do Sul e Marrocos). Portugal, Espanha, França e Andorra não conta.
  - Se combina com a resposta (período ou faixa de valor):
      cartão 1 = a de saída mais próxima; cartão 2 = outra (de roteiro diferente, se houver).
  - Se não combina:
      cartão 1 = o que melhor combina (1º cartão da V2 que combina, sem Espanha do Sul; se nenhum, o 1º da V2 com o aviso dele);
      cartão 2 = a Espanha do Sul mais perto do pedido, com aviso honesto:
        período: "Saída próxima ao período";
        valor:   "Um pouco acima da sua faixa" (até 20% acima do teto) / "Acima da sua faixa" / "Um pouco abaixo da sua faixa".
  - Selo "Indicado para o seu perfil" nas Espanhas do Sul dos cartões 1 e 2.
  - Só saídas com dia marcado no site. Caminho por valor: só saídas de jan–jun/2027 (regra de orçamento da V2).
    Preço = total por pessoa, apto duplo, terrestre (T) ou com aéreo (A), da tabela do site do dia. O preço NUNCA vai para o arquivo.

Uso:
  python3 -I gerar_v5.py                 gera e grava docs/sugestoes_v5.json (se passar na conferência)
  python3 -I gerar_v5.py --v2 <arquivo>  usa uma lista V2 local (teste)
  python3 -I gerar_v5.py --saida <arq>   grava em outro lugar (teste)
"""
import datetime, json, os, re, sys, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import site_lielu as S  # noqa: E402

URL_V2 = 'https://lieluenzo.github.io/lielu-valores-tipo-viajante/sugestoes_v2.json'
SAIDA_PADRAO = os.path.join(AQUI, 'docs', 'sugestoes_v5.json')
SELO = 'Indicado para o seu perfil'
AV_PERIODO = 'Saída próxima ao período'
AV_UM_POUCO_ACIMA = 'Um pouco acima da sua faixa'
AV_ACIMA = 'Acima da sua faixa'
AV_ABAIXO = 'Um pouco abaixo da sua faixa'
FOLGA_UM_POUCO = 0.20                       # até 20% acima do teto = "um pouco acima"
JANELA_VALOR = ((2027, 1), (2027, 6))       # V2: orçamento só jan–jun/2027
FAIXAS = {'T': [(0, 20000), (20000, 25000), (25000, 30000), (30000, 10 ** 9)],
          'A': [(0, 20000), (20000, 30000), (30000, 40000), (40000, 10 ** 9)]}
TEXTO_FAIXAS = {'T': ['Até R$ 20 mil', 'De R$ 20 mil a R$ 25 mil', 'De R$ 25 mil a R$ 30 mil', 'Acima de R$ 30 mil'],
                'A': ['Até R$ 20 mil', 'De R$ 20 mil a R$ 30 mil', 'De R$ 30 mil a R$ 40 mil', 'Acima de R$ 40 mil']}
MESES_ABREV = ['', 'jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
PERIODOS = {'JAN-MAR': (1, 3), 'ABR-JUN': (4, 6), 'JUL-SET': (7, 9), 'OUT-DEZ': (10, 12)}
RE_SAIDA = re.compile(r'^(\d\d/)?[a-z]{3}/\d{4}$')


def hoje():
    return (datetime.datetime.utcnow() - datetime.timedelta(hours=3)).date()   # Brasília


def roteiro_de(nome):
    """Nome do site -> nome do roteiro usado pela página (frase e foto). Desconhecido = None (a saída fica de fora)."""
    n = nome.lower()
    if 'espanha do sul' in n and 'marrocos' in n:
        return 'Espanha do Sul e Marrocos'
    if 'espanha do sul' in n:
        return 'Espanha do Sul'
    return None


def eh_alvo(card):
    """Cartão da Espanha do Sul = link do site com 'espanha-do-sul'."""
    return '/espanha-do-sul' in (card.get('link') or card.get('url') or '')


# ------------------------------------------------------------------ entrada

def baixar_v2(caminho):
    if caminho:
        return json.load(open(caminho, encoding='utf-8'))
    req = urllib.request.Request(URL_V2 + '?t=%d' % int(datetime.datetime.now().timestamp()), headers={'User-Agent': 'lielu-fabrica-v5'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def ler_alvo_do_site(cache):
    """Saídas da Espanha do Sul no site HOJE, com dia marcado e preço (terrestre e completo, apto duplo)."""
    S.CACHE = cache
    urls = [u for u in S.urls_de_saida(False) if re.match(r'espanha-do-sul', u.rstrip('/').split('/')[-1])]
    saidas, fora = [], []
    for d in S.ler_todas(urls, False):
        def total(pacote):
            m = re.search(r'total R\$ ([\d.]+)', d['precos'].get((pacote, 'Duplo')) or '')
            return int(m.group(1).replace('.', '')) if m else None
        m = re.match(r'(\d\d)/(\d\d)/(\d{4})$', d['data_curta'])
        rot = roteiro_de(d['nome'])
        c = {'id': int(d['id']) if d['id'].isdigit() else None, 'url': d['url'], 'nome': d['nome'], 'roteiro': rot,
             'dias': int(d['dias']) if str(d['dias']).isdigit() else None, 'terr': total('terrestre'), 'aereo': total('aereo')}
        if not (m and c['id'] and rot and c['dias'] and c['terr'] and c['aereo']):
            fora.append('%s (%s): %s' % (d['slug'], d['data_curta'], 'sem dia marcado' if not m else 'sem id/roteiro/dias/preço'))
            continue
        c['data'] = datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if c['data'] <= hoje():
            fora.append('%s: já saiu' % d['slug'])
            continue
        c['saida'] = '%02d/%s/%d' % (c['data'].day, MESES_ABREV[c['data'].month], c['data'].year)
        saidas.append(c)
    saidas.sort(key=lambda c: (c['data'], c['id']))
    return saidas, fora


# ------------------------------------------------------------------ montagem

def cartao_alvo(c, selo, aviso=None):
    card = {'id_site': c['id'], 'roteiro': c['roteiro'], 'saida': c['saida'], 'dias': c['dias'], 'selo': selo,
            'nome_site': c['nome'], 'link': c['url'], 'paises': 'Espanha e Marrocos' if 'Marrocos' in c['roteiro'] else 'Espanha', 'fora_do_pedido': bool(aviso)}
    if aviso:
        card['aviso'] = aviso
    return card


def dois_do_alvo(lista):
    """Cartão 1 = a mais próxima; cartão 2 = a próxima de roteiro diferente (se não houver, a seguinte)."""
    a = lista[0]
    b = next((x for x in lista[1:] if x['roteiro'] != a['roteiro']), lista[1] if len(lista) > 1 else None)
    return a, b


def distancia_periodo(c, ano, m1, m2):
    ini, fim = datetime.date(ano, m1, 1), (datetime.date(ano + (m2 == 12), m2 % 12 + 1, 1) - datetime.timedelta(days=1))
    return 0 if ini <= c['data'] <= fim else min(abs((c['data'] - ini).days), abs((c['data'] - fim).days))


def aviso_valor(preco, lo, hi):
    if preco > hi:
        return AV_UM_POUCO_ACIMA if preco <= hi * (1 + FOLGA_UM_POUCO) else AV_ACIMA
    return AV_ABAIXO


def monta_ramo(chave, r, alvo, ids_site):
    """Devolve (ramo novo, linha do relatório)."""
    v2 = [c for c in r['cards'] if not eh_alvo(c) or c['id_site'] in ids_site]   # Espanha do Sul da V2 que sumiu do site sai
    if chave.startswith('D-'):
        per = chave.split('-', 2)[2]
        if per == 'FLEX':
            cabe = list(alvo)
            perto = sorted(alvo, key=lambda c: c['data'])
            aviso_fora = AV_PERIODO
        else:
            m = re.match(r'([A-Z]{3}-[A-Z]{3})(\d\d)$', per)
            m1, m2 = PERIODOS[m.group(1)]
            ano = 2000 + int(m.group(2))
            cabe = [c for c in alvo if distancia_periodo(c, ano, m1, m2) == 0]
            perto = sorted(alvo, key=lambda c: (distancia_periodo(c, ano, m1, m2), c['data']))
            aviso_fora = AV_PERIODO
        avisa = lambda c: aviso_fora
    else:
        tipo, i = chave[-2], int(chave[-1]) - 1
        lo, hi = FAIXAS[tipo][i]
        campo = 'terr' if tipo == 'T' else 'aereo'
        (a1, m1), (a2, m2) = JANELA_VALOR
        janela = [c for c in alvo if (a1, m1) <= (c['data'].year, c['data'].month) <= (a2, m2)]
        cabe = [c for c in janela if lo < c[campo] <= hi]
        perto = sorted(janela, key=lambda c: (0 if lo < c[campo] <= hi else min(abs(c[campo] - hi), abs(c[campo] - lo)), c['data']))
        avisa = lambda c: aviso_valor(c[campo], lo, hi)
    if not perto:
        raise SystemExit('%s: nenhuma saída da Espanha do Sul com dia marcado no site hoje' % chave)

    if cabe:
        a, b = dois_do_alvo(cabe)
        c1 = cartao_alvo(a, SELO)
        if b is None:                                               # só 1 combina: a 2ª é a mais perto, com aviso
            b = next(x for x in perto if x['id'] != a['id'])
            c2 = cartao_alvo(b, SELO, avisa(b))
        else:
            c2 = cartao_alvo(b, SELO)
        estado = 'COMBINA'
    else:
        c1 = next((c for c in v2 if not c['fora_do_pedido'] and not eh_alvo(c)), v2[0])
        b = perto[0]
        c2 = cartao_alvo(b, SELO, avisa(b))
        estado = 'NÃO COMBINA'
    usados = {c1['id_site'], c2['id_site']}
    resto = [c for c in v2 if c['id_site'] not in usados][:4]
    if len(resto) < 4:
        raise SystemExit('%s: faltam cartões para as posições 3 a 6' % chave)
    novo = {k: v for k, v in r.items() if k != 'cards'}
    novo['cards'] = [c1, c2] + resto
    rel = '%-17s %-11s | 1: %s %s | 2: %s %s%s' % (chave, estado, c1['roteiro'], c1['saida'], c2['roteiro'], c2['saida'],
                                                    (' [%s]' % c2['aviso']) if c2.get('aviso') else '')
    return novo, rel


# ------------------------------------------------------------------ conferência (antes de publicar)

def cartao_ok(c):
    """Igual ao cartaoOk() da página, mais: sem preço."""
    return (isinstance(c, dict) and isinstance(c.get('id_site'), int) and isinstance(c.get('roteiro'), str) and 0 < len(c['roteiro']) <= 120
            and isinstance(c.get('saida'), str) and RE_SAIDA.match(c['saida']) and isinstance(c.get('dias'), int) and 1 <= c['dias'] <= 60
            and isinstance(c.get('nome_site'), str) and len(c['nome_site']) <= 200 and isinstance(c.get('link'), str)
            and c['link'].startswith('https://lieluturismo.com.br/') and isinstance(c.get('fora_do_pedido'), bool)
            and (c.get('selo') is None or isinstance(c['selo'], str))
            and (bool(c.get('aviso')) == c['fora_do_pedido']) and (not c.get('aviso') or len(c['aviso']) <= 120)
            and not any('preco' in k for k in c))


def conferir(v5, v2, alvo):
    erros = []
    por_id = {c['id']: c for c in alvo}
    if v5.get('versao') != 2:
        erros.append('versao diferente de 2')
    if set(v5['ramos']) != set(v2['ramos']) or len(v5['ramos']) != 38:
        erros.append('ramos diferentes dos da V2 (esperava 38)')
    if v5.get('faixas') != v2.get('faixas'):
        erros.append('faixas diferentes das da V2')
    for chave, r in v5['ramos'].items():
        cards = r.get('cards') or []
        if len(cards) != 6:
            erros.append('%s: %d cartões' % (chave, len(cards)))
            continue
        if len({c.get('id_site') for c in cards}) != 6:
            erros.append('%s: cartão repetido' % chave)
        for c in cards:
            if not cartao_ok(c):
                erros.append('%s: cartão inválido %s' % (chave, c.get('id_site')))
        if {k: v for k, v in r.items() if k != 'cards'} != {k: v for k, v in v2['ramos'][chave].items() if k != 'cards'}:
            erros.append('%s: dados do ramo diferentes da V2' % chave)
        if not eh_alvo(cards[1]) or cards[1].get('selo') != SELO:
            erros.append('%s: cartão 2 não é Espanha do Sul com selo' % chave)
        if eh_alvo(cards[0]) and cards[0].get('selo') != SELO:
            erros.append('%s: cartão 1 Espanha do Sul sem selo' % chave)
        for c in cards[:2]:
            if eh_alvo(c):
                s = por_id.get(c['id_site'])
                if not s:
                    erros.append('%s: Espanha do Sul %s não existe no site hoje' % (chave, c['id_site']))
                elif s['saida'] != c['saida'] or s['url'] != c['link']:
                    erros.append('%s: Espanha do Sul %s com data/link diferente do site' % (chave, c['id_site']))
    if re.search(r'"(preco|total|terr|aereo)"', json.dumps(v5)):
        erros.append('preço no arquivo')
    return erros


# ------------------------------------------------------------------ principal

def main():
    arg = lambda n: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else None
    destino = arg('--saida') or SAIDA_PADRAO
    v2 = baixar_v2(arg('--v2'))
    if v2.get('versao') != 2 or len(v2.get('ramos', {})) != 38:
        raise SystemExit('lista V2 fora do formato esperado: não publico')
    if 'jan–jun/2027' not in v2.get('regras', ''):
        print('ATENÇÃO: a regra de orçamento da V2 mudou (não acho "jan–jun/2027"). Confira JANELA_VALOR.')
    alvo, fora = ler_alvo_do_site(os.path.join(AQUI, 'cache'))
    print('Espanha do Sul no site hoje: %d saídas com dia e preço; fora: %d' % (len(alvo), len(fora)))
    for f in fora:
        print('  fora:', f)
    ids = {c['id'] for c in alvo}
    v5 = {'versao': 2, 'gerado_em': hoje().isoformat(), 'v2_gerado_em': v2.get('gerado_em'),
          'fonte': 'Tipo de Viajante V5 (Espanha do Sul): lista V2 de %s + saídas "espanha-do-sul" lidas no site da Lielu em %s' % (v2.get('gerado_em'), hoje().isoformat()),
          'regras': 'V5 = V2 com indução para a Espanha do Sul em todos os perfis. Cartões 1 e 2 = Espanha do Sul se combina '
                    '(a mais próxima no 1, outra no 2); se não combina, 1 = o que melhor combina e 2 = Espanha do Sul com aviso. '
                    'Cartões 3 a 6 = os da V2, na ordem da V2. Selo "%s" nas Espanhas do Sul dos cartões 1 e 2. Sem preço.' % SELO,
          'versao_imagens': v2.get('versao_imagens'), 'faixas': v2['faixas'], 'ramos': {}}
    relatorio = []
    for chave, r in v2['ramos'].items():
        v5['ramos'][chave], linha = monta_ramo(chave, r, alvo, ids)
        relatorio.append(linha)
    print('\n'.join(relatorio))
    erros = conferir(v5, v2, alvo)
    if erros:
        print('\nCONFERÊNCIA FALHOU (%d). Nada foi gravado; a lista de ontem continua no ar:' % len(erros))
        for e in erros:
            print('  -', e)
        sys.exit(1)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    tmp = destino + '.tmp'
    json.dump(v5, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, destino)
    print('\nconferência OK: 38 ramos, 228 cartões; gravado em', destino)


if __name__ == '__main__':
    main()
