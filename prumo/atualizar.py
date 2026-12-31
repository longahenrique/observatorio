#!/usr/bin/env python3
"""Atualiza os números do Prumo a partir da API do INE.

Corre uma vez por mês no GitHub (ver .github/workflows/prumo-dados.yml).
Para cada figura da lista FIGURAS vai buscar o último período publicado,
escreve os valores novos em prumo/dados-auto.json e o build.py
aplica-os por cima dos valores escritos no index.html.

Se uma figura falhar (o INE não responde, mudou o formato, falta um território),
essa figura fica com os valores que tinha e o resto continua.
"""
import json, os, re, sys, time, urllib.request, datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(AQUI, 'index.html')
SAIDA = os.path.join(AQUI, 'dados-auto.json')
API = 'https://www.ine.pt/ine/json_indicador/pindica.jsp?op=2&varcd={}&lang=PT'

# rótulo na figura -> nome do território no INE
T3 = [('Sesimbra', 'Sesimbra'), ('Península de Setúbal', 'Península de Setúbal'), ('Portugal', 'Portugal')]
FREG = {'Quinta do Conde': 'Quinta do Conde', 'Castelo': 'Sesimbra (Castelo)', 'Santiago': 'Sesimbra (Santiago)',
        'Sesimbra (concelho)': 'Sesimbra', 'Península de Setúbal': 'Península de Setúbal', 'Portugal': 'Portugal'}

VZ9 = [(n, n) for n in ['Alcochete', 'Almada', 'Barreiro', 'Moita', 'Montijo', 'Palmela', 'Seixal', 'Sesimbra', 'Setúbal', 'Península de Setúbal', 'Portugal']]

FIGURAS = {
    # figura: código do indicador, linhas (rótulo, território), casas decimais
    'env':     {'c': '0012909', 'l': T3, 'dec': 1},
    'medicos': {'c': '0012837', 'l': T3, 'dec': 1},
    'enf':     {'c': '0012842', 'l': T3, 'dec': 1},
    'ganho':   {'c': '0012653', 'l': T3, 'dec': 2},
    'poder':   {'c': '0014580', 'l': T3, 'dec': 2},
    'lixo':    {'c': '0012765', 'l': T3, 'dec': 0},
    'crime':   {'c': '0012260', 'l': T3, 'dec': 1},
    'rend':    {'c': '0012757', 'l': [(k, FREG[k]) for k in ['Quinta do Conde', 'Castelo', 'Santiago', 'Sesimbra (concelho)', 'Península de Setúbal', 'Portugal']], 'dec': 0},
    'precof':  {'c': '0012234', 'l': [(k, FREG[k]) for k in ['Santiago', 'Quinta do Conde', 'Castelo', 'Península de Setúbal', 'Portugal']], 'dec': 0},
    'renda':   {'c': '0014696', 'l': [(k, FREG[k]) for k in ['Santiago', 'Quinta do Conde', 'Castelo', 'Sesimbra (concelho)', 'Península de Setúbal', 'Portugal']], 'dec': 2},
    'aterro':   {'c': '0012768', 'l': T3, 'dec': 1},
    'seletiva': {'c': '0012766', 'l': T3, 'dec': 0},
    'avaliacao': {'c': '0012248', 'l': T3, 'dec': 0},
    'proprias': {'c': '0013902', 'l': T3, 'dec': 1},
    'pessoal':  {'c': '0013906', 'l': T3, 'dec': 1},
    'rsi':      {'c': '0013420', 'l': T3, 'dec': 1},
    'pensao':   {'c': '0014532', 'l': T3, 'dec': 0},
    'superior': {'c': '0012660', 'l': T3, 'dec': 1},
    'verao':    {'c': '0013313', 'l': T3, 'dec': 1},
    'gini':     {'c': '0012753', 'l': [(k, FREG[k]) for k in ['Quinta do Conde', 'Santiago', 'Castelo', 'Sesimbra (concelho)', 'Península de Setúbal', 'Portugal']], 'dec': 1},
    'vendas':   {'c': '0014363', 'l': [(k, FREG[k]) for k in ['Quinta do Conde', 'Castelo', 'Santiago']], 'dec': 0},
    # comparação com os nove concelhos da Península (os títulos são calculados na página a partir dos valores)
    'vz_medicos': {'c': '0012837', 'l': VZ9, 'dec': 1},
    'vz_crime': {'c': '0012260', 'l': VZ9, 'dec': 1},
    'vz_rend': {'c': '0012757', 'l': VZ9, 'dec': 0},
    'vz_vendas': {'c': '0012236', 'l': VZ9, 'dec': 0},
    'vz_renda': {'c': '0014696', 'l': VZ9, 'dec': 2},
    'vz_lixo': {'c': '0012765', 'l': VZ9, 'dec': 0},
    'vz_proprias': {'c': '0013902', 'l': VZ9, 'dec': 1},
    'vz_poder': {'c': '0014580', 'l': VZ9, 'dec': 1},
    'vz_ganho': {'c': '0012653', 'l': VZ9, 'dec': 0},
    'vz_rsi': {'c': '0013420', 'l': VZ9, 'dec': 1},
    'vz_env': {'c': '0012909', 'l': VZ9, 'dec': 1},
    # séries por ano: acrescenta o ano novo quando sai
    'mig':      {'c': '0013179', 'serie': 'Sesimbra'},
    'crimeser': {'c': '0012261', 'serie': 'Sesimbra'},
}

