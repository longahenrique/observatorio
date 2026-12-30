"""Guarda o histórico dos valores do Prumo em prumo/historico.json.

O INE e outras fontes só mostram o último valor de muitos indicadores municipais.
Este script guarda, em cada atualização, o valor de Sesimbra de cada figura de barras
e o período a que se refere. Para o RSS, guarda também uma assinatura dos dados de todas as figuras:
uma figura nova dá um aviso «Gráfico novo» dados mudados dão «Valor novo», títulos ou notas mudados dão «Gráfico revisto»
e frases novas ou mudadas em «Outros dados» dão «Texto novo ou revisto». Com o tempo, o site passa a ter séries que as fontes não guardam.

Corre-se depois de atualizar os dados (o atualizar.py chama-o no fim) e antes de cada commit:
    python3 prumo/historico.py
Só acrescenta entradas quando um valor ou um período muda. Correr duas vezes não faz mal.
"""
import datetime
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import figuras  # noqa: E402

FICHEIRO = os.path.join(AQUI, 'historico.json')


def _outros():
    """Frases de «Outros dados» de cada página do index.html: {id: (nome da página, [frases])}."""
    import html as H
    import re
    t = open(os.path.join(AQUI, 'index.html'), encoding='utf-8').read()
    out = {}
    for m in re.finditer(r'<section class="pagina" id="p-([a-z]+)" data-t="([^"]+)"(.*?)</section>', t, re.S):
        o = re.search(r'<div class="outros"><ul>(.*?)</ul></div>', m.group(3), re.S)
        if not o:
            continue
        frases = [re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', '', li))).strip() for li in re.findall(r'<li>(.*?)</li>', o.group(1), re.S)]
        out[m.group(1)] = (m.group(2), [f for f in frases if f])
    return out


def atualizar(hoje=None):
    hoje = hoje or datetime.date.today().isoformat()
    F, onde, _ = figuras.carregar()
    novo_ficheiro = not os.path.isfile(FICHEIRO)
    h = {'figs': {}, 'eventos': []} if novo_ficheiro else json.load(open(FICHEIRO, encoding='utf-8'))
    mudou = []
    for k, f in F.items():
        v = figuras.valor_sesimbra(f)
        if v is None:
            continue
        p = figuras.periodo(f)
        lista = h['figs'].setdefault(k, [])
        if lista and lista[-1]['v'] == v and lista[-1].get('p') == p:
            continue
        if lista and p and any(x.get('p') == p for x in lista):
            # mesmo período com valor revisto pela fonte: substitui, não acrescenta
            for x in lista:
                if x.get('p') == p:
                    x.update({'v': v, 'em': hoje})
        else:
            lista.append({'em': hoje, 'p': p, 'v': v})
    # avisos do RSS: todas as figuras (barras, colunas, linhas, pilhas), por assinatura dos dados
    primeira = 'assin' not in h
    assin = h.setdefault('assin', {})
    sn = h.setdefault('snap', {})
    for k, f in F.items():
        if k not in onde:
            continue
        if k not in sn:  # primeira cópia completa de cada figura (dados atuais)
            sn[k] = [{'em': hoje, 'a': f.get('a', ''), 'u': f.get('u', ''), 'd': f.get('d'), 'ser': f.get('ser'), 'x': f.get('x')}]
        a = json.dumps([f.get('d'), f.get('ser'), f.get('x')], ensure_ascii=False, sort_keys=True)
        if assin.get(k) == a:
            continue
        tipo = 'valor' if k in assin else 'novo'
        assin[k] = a
        # guarda uma cópia completa dos dados de cada versão, para gráficos de variação no futuro
        snaps = h.setdefault('snap', {}).setdefault(k, [])
        snaps.append({'em': hoje, 'a': f.get('a', ''), 'u': f.get('u', ''), 'd': f.get('d'), 'ser': f.get('ser'), 'x': f.get('x')})
        if novo_ficheiro or primeira:
            continue
        mudou.append(k)
        h['eventos'].append({'em': hoje, 'k': k, 'tipo': tipo, 't': figuras.titulo(k, f), 'u': f.get('u', ''), 'pag': onde.get(k, ('', ''))[1]})
    # avisos do RSS: textos revistos nas figuras e frases novas ou revistas em «Outros dados»
    primeira_t = 'assin_t' not in h
    at = h.setdefault('assin_t', {})
    for k, f in F.items():
        if k not in onde:
            continue
        a = json.dumps([f.get('t'), f.get('u'), f.get('n')], ensure_ascii=False)
        antes = at.get(k)
        at[k] = a
        if primeira_t or antes is None or antes == a or k in mudou:
            continue
        mudou.append(k)
        h['eventos'].append({'em': hoje, 'k': k, 'tipo': 'revisto', 't': figuras.titulo(k, f), 'u': f.get('u', ''), 'pag': onde.get(k, ('', ''))[1]})
    primeira_o = 'outros' not in h
    ou = h.setdefault('outros', {})
    for pid, (nome, frases) in _outros().items():
        antes = set(ou.get(pid) or [])
        ou[pid] = frases
        if primeira_o:
            continue
        for fr in frases:
            if fr not in antes:
                mudou.append('outros:' + pid)
                h['eventos'].append({'em': hoje, 'k': '', 'tipo': 'texto', 't': f'Texto novo ou revisto na página {nome}', 'u': fr, 'pag': nome, 'pid': pid})
    if novo_ficheiro:
        h['eventos'].append({'em': hoje, 'k': '', 't': 'O observatório passa a guardar o histórico dos dados',
                             'u': f'Ficam registados os valores de {len(h["figs"])} indicadores. A partir de agora, cada valor novo fica guardado ao lado dos anteriores.', 'pag': ''})
    h['eventos'] = h['eventos'][-200:]
    json.dump(h, open(FICHEIRO, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return mudou


if __name__ == '__main__':
    m = atualizar()
    print('Histórico: ' + (', '.join(m) if m else 'sem valores novos'))
