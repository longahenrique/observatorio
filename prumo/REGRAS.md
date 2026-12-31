# Prumo: regras para quem mexe no conteúdo

O Prumo (observatorio.henriquelonga.pt) é uma plataforma que reúne, organiza e mostra os dados públicos sobre o concelho de Sesimbra. Não faz estudos, não tem financiamento, não tem métodos nem resultados próprios. Não escrever «pelo Prumo» ou «do Prumo» como se fosse uma entidade.

## Ficheiros

- `index.html`: a página inteira (texto, figuras e código). É aqui que se acrescentam dados novos.
- `dados-auto.json`: valores atualizados todos os meses por `atualizar.py`. O `build.py` aplica-os por cima dos que estão no `index.html`.
- `atualizar.py`: atualização automática (INE, RNAL, SNS, BASE, IEFP e contratos dos projetos). No fim chama o `historico.py`.
- `historico.json`: histórico dos valores de Sesimbra de cada figura de barras. Escrito por `historico.py`. Nunca apagar entradas antigas: é o que dá ao site séries que as fontes não guardam.
- `historico.py`: acrescenta ao histórico os valores ou períodos que mudaram. Correr sempre antes de cada commit, também depois de edições à mão: `python3 prumo/historico.py`.
- `figuras.py` e `publicar.py`: usados pelo `build.py` para gerar as páginas de partilha de cada gráfico (`/grafico/chave`, com imagem própria) e o feed RSS (`/dados.xml`, feito a partir dos eventos do histórico).

## Onde estão os dados no index.html

- As figuras estão no objeto JavaScript `F`, que termina na linha `/* ---------- FIM DOS DADOS ---------- */`. Cada figura é uma linha como:
  `chave:{t:'Título',u:'Unidade e data',tipo:'barras',dec:1,suf:' %',eu:['Sesimbra'],d:[['Sesimbra',36.6],['Portugal',32.0]],s:'Fonte',c:'0012260',a:'26/06/2026',n:'Nota'},`
  - `tipo`: `barras`, `colunas`, `linha` ou `pilha`.
  - `c`: código do indicador do INE (gera a ligação sozinho). Para outras fontes usar `l:'https://…'` em vez de `c`.
  - `decl:1` quando o número é uma declaração e não um dado oficial.
- Uma figura aparece numa página com `<div data-fig="chave"></div>` dentro do `<div class="figs">` dessa página.
- Cada página é uma `<section class="pagina" id="p-…">`. A lista «Outros dados» é o `<div class="outros"><ul>` da página: cada item é um `<li>` que termina com a fonte entre parênteses e ligação, por exemplo `(<a href="https://www.ine.pt/xurl/indx/0012260/PT">INE</a>)`.

## Acompanhamento dos projetos (página Investimentos previstos)

- A lista de projetos está em `OBRAS`, no `index.html` (logo antes de `FIM DOS DADOS`), e em `OBRAS`, no `atualizar.py`, com o mesmo `id`.
- No `atualizar.py`, cada projeto tem as palavras a procurar no BASE, uma expressão regular que a descrição do contrato tem de cumprir e a data a partir da qual se procura. Ao acrescentar um projeto, acrescentar nos dois sítios.
- Os contratos vêm do navegador (`--js-obras`, numa página de www.base.gov.pt) e entram no ficheiro do `--dados` com a chave `obras`. Ficam em `dados-auto.json`.
- Confirmar à mão os contratos novos: se a descrição não corresponder ao projeto, apertar a expressão regular.
- Quando sair um novo plano plurianual, atualizar os custos (`tot`) e as verbas para o ano (`a27`, em milhões, ou `null` para menos de 0,1).

## Regras de escrita

- Português de Portugal, registo cuidado. Nada de expressões coloquiais («puxa para cima», «cá», «vive de»): usar «influencia», «no concelho», «depende de».
- Nunca usar ponto e vírgula nas frases.
- Antes de % vai sempre um espaço fino inseparável (U+202F): «36,6 %».
- Números com espaço inseparável a separar os milhares: «1 387».
- Cada item de «Outros dados» e cada figura tem fonte com ligação. Só fontes credíveis: INE, entidades públicas, documentos da câmara, Lusa e jornais de referência. Nunca sites de agregação de notícias locais sem redação conhecida, imobiliárias ou blogues.
- Dado oficial, cálculo próprio e declaração ficam sempre separados e identificados.
- Não repetir o mesmo número nem a mesma informação em dois sítios da mesma página (introdução, títulos e notas das figuras, «Outros dados»). Antes de acrescentar um item, ler a página inteira e juntar ao que já existe sobre o mesmo assunto.
- Exceção decidida: nos Investimentos, o gráfico dos maiores projetos e a tabela «Acompanhamento dos projetos» mostram os mesmos custos. Fica assim de propósito: o gráfico compara tamanhos, a tabela acompanha verbas e contratos.
- Não deixar notas internas no texto («falta ler», «por confirmar»).
- Títulos curtos que dizem o que o número mostra. Se o título tiver um valor, confirmar que bate certo com os dados e usar as mesmas casas decimais do gráfico (16,1 % e não 16 %). Só se arredonda quando o título o diz, com «perto de», «cerca de» ou frações como «um terço».
- Títulos neutros, sem tom de opinião. Dizem o facto, de preferência com o número e a comparação («Vivem no concelho 2 médicos por mil habitantes, contra 5,7 no país»), e nunca adjetivos como «poucos», «só», «à parte».
- O título descreve o mesmo que o gráfico mostra: se o gráfico é em valor, o título fala de valor, e não de número de contratos.
- Uma variação no tempo diz a forma da série («subiram até 2023 e mantêm-se perto desse nível») e não só a diferença entre o primeiro e o último ano. Se a população também mudou, a nota diz a variação por habitante.
- Valores anunciados pela câmara chamam-se «anunciados» e não se apresentam como totais quando não batem com os documentos.
- Os títulos escritos pelo atualizar.py (TITULOS, fig_base, fig_iefp) seguem estas mesmas regras. Ao mudar um título no index.html, mudar também a regra correspondente no atualizar.py.
- Comparar sempre que possível com a Península de Setúbal e com Portugal.
- Não prometer correções registadas nem nada que o site não faça.

## Séries ao longo do tempo
- Sempre que um indicador tiver vários anos publicados e a evolução ajudar a perceber o tema, faz-se um gráfico com a variação por ano (linha ou colunas), além ou em vez do gráfico do último ano.
- Os anos anteriores vão buscar-se ao INE, que mantém as séries (pedido com `Dim1=S7A<ano>`, um ano de cada vez). Não se calculam nem se estimam anos em falta.
- Quando o indicador muda de série ou de método (por exemplo, NUTS 2013 para NUTS 2024), não se juntam as duas séries no mesmo gráfico sem nota.
- O título descreve a forma da série (subiu, desceu, oscilou), com números, sem adjetivos.
- Nos gráficos de linhas, o eixo vertical começa perto do valor mais baixo, acaba logo acima do valor mais alto e os traços ficam mais próximos (quatro a seis valores), tudo calculado sozinho a partir de `ymax` e `ticks`. Quando não começa em 0, aparece o corte (//) num troço curto do eixo, entre a base e o primeiro valor. Para obrigar a começar em 0, usar `zero:1`. Barras e colunas começam sempre em 0.
- O `historico.json` guarda uma cópia completa dos dados de cada gráfico sempre que mudam (`snap`), para o ano anterior não se perder quando sai um ano novo.

## Antes de publicar

- Correr `python3 build.py` numa cópia do repositório e confirmar que não há erros.
- Abrir a página gerada e confirmar que não há erros de JavaScript.