IEFP_INICIAL = {"2026-01": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+janeiro+2026.pdf", "homens": 584, "mulheres": 753, "menos_1_ano": 914, "um_ano_ou_mais": 423, "primeiro_emprego": 65, "novo_emprego": 1272, "total": 1337, "idades": {"menos de 25": 113, "25-34": 270, "35-54": 627, "55 ou mais": 327}, "escolaridade": [99, 91, 151, 268, 580, 148], "inscritos_no_mes": 311, "colocacoes_no_mes": 34, "motivos_inscricao": [9, 64, 17, 11, 167, 4, 39]}, "2026-02": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+fevereiro+2026.pdf", "homens": 577, "mulheres": 708, "menos_1_ano": 870, "um_ano_ou_mais": 415, "primeiro_emprego": 58, "novo_emprego": 1227, "total": 1285, "idades": {"menos de 25": 104, "25-34": 264, "35-54": 605, "55 ou mais": 312}, "escolaridade": [103, 90, 154, 251, 544, 143], "inscritos_no_mes": 200, "colocacoes_no_mes": 10, "motivos_inscricao": [12, 22, 12, 7, 116, 2, 29]}, "2026-03": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+mar%C3%A7o+2026.pdf", "homens": 582, "mulheres": 694, "menos_1_ano": 874, "um_ano_ou_mais": 402, "primeiro_emprego": 67, "novo_emprego": 1209, "total": 1276, "idades": {"menos de 25": 118, "25-34": 275, "35-54": 567, "55 ou mais": 316}, "escolaridade": [104, 86, 150, 244, 555, 137], "inscritos_no_mes": 211, "colocacoes_no_mes": 33, "motivos_inscricao": [15, 43, 16, 14, 86, 7, 30]}, "2026-04": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+abril+2026.pdf", "homens": 510, "mulheres": 699, "menos_1_ano": 816, "um_ano_ou_mais": 393, "primeiro_emprego": 51, "novo_emprego": 1158, "total": 1209, "idades": {"menos de 25": 98, "25-34": 252, "35-54": 549, "55 ou mais": 310}, "escolaridade": [84, 85, 131, 227, 523, 159], "inscritos_no_mes": 178, "colocacoes_no_mes": 85, "motivos_inscricao": [5, 38, 15, 9, 75, 3, 33]}, "2026-05": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+maio+2026.pdf", "homens": 447, "mulheres": 665, "menos_1_ano": 710, "um_ano_ou_mais": 402, "primeiro_emprego": 45, "novo_emprego": 1067, "total": 1112, "idades": {"menos de 25": 91, "25-34": 211, "35-54": 514, "55 ou mais": 296}, "escolaridade": [73, 74, 118, 213, 470, 164], "inscritos_no_mes": 136, "colocacoes_no_mes": 25, "motivos_inscricao": [9, 24, 6, 5, 62, 2, 28]}, "2026-06": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+junho+2026.pdf", "homens": 441, "mulheres": 645, "menos_1_ano": 678, "um_ano_ou_mais": 408, "primeiro_emprego": 46, "novo_emprego": 1040, "total": 1086, "idades": {"menos de 25": 78, "25-34": 215, "35-54": 499, "55 ou mais": 294}, "escolaridade": [61, 70, 120, 202, 486, 147], "inscritos_no_mes": 157, "colocacoes_no_mes": 19, "motivos_inscricao": [6, 29, 6, 9, 70, 3, 34]}, "2026-07": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+julho+2026.pdf", "homens": 463, "mulheres": 673, "menos_1_ano": 725, "um_ano_ou_mais": 411, "primeiro_emprego": 56, "novo_emprego": 1080, "total": 1136, "idades": {"menos de 25": 85, "25-34": 235, "35-54": 524, "55 ou mais": 292}, "escolaridade": [60, 69, 110, 223, 512, 162], "inscritos_no_mes": 205, "colocacoes_no_mes": 16, "motivos_inscricao": [13, 34, 7, 8, 120, 2, 21]}, "2026-08": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+agosto+2026.pdf", "homens": 468, "mulheres": 716, "menos_1_ano": 755, "um_ano_ou_mais": 429, "primeiro_emprego": 64, "novo_emprego": 1120, "total": 1184, "idades": {"menos de 25": 99, "25-34": 247, "35-54": 535, "55 ou mais": 303}, "escolaridade": [59, 77, 113, 221, 543, 171], "inscritos_no_mes": 170, "colocacoes_no_mes": 13, "motivos_inscricao": [14, 41, 10, 8, 72, 1, 24]}, "2026-09": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+setembro+2026.pdf", "homens": 458, "mulheres": 680, "menos_1_ano": 719, "um_ano_ou_mais": 419, "primeiro_emprego": 70, "novo_emprego": 1068, "total": 1138, "idades": {"menos de 25": 113, "25-34": 237, "35-54": 493, "55 ou mais": 295}, "escolaridade": [68, 67, 106, 201, 503, 193], "inscritos_no_mes": 201, "colocacoes_no_mes": 41, "motivos_inscricao": [20, 32, 11, 8, 103, 2, 25]}, "2026-10": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+outubro+2026.pdf", "homens": 438, "mulheres": 689, "menos_1_ano": 709, "um_ano_ou_mais": 418, "primeiro_emprego": 58, "novo_emprego": 1069, "total": 1127, "idades": {"menos de 25": 103, "25-34": 230, "35-54": 495, "55 ou mais": 299}, "escolaridade": [59, 72, 121, 193, 502, 180], "inscritos_no_mes": 203, "colocacoes_no_mes": 18, "motivos_inscricao": [17, 31, 16, 12, 90, 2, 35]}, "2026-11": {"url": "https://www.iefp.pt/documents/10181/13482465/SIE+-+Desemprego+registado+por+concelhos+novembro+2026.pdf", "homens": 473, "mulheres": 681, "menos_1_ano": 779, "um_ano_ou_mais": 375, "primeiro_emprego": 57, "novo_emprego": 1097, "total": 1154, "idades": {"menos de 25": 114, "25-34": 236, "35-54": 531, "55 ou mais": 273}, "escolaridade": [65, 68, 125, 202, 510, 184], "inscritos_no_mes": 202, "colocacoes_no_mes": 24, "motivos_inscricao": [17, 37, 11, 17, 79, 2, 39]}}

