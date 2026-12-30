"""Partes do Prumo geradas no build (chamado pelo build.py).

- junta o histórico (historico.json) e os contratos dos projetos (dados-auto.json) à página;
- cria uma página de partilha por gráfico em /grafico/<chave>, com imagem própria;
- cria o feed RSS dos dados novos em /dados.xml.
Tudo fica fora do Google (noindex) e fora do sitemap.
"""
import datetime
import email.utils
import html as H
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import figuras  # noqa: E402

AMARELO = (246, 213, 92)
CINZA = (163, 180, 188)
TINTA2 = (74, 84, 89)
LETRA = os.path.join(AQUI, 'fonts', 'sofia-sans-variavel.woff2')
LETRA_C = os.path.join(AQUI, 'fonts', 'sofia-sans-condensed-variavel.woff2')


def _fmt(v, dec=0, suf=''):
    s = f'{v:,.{dec}f}'.replace(',', '\u00a0').replace('.', ',')
    return s + (suf or '')


def _letra(caminho, tam, peso):
    from PIL import ImageFont
    try:
        f = ImageFont.truetype(caminho, tam, layout_engine=ImageFont.Layout.BASIC)  # o RAQM deixa buracos entre letras em tamanhos pequenos
        try:
            f.set_variation_by_name(peso)
        except Exception:
            pass
        return f
    except Exception:
        try:
            return ImageFont.truetype('DejaVuSans-Bold.ttf' if peso in ('Bold', 'ExtraBold') else 'DejaVuSans.ttf', tam)
        except Exception:
            return ImageFont.load_default()


def _quebra(d, txt, f, larg, maxl):
    linhas, atual = [], ''
    for w in txt.split():
        t = (atual + ' ' + w).strip()
        if d.textlength(t, font=f) <= larg:
            atual = t
        else:
            if atual:
                linhas.append(atual)
            atual = w
    if atual:
        linhas.append(atual)
    if len(linhas) > maxl:
        linhas = linhas[:maxl]
        while d.textlength(linhas[-1] + '…', font=f) > larg and ' ' in linhas[-1]:
            linhas[-1] = linhas[-1].rsplit(' ', 1)[0]
        linhas[-1] += '…'
    return linhas


AZUL = (11, 106, 156)
MARCA_PNG = os.path.join(AQUI, 'marca-partilha.png')
X0, X1, COL = 330, 1140, 270   # área do gráfico e largura da coluna amarela


