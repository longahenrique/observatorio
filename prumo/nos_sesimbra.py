#!/usr/bin/env python3
"""Ocorrências por resolver na aplicação Nós Sesimbra, por tema e por freguesia.

A aplicação só mostra as ocorrências por resolver (as resolvidas saem do mapa). Este script guarda,
em prumo/nos-sesimbra.json, uma contagem por categoria e por freguesia de cada consulta, e compara-a
com a consulta anterior para encontrar variações acentuadas.

Uso:
  python3 prumo/nos_sesimbra.py --js
      escreve o código a correr no navegador, numa página de online.infracontrol.com
      (https://online.infracontrol.com/Public/IssueForm/236/Default). O código lê a lista pública
      de ocorrências, vai buscar a categoria de cada uma, atribui a freguesia com os limites oficiais
      da CAOP (Direção-Geral do Território) e deixa o resultado em window.PRUMO_NOS (texto JSON).
  python3 prumo/nos_sesimbra.py --novo ficheiro.json
      junta ao histórico a consulta guardada em ficheiro.json (o texto de window.PRUMO_NOS)
      e imprime o resumo, as variações acentuadas e os valores para o gráfico.
  python3 prumo/nos_sesimbra.py
      só imprime o resumo e as variações da última consulta.
"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
FICHEIRO = os.path.join(AQUI, 'nos-sesimbra.json')
FREGUESIAS = ['Castelo', 'Quinta do Conde', 'Santiago']
TEMAS = [('viaturas', 'Viaturas abandonadas'), ('arvores', 'Árvores em risco ou caídas'),
         ('escolas', 'Escolas e jardins de infância'), ('agua', 'Água: roturas, fugas e pressão'),
         ('terrenos', 'Limpeza de terrenos'), ('lagarta', 'Lagarta do pinheiro'), ('outros', 'Outros temas')]
# Variação acentuada: pelo menos o dobro (ou metade) e uma diferença de pelo menos MIN_DIF ocorrências.
MIN_DIF = 5


def tema(cat):
    """Mesmas regras do gráfico «nossesimbra». Não mudar sem refazer o histórico, senão os meses deixam de ser comparáveis."""
    c = (cat or '').split(':')[0].strip()
    if c == 'Viaturas abandonadas':
        return 'viaturas'
    if c.startswith('Avaliação Árvores em Risco') or c.startswith('Queda de Árvores'):
        return 'arvores'
    if c.startswith('DA_'):
        return 'agua'
    if c.startswith(('Jardins-de-infância', 'Escola', 'JI ')) or c == 'Teófilo de Braga':
        return 'escolas'
    if 'Terrenos' in c:
        return 'terrenos'
    if c.startswith('Lagarta'):
        return 'lagarta'
    return 'outros'


def agrega(cat_freg):
    tf = {}
    for cat, por in cat_freg.items():
        t = tema(cat)
        for f, n in por.items():
            tf.setdefault(f, {}).setdefault(t, 0)
            tf[f][t] += n
    return tf


def soma(d):
    return sum(d.values()) if d else 0


def acentuada(a, b):
    if a == 0:
        return b >= MIN_DIF
    return (b >= 2 * a or b * 2 <= a) and abs(b - a) >= MIN_DIF


def resumo(h):
    datas = sorted(h['consultas'])
    if not datas:
        print('Sem consultas guardadas.')
        return
    d = datas[-1]
    c = h['consultas'][d]
    tf = c['tema_freg']
    total = c['total']
    print(f'Consulta de {d}: {total} ocorrências por resolver.')
    for f in FREGUESIAS + ['fora']:
        if f in tf:
            print(f'  {f}: {soma(tf[f])} ' + ', '.join(f'{nome} {tf[f].get(k, 0)}' for k, nome in TEMAS if tf[f].get(k)))
    print('Valores para o gráfico (tema, total do concelho):')
    for k, nome in TEMAS:
        print(f"  ['{nome}',{sum(tf[f].get(k, 0) for f in tf)}]")
    if len(datas) < 2:
        print('Ainda não há consulta anterior para comparar.')
        return
    a = h['consultas'][datas[-2]]
    ta = a['tema_freg']
    print(f'Comparação com {datas[-2]} ({a["total"]} ocorrências):')
    alertas = []
    for f in FREGUESIAS:
        va, vb = soma(ta.get(f, {})), soma(tf.get(f, {}))
        if acentuada(va, vb):
            alertas.append(f'{f}, todas as ocorrências: {va} para {vb}')
        for k, nome in TEMAS:
            va, vb = ta.get(f, {}).get(k, 0), tf.get(f, {}).get(k, 0)
            if acentuada(va, vb):
                alertas.append(f'{f}, {nome}: {va} para {vb}')
    for cat in sorted(set(a['cat_freg']) | set(c['cat_freg'])):
        for f in FREGUESIAS:
            va, vb = a['cat_freg'].get(cat, {}).get(f, 0), c['cat_freg'].get(cat, {}).get(f, 0)
            if acentuada(va, vb):
                alertas.append(f'{f}, categoria «{cat}»: {va} para {vb}')
    if alertas:
        print('VARIAÇÕES ACENTUADAS (pelo menos o dobro ou metade, com diferença de 5 ou mais):')
        for x in alertas:
            print('  - ' + x)
    else:
        print('Sem variações acentuadas.')


JS = r"""(async()=>{try{
const sl=ms=>new Promise(r=>setTimeout(r,ms));
const L=await (await fetch('/Public/Issue/ListCoordinateLocations',{method:'POST',headers:{'Content-Type':'application/json; charset=utf-8'},body:JSON.stringify({filterStatus:null,listFilter:null,systemName:'CM Sesimbra',viewName:null,excludeCategories:null,issueFormId:646,issueFormCategoryId:null,excludeIssueId:null,issueSearchParameters:null})})).json();
const cat={};for(let i=0;i<L.length;i+=20){const d=await $.post('/Public/Issue/ListMarkerLocations',{lastUpdate:'',ids:L.slice(i,i+20).map(x=>x.Id),issueFormId:646,systemName:'CM Sesimbra',iconColor:''});d.data.forEach(x=>cat[x.Id]=x.Title);await sl(300)}
const u='https://geo2.dgterritorio.gov.pt/geoserver/caop_continente/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=caop_continente:cont_freguesias&outputFormat=application/json&srsName=EPSG:4326&CQL_FILTER='+encodeURIComponent("municipio='Sesimbra'");
const G=await (await fetch(u)).json();
const inR=(x,y,r)=>{let c=false;for(let i=0,j=r.length-1;i<r.length;j=i++){const xi=r[i][0],yi=r[i][1],xj=r[j][0],yj=r[j][1];if(((yi>y)!=(yj>y))&&(x<(xj-xi)*(y-yi)/(yj-yi)+xi))c=!c}return c};
const inP=(x,y,mp)=>mp.some(p=>inR(x,y,p[0])&&!p.slice(1).some(h=>inR(x,y,h)));
const nome={'Quinta do Conde':'Quinta do Conde','Sesimbra (Santiago)':'Santiago','Sesimbra (Castelo)':'Castelo'};
const cf={};L.forEach(x=>{const f=G.features.find(f=>inP(x.Co.Y,x.Co.X,f.geometry.coordinates));const fr=f?nome[f.properties.freguesia]:'fora';const t=cat[x.Id]||'sem categoria';cf[t]=cf[t]||{};cf[t][fr]=(cf[t][fr]||0)+1});
window.PRUMO_NOS=JSON.stringify({data:new Date().toISOString().slice(0,10),total:L.length,cat_freg:cf});
}catch(e){window.PRUMO_NOS='ERRO '+e}})()"""


def main():
    h = json.load(open(FICHEIRO, encoding='utf-8')) if os.path.isfile(FICHEIRO) else {
        'fonte': 'Câmara Municipal de Sesimbra, aplicação Nós Sesimbra, mapa público de ocorrências por resolver',
        'freguesias': 'limites oficiais da CAOP, Direção-Geral do Território', 'consultas': {}}
    if '--js' in sys.argv:
        print(JS)
        return
    if '--novo' in sys.argv:
        n = json.load(open(sys.argv[sys.argv.index('--novo') + 1], encoding='utf-8'))
        if isinstance(n, str):
            n = json.loads(n)
        cf = n['cat_freg']
        total = sum(soma(v) for v in cf.values())
        if n.get('total') not in (None, total):
            sys.exit(f'Total inconsistente: {n.get("total")} na lista e {total} nas categorias')
        h['consultas'][n['data']] = {'total': total, 'tema_freg': agrega(cf), 'cat_freg': cf}
        json.dump(h, open(FICHEIRO, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    resumo(h)


if __name__ == '__main__':
    main()