TOTAL = re.compile(r'^(Total|HM|T|Total geral)$', re.I)


DADOS_LOCAIS = None  # com --dados ficheiro.json, lê as respostas do INE desse ficheiro (recolhidas num navegador)

TERRITORIOS = ['Sesimbra', 'Península de Setúbal', 'Portugal', 'Quinta do Conde', 'Sesimbra (Castelo)', 'Sesimbra (Santiago)', 'Alcochete', 'Almada', 'Barreiro', 'Moita', 'Montijo', 'Palmela', 'Seixal', 'Setúbal']


def js_navegador():
    """Script para correr numa página de www.ine.pt: devolve as respostas do INE só com os territórios precisos."""
    codigos = sorted({cfg['c'] for cfg in FIGURAS.values()})
    return ("(async()=>{const C=" + json.dumps(codigos) + ",G=" + json.dumps(TERRITORIOS, ensure_ascii=False) + ",out={};"
            "for(const c of C){let j=null;for(let t=0;t<3&&!j;t++){try{const r=await fetch('/ine/json_indicador/pindica.jsp?op=2&varcd='+c+'&lang=PT');"
            "const x=await r.text();if(x.trim()[0]==='[')j=JSON.parse(x)[0]}catch(e){}if(!j)await new Promise(r=>setTimeout(r,4000))}"
            "if(j){const D={};for(const[p,a]of Object.entries(j.Dados||{}))D[p]=a.filter(e=>G.includes(e.geodsg)).map(e=>{const o={geodsg:e.geodsg,valor:e.valor};"
            "for(const k in e)if(/^dim_\\d+_t$/.test(k))o[k]=e[k];return o});out[c]={DataUltimoAtualizacao:j.DataUltimoAtualizacao,UltimoPref:j.UltimoPref,Dados:D}}"
            "await new Promise(r=>setTimeout(r,1500))}window.PRUMO_INE=JSON.stringify(out);return Object.keys(out).length+' de '+C.length})()")


def busca(codigo):
    if DADOS_LOCAIS is not None:
        if codigo not in DADOS_LOCAIS:
            raise ValueError('não veio do navegador')
        return DADOS_LOCAIS[codigo]
    pedido = urllib.request.Request(API.format(codigo), headers={'User-Agent': 'Prumo (observatorio.henriquelonga.pt)'})
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(pedido, timeout=90) as r:
                texto = r.read().decode('utf-8')
            if not texto.lstrip().startswith('['):
                raise ValueError('o INE não devolveu dados')
            return json.loads(texto)[0]
        except Exception as e:
            erro = e
            time.sleep(5 * (tentativa + 1))
    raise erro


def valores(j):
    """Devolve (período, {território: valor}) só com as linhas de total."""
    dados = j.get('Dados') or {}
    if not dados:
        raise ValueError('sem dados')
    per = j.get('UltimoPref') if j.get('UltimoPref') in dados else next(iter(dados))
    out = {}
    for e in dados[per]:
        dims = [v for k, v in e.items() if re.fullmatch(r'dim_\d+_t', k)]
        if dims and not all(TOTAL.match(d.strip()) for d in dims):
            continue
        if e.get('valor') in (None, ''):
            continue
        out.setdefault(e['geodsg'], float(e['valor']))
    return per, out



# ---------- IEFP: desemprego registado em Sesimbra, um PDF por mês ----------
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
IEFP_PASTA = 'https://www.iefp.pt/documents/10181/13482465/'  # pasta dos PDFs «Desemprego registado por concelhos» (2026)
IEFP_URL = os.environ.get('PRUMO_IEFP_URL')  # opcional: endereço do PDF, se a pasta mudar


def iefp_linhas(texto):
    """Linhas de SESIMBRA nos cinco quadros do PDF, já em números."""
    out = []
    for l in texto.splitlines():
        m = re.match(r'\s*\d?\s*SESIMBRA\s{2,}(.*)$', l)
        if m:
            out.append([int(c.replace(' ', '')) for c in re.split(r'\s{2,}', m.group(1).strip())])
    return out


def iefp_mes(ano, mes):
    import subprocess, tempfile
    nome = f'SIE+-+Desemprego+registado+por+concelhos+{MESES[mes - 1]}+{ano}.pdf'.replace('ç', '%C3%A7')
    url = IEFP_URL or (IEFP_PASTA + nome)
    pedido = urllib.request.Request(url, headers={'User-Agent': 'Prumo (observatorio.henriquelonga.pt)'})
    with urllib.request.urlopen(pedido, timeout=90) as r:
        dados = r.read()
    if not dados.startswith(b'%PDF'):
        raise ValueError('não é um PDF')
    with tempfile.NamedTemporaryFile(suffix='.pdf') as t:
        t.write(dados); t.flush()
        texto = subprocess.run(['pdftotext', '-layout', t.name, '-'], capture_output=True, text=True, check=True).stdout
    if f'{MESES[mes - 1]} {ano}' not in texto.lower():
        raise ValueError('o PDF não é deste mês')
    L = iefp_linhas(texto)
    if len(L) < 5 or len(L[0]) != 7:
        raise ValueError('formato do PDF mudou')
    q1, q2, q3, q4, q5 = L[:5]
    return {'url': url, 'homens': q1[0], 'mulheres': q1[1], 'menos_1_ano': q1[2], 'um_ano_ou_mais': q1[3],
            'primeiro_emprego': q1[4], 'novo_emprego': q1[5], 'total': q1[6],
            'idades': {'menos de 25': q2[0], '25-34': q2[1], '35-54': q2[2], '55 ou mais': q2[3]},
            'escolaridade': q3[:6], 'inscritos_no_mes': q4[2], 'colocacoes_no_mes': q4[5], 'motivos_inscricao': q5[:7]}


