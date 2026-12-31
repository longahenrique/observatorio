"""Gera o site do observatório (observatorio.henriquelonga.pt) em _site/.

A página vive em prumo/index.html. Este script:
- acrescenta as metas (fora dos motores de pesquisa, partilha, ícones);
- aplica por cima os números atualizados (prumo/dados-auto.json) e o histórico;
- cria as páginas de partilha de cada gráfico (/grafico/<chave>) e o feed RSS (/dados.xml);
- escreve uma cópia da página por tema (/habitacao, /saude, ...), para o servidor responder com o título certo;
- passa as letras embutidas para ficheiros em /fonts/.

Correr: python3 build.py
"""
import base64
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(AQUI)
SITE = 'https://observatorio.henriquelonga.pt'
SRC = 'prumo'
# Lançamento: mudar para True. Até lá o site fica fora dos motores de pesquisa (noindex),
# mas o robots.txt, o sitemap.xml, os endereços canónicos e o nome do site já são gerados.
INDEXAR = False
NOME = 'Prumo, observatório de políticas públicas de Sesimbra'
OUT = '_site'

shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)

p = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()
# Se o programa principal da página falhar ao arrancar, mostra-se a página «Em manutenção» por cima.
_FIM = "irGrafico();rota();mostraGrafico();document.fonts&&document.fonts.ready.then(fio);"
assert p.count(_FIM) == 1, 'fim do programa principal não encontrado'
p = p.replace(_FIM, _FIM + "window.__prumoOK=1;")
p = p.replace('</head>', '<script>addEventListener("load",function(){setTimeout(function(){if(window.__prumoOK)return;var f=document.createElement("iframe");f.src="/manutencao";f.title="Em manutenção";f.style.cssText="position:fixed;inset:0;width:100%;height:100%;border:0;z-index:2147483647;background:#F6D55C";document.body.appendChild(f);document.documentElement.style.overflow="hidden"},300)})</script>\n</head>', 1)
p = re.sub(r'<meta name="(?:robots|googlebot)"[^>]*>\n?', '', p)
p = re.sub(r'<link rel="canonical"[^>]*>\n?', '', p)
p = re.sub(r'<meta (?:property="og:[^"]*"|name="twitter:[^"]*")[^>]*>\n?', '', p)
p = re.sub(r'<meta name="theme-color"[^>]*>\n?', '', p)

# ícones, manifesto e ficheiros para descarregar
for f in ('prumo-apple-touch.png', 'prumo-icon-48.png', 'prumo-icon-192.png', 'prumo-icon-512.png', 'prumo.webmanifest', 'prumo-imprensa.zip'):
    if os.path.isfile(os.path.join(SRC, f)):
        shutil.copy(os.path.join(SRC, f), os.path.join(OUT, f))
shutil.copy(os.path.join(SRC, 'prumo-icon-48.png'), os.path.join(OUT, 'favicon.png'))
ic = ('<link rel="icon" type="image/png" sizes="48x48" href="/prumo-icon-48.png"><link rel="icon" type="image/png" sizes="192x192" href="/prumo-icon-192.png">'
      '<link rel="apple-touch-icon" href="/prumo-apple-touch.png"><link rel="manifest" href="/prumo.webmanifest">'
      '<meta name="apple-mobile-web-app-title" content="Observatório"><meta name="application-name" content="Observatório">')
og = ''
if os.path.isfile(os.path.join(SRC, 'partilha.jpg')):
    shutil.copy(os.path.join(SRC, 'partilha.jpg'), os.path.join(OUT, 'partilha.jpg'))
    og = ('<meta property="og:type" content="website"><meta property="og:url" content="' + SITE + '/">'
          '<meta property="og:title" content="Prumo · Observatório de políticas públicas de Sesimbra">'
          '<meta property="og:description" content="Os números do concelho de Sesimbra num só sítio: habitação, saúde, emprego, contas da câmara e investimentos previstos, sempre com a fonte oficial.">'
          '<meta property="og:image" content="' + SITE + '/partilha.jpg?v=' + str(os.path.getsize(os.path.join(SRC, 'partilha.jpg'))) + '"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
          '<meta property="og:image:alt" content="Prumo, observatório de políticas públicas de Sesimbra"><meta property="og:locale" content="pt_PT">'
          '<meta name="twitter:card" content="summary_large_image">')
# nome do site e logótipo para os resultados do Google (dados estruturados)
ld = json.dumps({'@context': 'https://schema.org', '@graph': [
    {'@type': 'WebSite', '@id': SITE + '/#site', 'url': SITE + '/', 'name': NOME, 'alternateName': ['Prumo', 'Observatório de Sesimbra'], 'inLanguage': 'pt-PT'},
    {'@type': 'Organization', '@id': SITE + '/#prumo', 'name': NOME, 'url': SITE + '/', 'logo': SITE + '/prumo-icon-512.png'}]}, ensure_ascii=False)
hd = (('' if INDEXAR else '<meta name="robots" content="noindex,nofollow,noarchive,nosnippet,noimageindex">\n')
      + '<meta name="referrer" content="no-referrer">' + og + ic
      + '<link rel="canonical" href="' + SITE + '/">'
      + '<script type="application/ld+json">' + ld.replace('</', '<\\/') + '</script>')
