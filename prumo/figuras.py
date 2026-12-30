"""Lê as figuras (o objeto F) do index.html do Prumo, com os valores de dados-auto.json por cima.

Usa o Node para avaliar o bloco de dados tal como o navegador o faria.
Devolve um dicionário {chave: figura} e a página onde cada figura aparece.
"""
import json
import os
import re
import shutil
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
MARCA = '/* ---------- FIM DOS DADOS ---------- */'


def bloco_js(html):
    i = html.find('const F=')
    j = html.find(MARCA)
    k = html.rfind('<script>', 0, i)
    if i < 0 or j < 0 or k < 0:
        raise ValueError('bloco de dados não encontrado')
    pre = html[k + len('<script>'):i]
    pre = re.sub(r'^const \$=.*$', 'const $=()=>null,$$=()=>[];', pre, count=1, flags=re.M)
    return pre + html[i:j]


def carregar(html=None, auto=None):
    if html is None:
        html = open(os.path.join(AQUI, 'index.html'), encoding='utf-8').read()
    if auto is None:
        p = os.path.join(AQUI, 'dados-auto.json')
        auto = json.load(open(p, encoding='utf-8')) if os.path.isfile(p) else {}
    node = shutil.which('node')
    if not node:
        raise RuntimeError('o Node não está instalado')
    js = bloco_js(html) + '\nconst AUTO=' + json.dumps(auto.get('figs') or {}, ensure_ascii=False) + ';for(const [k,v] of Object.entries(AUTO))if(F[k])Object.assign(F[k],v);\n'
    m = re.search(r'^for\(const f of Object\.values\(F\)\)if\(f\.rk\).*$', html, re.M)
    if m:
        js += m.group(0) + '\n'
    js += 'const OB=(typeof OBRAS!=="undefined")?OBRAS:[];process.stdout.write(JSON.stringify({F,OBRAS:OB}));'
    r = subprocess.run([node, '-e', js], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    out = json.loads(r.stdout)
    F = out['F']
    # página de cada figura
    paginas = {}
    for m in re.finditer(r'<section class="pagina" id="p-([a-z-]+)"[^>]*data-t="([^"]*)"', html):
        paginas[m.start()] = (m.group(1), m.group(2))
    pos = sorted(paginas)
    onde = {}
    for m in re.finditer(r'data-fig="(\w+)"', html):
        k = m.group(1)
        if k in onde:
            continue
        ant = [p for p in pos if p < m.start()]
        if ant:
            onde[k] = paginas[ant[-1]]
    return F, onde, out['OBRAS']


def titulo(k, f):
    """Título que aparece no site (as figuras de comparação calculam o título no navegador)."""
    if f.get('t'):
        return f['t']
    return f.get('u', k)


def valor_sesimbra(f):
    """Valor de Sesimbra numa figura de barras: a linha «Sesimbra» ou, se não houver, a primeira."""
    d = f.get('d')
    if not isinstance(d, list) or not d:
        return None
    pares = [x for x in d if isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], (int, float))]
    if len(pares) != len(d):
        return None
    # séries por ano ou por mês já mostram a evolução
    if all(re.fullmatch(r"\d{4}|[a-z]{3}|\d{4}, \d\.º trimestre", x[0]) for x in pares):
        return None
    for n, v in pares:
        if n.startswith('Sesimbra'):
            return v
    # rótulos como «1.º ciclo, Sesimbra»: há vários valores de Sesimbra, nenhum representa a figura
    if sum(1 for n, _ in pares if n.endswith(', Sesimbra')) > 1:
        return None
    return pares[0][1]


def periodo(f):
    u = f.get('u') or ''
    m = re.search(r', ((?:\d\.º trimestre de |[A-Za-zç]+ de |[A-Za-zç]+ )?\d{4}(?:[–-]\d{2,4})?)\s*$', u)
    return m.group(1) if m else None