def iefp_atualiza(serie, relatorio):
    """Acrescenta à série os meses que faltam (procura os três meses anteriores)."""
    hoje = datetime.date.today(); novos = []
    for k in (1, 2, 3):
        a, m = hoje.year, hoje.month - k
        while m <= 0: m += 12; a -= 1
        chave = f'{a}-{m:02d}'
        if chave in serie:
            continue
        try:
            serie[chave] = iefp_mes(a, m); novos.append(chave)
        except Exception as e:
            if not ('404' in str(e) and k == 1):  # 404 no mês anterior: ainda não foi publicado
                relatorio.append(f'IEFP {chave}: {e}')
    return novos


def fig_iefp(serie):
    meses = sorted(serie)[-12:]
    if len(meses) < 3:
        return None
    nome = lambda k: MESES[int(k[5:]) - 1][:3]
    ult = serie[meses[-1]]
    tot = [serie[k]['total'] for k in meses]
    kmax, kmin = meses[tot.index(max(tot))], meses[tot.index(min(tot))]
    if len({k[:4] for k in meses}) == 1:
        t = f'Em {meses[0][:4]}, o desemprego inscrito foi mais alto em {MESES[int(kmax[5:]) - 1]} e mais baixo em {MESES[int(kmin[5:]) - 1]}'
    else:
        t = (f'Nos últimos {len(meses)} meses, o desemprego inscrito foi mais alto em {MESES[int(kmax[5:]) - 1]} de {kmax[:4]}'
             f' e mais baixo em {MESES[int(kmin[5:]) - 1]} de {kmin[:4]}')
    return {'t': t,
            'u': 'Desempregados inscritos no IEFP no concelho de Sesimbra, no fim de cada mês, número de pessoas', 'tipo': 'colunas',
            'd': [[nome(k), serie[k]['total']] for k in meses],
            'dn': [MESES[int(k[5:]) - 1] + ' de ' + k[:4] for k in meses],
            's': 'IEFP, Desemprego registado por concelho', 'l': ult['url'],
            'a': MESES[int(meses[-1][5:]) - 1] + ' de ' + meses[-1][:4],
            'n': ''}  # os valores do último mês já aparecem na figura do desemprego inscrito


# ---------- SNS: utentes sem médico de família (recolhido no navegador, Portal da Transparência) ----------
def js_sns():
    """Script para correr numa página de transparencia.sns.gov.pt."""
    return ("(async()=>{const B='/api/explore/v2.1/catalog/datasets/utentes-inscritos-em-cuidados-de-saude-primarios/records';"
            "const g=async w=>(await (await fetch(B+'?select=periodo,sum(utentes_inscritos_csp)%20as%20i,sum(total_utentes_sem_mdf_atribuido)%20as%20s'+w+'&group_by=periodo&order_by=periodo%20desc&limit=1')).json()).results[0];"
            "const pt=await g(''),lvt=await g('&where=ars%3D%22Lisboa%20e%20Vale%20do%20Tejo%22'),arr=await g('&where=aces%20like%20%22Arr%C3%A1bida%22');"
            "window.PRUMO_SNS=JSON.stringify({pt,lvt,arr});return window.PRUMO_SNS})()")


def fig_sns(r):
    per = r['arr']['periodo'][:7]
    if r['pt']['periodo'][:7] != per or r['lvt']['periodo'][:7] != per:
        raise ValueError('períodos diferentes')
    pc = lambda x: round(100 * x['s'] / x['i'], 1)
    mes = MESES[int(per[5:]) - 1] + ' de ' + per[:4]
    return {'d': [['ULS da Arrábida', pc(r['arr'])], ['Lisboa e Vale do Tejo', pc(r['lvt'])], ['Portugal', pc(r['pt'])]],
            'u': 'Utentes inscritos nos centros de saúde sem médico de família, em percentagem, ' + mes, 'a': mes,
            'n': 'A ULS da Arrábida serve Setúbal, Palmela e Sesimbra. São ' + f"{r['arr']['s']:,}".replace(',', '\u00a0') + ' utentes sem médico de família.'}


# ---------- Portal BASE: contratos da câmara (recolhido no navegador, numa página de www.base.gov.pt) ----------
NIF_CAMARA = '501144218'
def js_base():
    """Script para correr numa página de www.base.gov.pt: junta os contratos de três anos.
    Em dezembro (a tarefa corre no último dia do mês) entra o ano corrente, que o site já mostra. Nos outros meses, os três últimos anos completos."""
    hoje = datetime.date.today()
    a = hoje.year if hoje.month == 12 else hoje.year - 1
    anos = [a - 2, a - 1, a]
    return ("(async()=>{const P=s=>+String(s).replace(/[€\\s.]/g,'').replace(',','.');const out={anos:{},proc:{},forn:[],aq:0,ano:" + str(anos[-1]) + "};"
            "for(const y of " + json.dumps(anos) + "){let all=[],ids=new Set(),tot=1;for(let p=0;p<60&&all.length<tot;p++){"
            "const body=new URLSearchParams({type:'search_contratos',version:'130.0',query:`tipo=0&tipocontrato=0&adjudicante=" + NIF_CAMARA + "&desdedatapublicacao=${y}-01-01&atedatapublicacao=${y}-12-31&pais=0&distrito=0&concelho=0`,sort:'-publicationDate',page:String(p),size:'25'});"
            "const j=JSON.parse(await (await fetch('/Base4/pt/resultados/',{method:'POST',body,headers:{'Content-Type':'application/x-www-form-urlencoded; charset=UTF-8','X-Requested-With':'XMLHttpRequest'}})).text());"
            "tot=j.total;if(!j.items.length)break;for(const it of j.items)if(!ids.has(it.id)){ids.add(it.id);all.push(it)}await new Promise(r=>setTimeout(r,500))}"
            "out.anos[y]={total:j_tot(all),n:all.length,esperado:tot};"
            "if(y===out.ano){const fc={};for(const x of all){let k=x.contractingProcedureType;k=/Ajuste Direto/.test(k)?'Ajuste direto':/Consulta Prévia/.test(k)?'Consulta prévia':/Concurso/.test(k)?'Concurso':'Outros';"
            "out.proc[k]=out.proc[k]||[0,0];out.proc[k][0]++;out.proc[k][1]+=P(x.initialContractualPrice);"
            "if(k==='Ajuste direto'&&/acordo.quadro/i.test(x.objectBriefDescription))out.aq+=P(x.initialContractualPrice);"
            "const n=x.contracted.trim();fc[n]=(fc[n]||0)+P(x.initialContractualPrice)}"
            "out.forn=Object.entries(fc).sort((a,b)=>b[1]-a[1]).slice(0,5)}}"
            "function j_tot(a){return a.reduce((s,x)=>s+P(x.initialContractualPrice),0)}"
            "window.PRUMO_BASE=JSON.stringify(out);return window.PRUMO_BASE})()")