if '<meta charset="utf-8">' in p:
    p = p.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + hd, 1)
else:
    p = p.replace('<head>', '<head>\n<meta charset="utf-8">\n' + hd, 1)

# números atualizados todos os meses (prumo/atualizar.py): ficam por cima dos do index.html
pa = os.path.join(SRC, 'dados-auto.json')
if os.path.isfile(pa):
    try:
        auto = json.load(open(pa, encoding='utf-8'))
        marca = '/* ---------- FIM DOS DADOS ---------- */'
        if auto.get('figs') and marca in p:
            js = 'for(const [k,v] of Object.entries(' + json.dumps(auto['figs'], ensure_ascii=False).replace('</', '<\\/') + '))if(F[k])Object.assign(F[k],v);\n'
            p = p.replace(marca, marca + '\n' + js, 1)
        if auto.get('mes'):
            p = re.sub(r'Dados atualizados: [a-zçãé]+ de \d{4}\.', 'Dados atualizados: ' + auto['mes'] + '.', p)
    except Exception as e:
        print('Aviso: dados-auto.json ignorado:', e)

# histórico, contratos dos projetos, páginas de partilha e feed RSS
sys.path.insert(0, os.path.join(AQUI, SRC))
import publicar  # noqa: E402
p = publicar.gerar(p, OUT, SITE)
p = re.sub(r'(<span class="ano-atual">)\d{4}(</span>)', lambda m: m.group(1) + str(datetime.date.today().year) + m.group(2), p)

# letras embutidas passam a ficheiros em /fonts/ (o navegador guarda-as em cache)
os.makedirs(os.path.join(OUT, 'fonts'), exist_ok=True)
def _letra(m):
    b = base64.b64decode(m.group(1))
    n = 'letra-' + hashlib.sha1(b).hexdigest()[:10] + '.woff2'
    f = os.path.join(OUT, 'fonts', n)
    if not os.path.isfile(f):
        open(f, 'wb').write(b)
    return 'url(/fonts/' + n + ')'
p = re.sub(r'url\(data:font/woff2;base64,([A-Za-z0-9+/=]+)\)', _letra, p)

open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(p)
# endereços desconhecidos abrem a página inicial (o próprio script mostra a página certa)
open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8').write(p)

# uma cópia por página temática, com título próprio
n = 0
paginas = []
for m in re.finditer(r'<section class="pagina" id="p-([a-z-]+)" data-t="([^"]+)"', p):
    pid, nome = m.group(1), m.group(2)
    if pid == 'inicio':
        continue
    q = re.sub(r'<title>[^<]*</title>', '<title>' + html.escape(nome) + ' · Observatório de políticas públicas de Sesimbra</title>', p, count=1)
    q = q.replace('<link rel="canonical" href="' + SITE + '/">', '<link rel="canonical" href="' + SITE + '/' + pid + '">', 1)
    paginas.append(pid)
    q = q.replace('<meta property="og:url" content="' + SITE + '/">', '<meta property="og:url" content="' + SITE + '/' + pid + '">', 1)
    q = q.replace('<meta property="og:title" content="Prumo · Observatório de políticas públicas de Sesimbra">', '<meta property="og:title" content="' + html.escape(nome) + ' · Prumo, observatório de políticas públicas de Sesimbra">', 1)
    open(os.path.join(OUT, pid + '.html'), 'w', encoding='utf-8').write(q)
    n += 1

# 404.html não deve dizer que é a página inicial
open(os.path.join(OUT, '404.html'), 'w', encoding='utf-8').write(p.replace('<link rel="canonical" href="' + SITE + '/">', '', 1))
hoje = datetime.date.today().isoformat()
fora = {'falta', 'sugerir'}  # páginas fora do menu ou sem dados
urls = [SITE + '/'] + [SITE + '/' + x for x in paginas if x not in fora]
open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join('  <url><loc>' + u + '</loc><lastmod>' + hoje + '</lastmod></url>\n' for u in urls) + '</urlset>\n')
open(os.path.join(OUT, 'robots.txt'), 'w').write('User-agent: *\nAllow: /\n\nSitemap: ' + SITE + '/sitemap.xml\n')
open(os.path.join(OUT, 'CNAME'), 'w').write('observatorio.henriquelonga.pt\n')
open(os.path.join(OUT, '.nojekyll'), 'w').close()
# Página «Em manutenção»: sempre em /manutencao. Com o ficheiro MANUTENCAO na raiz do repositório,
# passa a ocupar todas as páginas do site. Apagar o ficheiro volta a pôr tudo como estava.
_man = open(os.path.join(SRC, 'manutencao.html'), encoding='utf-8').read()
open(os.path.join(OUT, 'manutencao.html'), 'w', encoding='utf-8').write(_man)
if os.path.isfile('MANUTENCAO'):
    _sem = re.sub(r'<meta name="robots"[^>]*>', '', _man)
    for _r, _ds, _fs in os.walk(OUT):
        for _f in _fs:
            if _f.endswith('.html') and not (_r == OUT and _f == 'manutencao.html'):
                open(os.path.join(_r, _f), 'w', encoding='utf-8').write(_sem)
    print('MANUTENÇÃO: o site mostra a página «Em manutenção»')
print(f'Observatório gerado em {OUT}/ com {n} páginas temáticas')