def _hex(c):
    c = c.lstrip('#')
    if len(c) == 3:
        c = ''.join(x * 2 for x in c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _v(v, f, suf=True):
    return _fmt(v, f.get('dec', 0), f.get('suf', '') if suf else '').replace('\u202f', ' ')


def _barras(d, f, dd, y, livre):
    eu = f.get('eu') or ['Sesimbra']
    e_ = lambda nome: nome in eu or (not f.get('eu') and str(nome).startswith('Sesimbra'))
    n = min(len(dd), max(2, livre // 26))
    linhas = dd[:n]
    if n < len(dd) and not any(e_(x[0]) for x in linhas):
        alvo = [x for x in dd if e_(x[0])]
        if alvo:
            linhas = dd[:n - 1] + alvo[:1]
    h = min(42, livre // max(len(linhas), 1))
    tl = max(15, min(23, h - 7))
    fl, flb = _letra(LETRA, tl, 'Regular'), _letra(LETRA, tl, 'Bold')
    larg_l = min(300, max(d.textlength(str(x[0]), font=flb) for x in linhas) + 10)
    m = max(abs(x[1]) for x in linhas) or 1
    xb, xmax = X0 + larg_l + 12, X1 - 140
    for nome, v in linhas:
        e = e_(nome)
        nome_c = str(nome)
        while d.textlength(nome_c, font=flb if e else fl) > larg_l and len(nome_c) > 4:
            nome_c = nome_c[:-2].rstrip() + '…'
        d.text((X0, y + (h - tl) / 2 - 2), nome_c, font=flb if e else fl, fill='black')
        bw = max(3, int((xmax - xb) * abs(v) / m))
        d.rectangle([xb, y + 5, xb + bw, y + h - 5], fill=AMARELO if e else CINZA)
        d.text((xb + bw + 10, y + (h - tl) / 2 - 2), _v(v, f), font=flb if e else fl, fill='black')
        y += h


def _colunas(d, f, dd, y, livre):
    n = len(dd)
    fl, flb = _letra(LETRA, 19, 'Regular'), _letra(LETRA, 19, 'Bold')
    base, topo = y + livre - 28, y + 28
    m = max(x[1] for x in dd) or 1
    passo = (X1 - X0) / n
    larg = min(80, passo * 0.62)
    for i, (nome, v) in enumerate(dd):
        cx = X0 + passo * (i + 0.5)
        hh = max(2, (base - topo) * v / m)
        d.rectangle([cx - larg / 2, base - hh, cx + larg / 2, base], fill=AZUL)
        if n <= 14:
            t = _v(v, f, False)
            d.text((cx - d.textlength(t, font=flb) / 2, base - hh - 24), t, font=flb, fill='black')
        if n <= 14 or i % max(1, n // 8) == 0 or i == n - 1:
            d.text((cx - d.textlength(str(nome), font=fl) / 2, base + 5), str(nome), font=fl, fill=TINTA2)
    d.line([(X0, base), (X1, base)], fill='black', width=2)


def _linha(d, f, y, livre):
    ser, xs = f['ser'], f.get('x') or []
    vals = [v for s_ in ser for v in s_[2] if isinstance(v, (int, float))]
    if not vals:
        return
    lo, hi = min(vals), max(vals)
    lo = 0 if 0 < lo < hi * 0.35 else lo * 0.95
    fl, flb = _letra(LETRA, 19, 'Regular'), _letra(LETRA, 21, 'Bold')
    x1 = X1 - 120
    topo, base = y + 14, y + livre - 32
    for s_ in ser:
        nome, cor, v = s_[0], _hex(s_[1]), s_[2]
        pts = [(X0 + (x1 - X0) * i / max(1, len(v) - 1), base - (base - topo) * (val - lo) / ((hi - lo) or 1)) for i, val in enumerate(v)]
        d.line(pts, fill=cor, width=5, joint='curve')
        ex, ey = pts[-1]
        d.ellipse([ex - 6, ey - 6, ex + 6, ey + 6], fill=cor)
        d.text((ex + 12, ey - 26), nome, font=fl, fill=cor)
        d.text((ex + 12, ey - 4), _v(v[-1], f), font=flb, fill='black')
    d.line([(X0, base), (x1, base)], fill='black', width=2)
    if xs:
        d.text((X0, base + 5), str(xs[0]), font=fl, fill=TINTA2)
        d.text((x1 - d.textlength(str(xs[-1]), font=fl), base + 5), str(xs[-1]), font=fl, fill=TINTA2)


def _pilha(d, f, dd, y, livre):
    ser = f['ser']
    fl, flb = _letra(LETRA, 19, 'Regular'), _letra(LETRA, 19, 'Bold')
    lx = X0
    for nome, cor, _ in ser:
        d.rectangle([lx, y + 4, lx + 17, y + 21], fill=_hex(cor))
        d.text((lx + 24, y + 1), nome, font=fl, fill='black')
        lx += 24 + d.textlength(nome, font=fl) + 26
    y += 38
    h = min(46, (livre - 38) // max(len(dd), 1))
    larg_l = max(d.textlength(str(x[0]), font=flb) for x in dd) + 14
    xb = X0 + larg_l
    for nome, partes in dd:
        tot = sum(partes) or 1
        d.text((X0, y + h / 2 - 12), str(nome), font=flb, fill='black')
        x = xb
        for (sn, cor, fg), v in zip(ser, partes):
            w = (X1 - xb) * v / tot
            d.rectangle([x, y + 5, x + w, y + h - 5], fill=_hex(cor))
            t = str(round(100 * v / tot)) + ' %'
            if w > d.textlength(t, font=fl) + 12:
                d.text((x + 7, y + h / 2 - 12), t, font=fl, fill=_hex(fg))
            x += w
        y += h


def imagem(f, titulo, destino):
    from PIL import Image, ImageDraw
    W, Hh = 1200, 630
    im = Image.new('RGB', (W, Hh), 'white')
    d = ImageDraw.Draw(im)
    # coluna amarela com a marca (palavra, fio e peso), como o menu do site
    d.rectangle([0, 0, COL, Hh], fill=AMARELO)
    try:
        mk = Image.open(MARCA_PNG).convert('RGBA')   # a palavra «prumo» (viewBox -20 -560 2863 800, 600 px de largura)
        lw = COL - 60
        k = lw / mk.width
        mk = mk.resize((lw, round(mk.height * k)), Image.LANCZOS)
        mx, my = 32, 40
        u = 600 / 2863 * k                      # píxeis por unidade do desenho original
        cx = mx + (122 + 20) * u                 # centro do fio, como no logótipo
        fio = max(4, 44 * u)
        y_gota = Hh - 150
        d.rectangle([cx - fio / 2, my + (150 + 560) * u, cx + fio / 2, y_gota + 4], fill='black')
        g = 16.8 * u                             # a gota: M8 0C5 7 0 12 0 19a8 8 0 0 0 16 0C16 12 11 7 8 0z
        def bz(p0, p1, p2, p3, n=24):
            return [((1-t)**3*p0[0]+3*(1-t)**2*t*p1[0]+3*(1-t)*t*t*p2[0]+t**3*p3[0], (1-t)**3*p0[1]+3*(1-t)**2*t*p1[1]+3*(1-t)*t*t*p2[1]+t**3*p3[1]) for t in [i/n for i in range(n+1)]]
        import math
        pts = bz((8, 0), (5, 7), (0, 12), (0, 19)) + [(8 - 8 * math.cos(a), 19 + 8 * math.sin(a)) for a in [i * math.pi / 24 for i in range(25)]] + bz((16, 19), (16, 12), (11, 7), (8, 0))
        d.polygon([(cx + (x - 8) * g, y_gota + y * g) for x, y in pts], fill='black')
        im.paste(mk, (mx, my), mk)
        fd = _letra(LETRA, 21, 'Medium')
        for i, l in enumerate(['Observatório de', 'políticas públicas', 'de Sesimbra']):
            d.text((cx + 26, my + mk.height + 34 + i * 27), l, font=fd, fill='black')
    except Exception as e:
        print('Aviso: marca', e)
        d.text((40, 40), 'prumo', font=_letra(LETRA, 60, 'ExtraBold'), fill='black')
    fu_ = _letra(LETRA, 19, 'Bold')
    d.text((40, Hh - 48), 'observatorio.', font=fu_, fill='black')
    d.text((40, Hh - 26 - 1), 'henriquelonga.pt', font=fu_, fill='black')
    # título, unidade e gráfico
    ft = _letra(LETRA, 42, 'Bold')
    y = 40
    for l in _quebra(d, titulo, ft, X1 - X0, 3):
        d.text((X0, y), l, font=ft, fill='black')
        y += 50
    fu = _letra(LETRA, 21, 'Regular')
    for l in _quebra(d, f.get('u', ''), fu, X1 - X0, 2):
        d.text((X0, y + 6), l, font=fu, fill=TINTA2)
        y += 28
    y += 26
    livre = Hh - 70 - y
    dd = f.get('d')
    pares = isinstance(dd, list) and dd and all(isinstance(x, list) and len(x) == 2 and isinstance(x[1], (int, float)) for x in dd)
    if pares and f.get('tipo') == 'colunas':
        _colunas(d, f, dd, y, livre)
    elif f.get('tipo') == 'linha' and f.get('ser'):
        _linha(d, f, y, livre)
    elif f.get('tipo') == 'pilha' and f.get('ser') and isinstance(dd, list):
        _pilha(d, f, dd, y, livre)
    elif pares:
        _barras(d, f, dd, y, livre)
    fs = _letra(LETRA, 18, 'Regular')
    fonte = re.sub('<[^>]+>', '', f.get('s', '') or '')
    if fonte:
        d.text((X0, Hh - 42), _quebra(d, 'Fonte: ' + fonte, fs, X1 - X0, 1)[0], font=fs, fill=TINTA2)
    im.save(destino, 'JPEG', quality=86, optimize=True)


def _gid(ev):
    """Sufixo do guid: vazio nos avisos antigos, para não os repetir nos leitores de RSS."""
    t = ev.get('tipo')
    if t in (None, 'valor'):
        return ''
    if t == 'resumo':
        return '-resumo-' + ev['mes']
    return '-' + t


def _hist_js(h):
    out = {}
    for k, lista in (h.get('figs') or {}).items():
        if len(lista) < 2:
            continue
        out[k] = [[x.get('p') or ('registado em ' + '/'.join(reversed(x['em'][:7].split('-')))), x['v']] for x in lista]
    return out


def gerar(pagina, site_dir, SITE):
    """Recebe o HTML final da página e devolve-o com o histórico e os contratos. Escreve as páginas de partilha e o feed."""
    hist = {}
    p = os.path.join(AQUI, 'historico.json')
    if os.path.isfile(p):
        hist = json.load(open(p, encoding='utf-8'))
    hj = _hist_js(hist)
    if hj and 'const HIST={};' in pagina:
        pagina = pagina.replace('const HIST={};', 'const HIST=' + json.dumps(hj, ensure_ascii=False).replace('</', '<\\/') + ';', 1)
    pa = os.path.join(AQUI, 'dados-auto.json')
    auto = json.load(open(pa, encoding='utf-8')) if os.path.isfile(pa) else {}
    if auto.get('obras') and figuras.MARCA in pagina:
        js = 'for(const o of OBRAS){const c=' + json.dumps(auto['obras'], ensure_ascii=False).replace('</', '<\\/') + '[o.id];if(c)o.c=c}'
        if auto.get('obras_a'):
            js += ';OBRAS_A=' + json.dumps(auto['obras_a'])
        pagina = pagina.replace(figuras.MARCA, figuras.MARCA + '\n' + js + ';\n', 1)
        pagina = pagina.replace('const OBRAS_A=', 'let OBRAS_A=', 1)

    # páginas de partilha
    try:
        F, onde, _ = figuras.carregar(auto=auto)
    except Exception as e:
        print('Aviso: páginas de partilha do observatório não geradas:', e)
        F, onde = {}, {}
    pasta = os.path.join(site_dir, 'grafico')
    os.makedirs(pasta, exist_ok=True)
    n = 0
    for k, f in F.items():
        if k not in onde:
            continue
        tit = figuras.titulo(k, f)
        if not f.get('t') and onde[k][0] == 'comparar':
            tit = 'Comparar na Península: ' + f.get('u', '')
        img = ''
        try:
            imagem(f, tit, os.path.join(pasta, k + '.jpg'))
            img = f'{SITE}/grafico/{k}.jpg?v={os.path.getsize(os.path.join(pasta, k + ".jpg"))}'
        except Exception as e:
            print('Aviso: imagem de', k, e)
        alvo = f'/?g={k}'
        desc = (f.get('u', '') + '. ' + onde[k][1] + ', no Prumo, observatório de políticas públicas de Sesimbra.').strip()
        og = (f'<meta property="og:type" content="article"><meta property="og:url" content="{SITE}/grafico/{k}">'
              f'<meta property="og:title" content="{H.escape(tit)}"><meta property="og:description" content="{H.escape(desc)}">'
              f'<meta property="og:locale" content="pt_PT"><meta property="og:site_name" content="Prumo">')
        if img:
            og += (f'<meta property="og:image" content="{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
                   f'<meta property="og:image:alt" content="{H.escape(tit)}"><meta name="twitter:card" content="summary_large_image">')
        doc = ('<!doctype html><html lang="pt-PT"><head><meta charset="utf-8">'
               '<meta name="robots" content="noindex,nofollow,noarchive,nosnippet,noimageindex"><meta name="referrer" content="no-referrer">'
               f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{H.escape(tit)} · Prumo</title>{og}'
               f'<meta http-equiv="refresh" content="0;url={alvo}"><script>location.replace("{alvo}")</script></head>'
               f'<body><p><a href="{alvo}">{H.escape(tit)}</a></p></body></html>')
        open(os.path.join(pasta, k + '.html'), 'w', encoding='utf-8').write(doc)
        n += 1
    print(f'Observatório: {n} páginas de partilha de gráficos')

    # feed RSS
    itens = []
    MES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
    # textos novos ou revistos e gráficos revistos: um resumo por mês, em vez de um aviso por frase
    resumo = {}
    for ev in hist.get('eventos') or []:
        if ev.get('tipo') in ('texto', 'revisto') and (not ev.get('k') or ev['k'] in onde):
            resumo.setdefault(ev['em'][:7], []).append(ev)
    # só gráficos que estão numa página (figuras retiradas ou guardadas sem lugar não são anunciadas)
    eventos = [ev for ev in (hist.get('eventos') or []) if ev.get('tipo') not in ('texto', 'revisto') and (not ev.get('k') or ev['k'] in onde)]
    for mes, evs in resumo.items():
        ult = max(e['em'] for e in evs)
        paginas = sorted({e.get('pag') or '' for e in evs} - {''})
        linhas = []
        for e in evs:
            if e['tipo'] == 'revisto':
                f = F.get(e['k'])
                linhas.append('Gráfico revisto: ' + (figuras.titulo(e['k'], f) if f else e['t']) + '.')
            else:
                linhas.append(e.get('pag', '') + ': ' + e.get('u', ''))
        a, m = mes.split('-')
        eventos.append({'em': ult, 'k': '', 'tipo': 'resumo', 'mes': mes,
                        't': f'Textos revistos em {MES[int(m) - 1]} de {a}: {len(evs)} alterações' + (' em ' + ', '.join(paginas) if paginas else ''),
                        'u': ' | '.join(linhas)})
    eventos.sort(key=lambda e: e['em'])
    for ev in reversed(eventos):
        dt = datetime.datetime.fromisoformat(ev['em'] + 'T00:00:00+00:00')
        link = f'{SITE}/grafico/{ev["k"]}' if ev.get('k') and ev['k'] in onde else f'{SITE}/'
        k = ev.get('k')
        if ev.get('tipo') == 'resumo':
            tit, desc = ev['t'], ev.get('u', '')
        elif not k:
            tit, desc = ev['t'], ev.get('u', '')
        else:
            tipo = ev.get('tipo')
            if not tipo:  # eventos antigos: novo se for o primeiro registo da figura
                lista = (hist.get('figs') or {}).get(k) or []
                tipo = 'novo' if lista and lista[0].get('em') == ev['em'] else 'valor'
            f = F.get(k)
            tit = {'novo': 'Gráfico novo: ', 'revisto': 'Gráfico revisto: '}.get(tipo, 'Valor novo: ') + (figuras.titulo(k, f) if f else ev['t'])
            desc = (f.get('u', '') if f else ev.get('u', '')) + (f' Página: {ev["pag"]}.' if ev.get('pag') else '')
        itens.append(f'<item><title>{H.escape(tit)}</title><link>{link}</link><guid isPermaLink="false">{("prumo-resumo-" + ev["mes"]) if ev.get("tipo") == "resumo" else ("prumo-" + ev["em"] + "-" + (ev.get("k") or "inicio") + _gid(ev))}</guid>'
                     f'<pubDate>{email.utils.format_datetime(dt)}</pubDate><description>{H.escape(desc)}</description></item>')
    agora = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))
    rss = ('<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
           '<title>Prumo: dados novos</title>'
           f'<link>{SITE}/</link><atom:link href="{SITE}/dados.xml" rel="self" type="application/rss+xml"/>'
           '<description>Valores novos publicados no Prumo, observatório de políticas públicas de Sesimbra.</description>'
           f'<language>pt-PT</language><lastBuildDate>{agora}</lastBuildDate>' + ''.join(itens[:60]) + '</channel></rss>\n')
    open(os.path.join(site_dir, 'dados.xml'), 'w', encoding='utf-8').write(rss)
    return pagina