def fig_base(r):
    anos = sorted(r['anos'])
    for y in anos:
        if r['anos'][y]['n'] < r['anos'][y]['esperado']:
            raise ValueError(f'{y}: só vieram {r["anos"][y]["n"]} de {r["anos"][y]["esperado"]} contratos')
    ult = str(r['ano'])
    nu, tu = r['anos'][ult]['n'], r['anos'][ult]['total']
    contr = {'d': [[y, round(r['anos'][y]['total'] / 1e6, 1)] for y in anos],
             't': f'A câmara assinou {nu} contratos em {ult}, no valor de {round(tu / 1e6)} milhões',
             'a': 'consultado a ' + datetime.date.today().strftime('%d/%m/%Y'),
             'n': 'Valor inicial de cada contrato, como foi publicado. Um contrato de vários anos conta inteiro no ano em que é publicado. Foram ' + ' e '.join(f'{r["anos"][y]["n"]} contratos em {y}' for y in anos[:-1]) + '. Os valores do portal BASE não incluem IVA.'}  # o último ano já está no título
    ordem = ['Concurso', 'Ajuste direto', 'Consulta prévia', 'Outros']
    proc = r['proc']
    d = [[f'{k} ({proc[k][0]} contratos)', round(proc[k][1] / 1e6, 1)] for k in ordem if k in proc]
    # o gráfico mostra valor, por isso o título fala de valor (e não do número de contratos)
    tot = sum(v[1] for v in proc.values()) or 1
    kmax = max(proc, key=lambda k: proc[k][1])
    sv = proc[kmax][1] / tot
    frase = 'Mais de metade' if sv > 0.5 else 'Quase metade' if sv >= 0.4 else f'{_f1(sv * 100)}{P}'
    t = f'{frase} do valor contratado em {ult} foi por {kmax.lower()}'
    n = f'Contratos publicados em {ult}.'
    ad = proc.get('Ajuste direto')
    if ad:
        pv = ad[1] / tot
        mais_usado = max(proc, key=lambda k: proc[k][0]) == 'Ajuste direto'
        n = (f'O ajuste direto é o procedimento mais usado em número de contratos e representa {_f1(pv * 100)}{P} do valor.' if mais_usado
             else f'O ajuste direto representa {_f1(pv * 100)}{P} do valor.')
        aq = r.get('aq', 0)
        if aq > 100000 and ad[1] > aq:
            n += f' Sem o que foi contratado ao abrigo de acordos-quadro nacionais, como a eletricidade, vale {_f1(100 * (ad[1] - aq) / (tot - aq))}{P}.'
    contrproc = {'d': d, 't': t,
                 'u': f'Contratos publicados em {ult} por tipo de procedimento, valor em milhões de euros',
                 'a': contr['a'], 'n': n}
    return contr, contrproc

# ---------- projetos do plano de investimentos: contratos publicados no BASE (recolhidos no navegador) ----------
# Para acrescentar um projeto, junta uma linha a OBRAS aqui e no bloco OBRAS do index.html (mesmo id).
OBRAS = [
 ['habitacao', 'Estratégia Local de Habitação (1.º Direito)', 29.5, None, ['1.º Direito', 'Estratégia Local de Habitação', 'fogos'], r'1\.º Direito|Estratégia Local de Habitação|[Hh]abitação [Ss]ocial|fogos', '2026-01-01'],
 ['giacometti', 'Escola Secundária Michel Giacometti', 25.7, None, ['Giacometti'], r'Secundária', '2026-01-01'],
 ['pavimentacoes', 'Novas pavimentações no concelho', 13.6, None, ['pavimentação', 'repavimentação'], r'[Pp]avimenta', '2027-01-01'],
 ['edificio', 'Novo edifício municipal', 12.3, None, ['Edifício Municipal', 'edifício central'], r'[Nn]ovo [Ee]difício [Mm]unicipal|[Ee]difício [Cc]entral', '2026-01-01'],
 ['marchante', 'Urbanização da Ribeira do Marchante', 7.5, None, ['Marchante'], r'Marchante', '2026-01-01'],
 ['soromenho', 'Escola Navegador Rodrigues Soromenho', 5.0, None, ['Soromenho'], r'Ampliação|Requalifica|Reabilita', '2026-01-01'],
 ['sampaio', 'Escola Secundária de Sampaio', 4.1, None, ['Secundária de Sampaio'], r'Sampaio', '2026-01-01'],
 ['serrote', 'Escola Maria do Carmo Serrote', 4.1, None, ['Serrote'], r'^(?!.*monobloco).*(Reabilita|[Ee]mpreitada|[Oo]bra)', '2026-01-01'],
 ['piscinaqc', 'Piscina da Quinta do Conde', 4.0, None, ['Piscina'], r'Quinta do Conde', '2026-01-01'],
 ['castelo', 'Escola 2/3 do Castelo', 4.0, None, ['Castelo'], r'Escola|EB ?2', '2026-01-01'],
 ['telemetria', 'Sistema de telemetria da água', 3.8, None, ['telemetria'], r'[Tt]elemetria', '2026-01-01'],
 ['boaagua', 'Escola da Boa Água', 3.3, None, ['Boa Água', 'Boa-Água'], r'^(?!.*monobloco).*(Reabilita|[Ee]mpreitada|[Oo]bra)', '2026-01-01'],
 ['casalsapo', 'Escola do Casal do Sapo', 2.8, None, ['Casal do Sapo'], r'Escola|EB', '2026-01-01'],
 ['pavilhao', 'Pavilhão Multiusos da Quinta do Conde', 2.6, None, ['Multiusos'], r'Quinta do Conde', '2026-01-01'],
 ['piscinasesimbra', 'Piscina de Sesimbra', 2.5, None, ['Piscina Municipal de Sesimbra'], r'[Ee]difício|[Ee]mpreitada', '2026-01-01'],
 ['dispensario', 'Antigo Dispensário', 2.5, None, ['Dispensário'], r'Dispensário', '2026-01-01'],
 ['protecaocivil', 'Centro de Proteção Civil', 2.2, None, ['Proteção Civil'], r'Centro Operacional|Centro de Proteção', '2026-01-01'],
 ['loja', 'Loja do Cidadão da Quinta do Conde', 1.5, 1.5, ['Loja do Cidadão'], r'Loja do Cidadão', '2026-01-01'],
 ['pedreiras', 'Estrada das Pedreiras', 1.2, 1.2, ['Pedreiras'], r'Estrada das Pedreiras', '2025-01-01'],
]


def js_obras():
    cfg=[[o[0],o[4],o[5],o[6]] for o in OBRAS]
    return ("(async()=>{const P=s=>+String(s).replace(/[€\\s.]/g,'').replace(',','.');const C="+json.dumps(cfg,ensure_ascii=False)+";const out={};"
     "for(const [id,qs,f,desde] of C){const re=new RegExp(f),vis=new Set(),r=[];for(const t of qs){for(let p=0;p<8;p++){"
     "const body=new URLSearchParams({type:'search_contratos',version:'130.0',query:`texto=${encodeURIComponent(t)}&tipo=0&tipocontrato=0&adjudicante=501144218&desdedatapublicacao=${desde}&pais=0&distrito=0&concelho=0`,sort:'-publicationDate',page:String(p),size:'25'});"
     "const j=JSON.parse(await (await fetch('/Base4/pt/resultados/',{method:'POST',body,headers:{'Content-Type':'application/x-www-form-urlencoded; charset=UTF-8','X-Requested-With':'XMLHttpRequest'}})).text());"
     "for(const x of j.items)if(!vis.has(x.id)&&re.test(x.objectBriefDescription)){vis.add(x.id);r.push([x.id,x.publicationDate,P(x.initialContractualPrice),x.contractingProcedureType,x.objectBriefDescription.replace(/\\s+/g,' ').trim().slice(0,200),x.contracted.trim()])}"
     "await new Promise(z=>setTimeout(z,400));if((p+1)*25>=j.total)break}}out[id]=r}"
     "window.PRUMO_OBRAS=JSON.stringify(out);return window.PRUMO_OBRAS})()")


# ---------- RNAL: alojamento local registado (recolhido no navegador) ----------
def fig_rnal(r):
    ordem = ['Apartamento', 'Moradia', 'Estabelecimento de hospedagem', 'Quartos']
    if any(k not in r for k in ordem):
        raise ValueError('faltam modalidades')
    tot = sum(int(r[k]) for k in ordem)
    hoje = datetime.date.today()
    sp = lambda n: f'{n:,}'.replace(',', '\u00a0')
    fig = {'t': f'Há {sp(tot)} alojamentos locais registados no concelho',
           'u': f'Registos ativos no Registo Nacional de Alojamento Local, por modalidade, {hoje.day} de {MESES[hoje.month - 1]} de {hoje.year}',
           'd': [[k, int(r[k])] for k in ordem], 'a': 'consultado a ' + hoje.strftime('%d/%m/%Y')}
    if r.get('camas') and r.get('freg'):
        f = r['freg']
        fig['n'] = (f"Os registos somam {sp(r['camas'])} camas e lugares para {sp(r['utentes'])} hóspedes, segundo a capacidade declarada por cada alojamento: "
                    f"{sp(f['Sesimbra (Castelo)'])} camas no Castelo, {sp(f['Sesimbra (Santiago)'])} em Santiago e {sp(f['Quinta do Conde'])} na Quinta do Conde. "
                    "São mais do dobro das camas dos alojamentos turísticos contadas pelo INE, porque essa estatística deixa de fora os alojamentos locais com menos de dez camas. "
                    "Um registo pode estar ativo sem receber hóspedes.")
    else:
        fig['n'] = 'Conta registos, não camas nem ocupação. Um registo pode estar ativo sem receber hóspedes.'
    return fig


def js_rnal():
    """Script para correr no navegador com esta página aberta:
    https://webservices.turismodeportugal.pt/RNT_External/rest/RNT/list_RNAL?Concelho=Sesimbra
    Só guarda totais (sem nomes nem contactos dos titulares)."""
    return ("(()=>{const a=JSON.parse(document.body.innerText).map(x=>x.RNAL_Registo);const out={camas:0,utentes:0,freg:{}};"
            "a.forEach(r=>{out[r.Modalidade]=(out[r.Modalidade]||0)+1;out.camas+=+r.NrCamas||0;out.utentes+=+r.NrUtentes||0;"
            "out.freg[r.Freguesia]=(out.freg[r.Freguesia]||0)+(+r.NrCamas||0)});"
            "window.PRUMO_RNAL=JSON.stringify(out);return window.PRUMO_RNAL})()")


def data_pt(s):
    try:
        return datetime.date.fromisoformat(s[:10]).strftime('%d/%m/%Y')
    except Exception:
        return None


def periodo_texto(per):
    return per.replace('Trimestre', 'trimestre')


def figuras_html():
    """Lê o título, o subtítulo e os dados escritos no index.html de cada figura."""
    s = open(HTML, encoding='utf-8').read()
    out = {}
    for k in FIGURAS:
        m = re.search(r"\n " + k + r":\{t:'([^']*)',u:'([^']*)'.*?d:(\[\[.*?\]\])", s, re.S)
        if not m:
            continue
        try:
            d = json.loads(m.group(3).replace("'", '"'))
        except Exception:
            d = None
        out[k] = {'t': m.group(1), 'u': m.group(2), 'd': d}
    return out



# ---------- títulos calculados a partir dos valores ----------
# Cada função recebe a lista d da figura e devolve o título. Assim, os números do título acompanham os dados.
P = '\u202f%'
def _v(d, rot):
    for n, x in d:
        if n == rot:
            return x
    raise KeyError(rot)
def _dif(d, a='Sesimbra', b='Portugal'):
    return round(100 * (_v(d, a) / _v(d, b) - 1), 1)
def _f1(x):
    # percentagens nos títulos com uma casa decimal, nunca arredondadas às unidades
    return f'{abs(x):.1f}'.replace('.', ',')
def _maismenos(d, a='Sesimbra', b='Portugal'):
    return 'mais' if _v(d, a) > _v(d, b) else 'menos'
_DEZ = ['Nenhum', 'Um', 'Dois', 'Três', 'Quatro', 'Cinco', 'Seis', 'Sete', 'Oito', 'Nove', 'Dez']
TITULOS = {
    'poder': lambda d: f'O poder de compra fica {_f1(_v(d, "Sesimbra") - 100)}{P} {"abaixo" if _v(d, "Sesimbra") < 100 else "acima"} do país',
    'ganho': lambda d: f'Quem trabalha no concelho ganha {"menos" if _dif(d) < 0 else "mais"} {_f1(_dif(d))}{P} do que a média nacional',
    'avaliacao': lambda d: f'Os bancos avaliam as casas {_f1(_dif(d))}{P} {"acima" if _dif(d) > 0 else "abaixo"} da média do país',
    'lixo': lambda d: f'O concelho recolhe {_maismenos(d)} lixo por residente do que o país',
    'crime': lambda d: f'Há {_maismenos(d)} crimes registados por habitante do que no país',
    'rsi': lambda d: f'Há {_maismenos(d)} beneficiários do RSI do que no país',
    'pessoal': lambda d: f'O pessoal pesa {_maismenos(d)} na despesa da câmara do que no país',
    'env': lambda d: (lambda S, P1, PT: f'Há {_f1(S)} idosos por cada 100 jovens, ' + ('menos do que na Península de Setúbal e no país' if S < P1 and S < PT else 'mais do que na Península de Setúbal e no país' if S > P1 and S > PT else ('menos' if S < PT else 'mais') + ' do que no país'))(_v(d, 'Sesimbra'), _v(d, 'Península de Setúbal'), _v(d, 'Portugal')),
    # crimeser: título fixo no index.html (descreve a forma da série, não só a variação)
    'mfam': lambda d: f'{_DEZ[round(_v(d, "ULS da Arrábida") / 10)]} em cada dez utentes da ULS da Arrábida não têm médico de família',
}

def arredonda(v, dec):
    v = round(v, dec)
    return int(v) if dec == 0 else v


def main():
    antes = {}
    if os.path.isfile(SAIDA):
        antes = json.load(open(SAIDA, encoding='utf-8'))
    figs_antes = antes.get('figs', {})
    base = figuras_html()
    figs = dict(figs_antes)
    mudou, falhou = [], []

    for k, cfg in ({} if '--sem-ine' in sys.argv else FIGURAS).items():
        time.sleep(2)  # o INE corta pedidos muito seguidos
        try:
            j = busca(cfg['c'])
            per, v = valores(j)
            atual = figs_antes.get(k, {}).get('d') or (base.get(k) or {}).get('d')
            if 'serie' in cfg:
                ano = re.search(r'\d{4}', per).group(0)
                if cfg['serie'] not in v:
                    raise ValueError('falta ' + cfg['serie'])
                if not atual:
                    raise ValueError('série original não encontrada')
                nova = [list(x) for x in atual]
                val = int(round(v[cfg['serie']]))
                if nova[-1][0] == ano:
                    nova[-1][1] = val
                elif int(ano) > int(nova[-1][0]):
                    nova.append([ano, val])
                novo = {'d': nova}
            else:
                falta = [geo for _, geo in cfg['l'] if geo not in v]
                if falta:
                    raise ValueError('faltam ' + ', '.join(falta))
                if k.startswith('vz_'):
                    # página Comparar: valores do INE sem arredondar (as casas decimais mostradas são da figura) e por ordem de valor, com a Península e o país no fim
                    conc = sorted([[rot, round(v[geo], 2)] for rot, geo in cfg['l'] if rot not in ('Península de Setúbal', 'Portugal')], key=lambda x: -x[1])
                    novo = {'d': conc + [[rot, round(v[geo], 2)] for rot, geo in cfg['l'] if rot in ('Península de Setúbal', 'Portugal')]}
                else:
                    novo = {'d': [[rot, arredonda(v[geo], cfg['dec'])] for rot, geo in cfg['l']]}
                u = (base.get(k) or {}).get('u')
                if u:
                    novo['u'] = re.sub(r', ((\d\.º trimestre de )|([a-zç]+ de ))?\d{4}$', ', ' + periodo_texto(per).lower() if re.match(r'^[A-Z][a-zç]+ de \d{4}$', per) else ', ' + periodo_texto(per), u)
            a = data_pt(j.get('DataUltimoAtualizacao', ''))
            if a:
                novo['a'] = a
            if k in TITULOS:
                try:
                    novo['t'] = TITULOS[k](novo['d'])
                except Exception as e:
                    falhou.append(f'título de {k}: {e}')
            if sorted(map(tuple, novo['d'])) != sorted(map(tuple, atual or [])):
                mudou.append(k)
            figs[k] = novo
        except Exception as e:
            falhou.append(f'{k} ({cfg["c"]}): {e}')

    # IEFP (o terminal chega ao IEFP)
    serie = dict(antes.get('iefp') or IEFP_INICIAL)
    if '--sem-iefp' not in sys.argv:
        novos = iefp_atualiza(serie, falhou)
        if novos:
            mudou.append('desemprego IEFP ' + ', '.join(novos))
    fi = fig_iefp(serie)
    if fi: figs['desserie'] = fi
    # RNAL (vem do navegador, no mesmo ficheiro do --dados, com a chave "rnal")
    if DADOS_LOCAIS and DADOS_LOCAIS.get('rnal'):
        try:
            fr = fig_rnal(DADOS_LOCAIS['rnal'])
            if fr['d'] != (figs_antes.get('alreg') or {}).get('d'):
                mudou.append('alreg')
            figs['alreg'] = fr
        except Exception as e:
            falhou.append(f'alreg (RNAL): {e}')
    # contratos (vêm do navegador, chave "base")
    if DADOS_LOCAIS and DADOS_LOCAIS.get('base'):
        try:
            c1, c2 = fig_base(DADOS_LOCAIS['base'])
            if c1['d'] != (figs_antes.get('contr') or {}).get('d') or c2['d'] != (figs_antes.get('contrproc') or {}).get('d'):
                mudou.append('contratos (BASE)')
            figs['contr'], figs['contrproc'] = c1, c2
        except Exception as e:
            falhou.append(f'contratos (BASE): {e}')
    # SNS (vem do navegador, chave "sns")
    if DADOS_LOCAIS and DADOS_LOCAIS.get('sns'):
        try:
            fs = fig_sns(DADOS_LOCAIS['sns'])
            if fs['d'] != (figs_antes.get('mfam') or {}).get('d'):
                mudou.append('mfam')
            fs['t'] = TITULOS['mfam'](fs['d'])
            figs['mfam'] = fs
        except Exception as e:
            falhou.append(f'mfam (SNS): {e}')
    meses = MESES
    hoje = datetime.date.today()
    res = {'figs': figs, 'mes': antes.get('mes'), 'iefp': serie}
    for chave in ('obras', 'obras_a'):
        if antes.get(chave):
            res[chave] = antes[chave]
    # contratos dos projetos (vêm do navegador, chave "obras")
    if DADOS_LOCAIS and DADOS_LOCAIS.get('obras'):
        ob = DADOS_LOCAIS['obras']
        if any(len(v) for v in ob.values()) or not antes.get('obras'):
            if ob != antes.get('obras'):
                mudou.append('contratos dos projetos (BASE)')
            res['obras'] = ob
            res['obras_a'] = hoje.strftime('%d/%m/%Y')
    if mudou:
        res['mes'] = f'{meses[hoje.month - 1]} de {hoje.year}'
    if mudou:  # só grava quando há valores novos
        json.dump(res, open(SAIDA, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    # histórico dos valores (historico.json)
    try:
        import historico
        hm = historico.atualizar()
        if hm:
            print('Histórico: ' + ', '.join(hm))
    except Exception as e:
        falhou.append(f'histórico: {e}')

    # relatório para o GitHub e para o aviso por email
    titulos = [f'- **{k}**: «{base[k]["t"]}»' for k in mudou if k in base and k not in TITULOS and not k.startswith('vz_')]
    linhas = ['## Prumo: atualização mensal dos dados', '']
    linhas += [f'Figuras com valores novos: {", ".join(mudou)}' if mudou else 'Nenhum valor novo este mês.']
    if titulos:
        linhas += ['', 'Os títulos destas figuras foram escritos à mão. Confirma se ainda dizem o que os números novos mostram:'] + titulos
    if falhou:
        linhas += ['', 'Não foi possível atualizar (ficaram os valores anteriores):'] + ['- ' + f for f in falhou]
    rel = '\n'.join(linhas)
    print(rel)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write(rel + '\n')
    open(os.path.join(AQUI, '.relatorio.md'), 'w', encoding='utf-8').write(rel + '\n')
    with open(os.environ.get('GITHUB_OUTPUT', os.devnull), 'a') as o:
        o.write(f'mudou={"sim" if mudou else "nao"}\n')
        o.write(f'avisar={"sim" if (titulos or falhou) else "nao"}\n')
    # se tudo falhou, o INE provavelmente bloqueou o acesso: marca a execução como falhada para chegar o email
    if '--sem-ine' not in sys.argv and len(falhou) >= len(FIGURAS):
        sys.exit(1)


if __name__ == '__main__':
    if '--js' in sys.argv:
        print(js_navegador()); sys.exit(0)
    if '--js-rnal' in sys.argv:
        print(js_rnal()); sys.exit(0)
    if '--js-sns' in sys.argv:
        print(js_sns()); sys.exit(0)
    if '--js-base' in sys.argv:
        print(js_base()); sys.exit(0)
    if '--js-obras' in sys.argv:
        print(js_obras()); sys.exit(0)
    if '--dados' in sys.argv:
        DADOS_LOCAIS = json.load(open(sys.argv[sys.argv.index('--dados') + 1], encoding='utf-8'))
        time.sleep = lambda s: None
    main()
