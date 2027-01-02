# Correspondência inglês -> Aprumo

Material de treino em inglês, traduzido termo a termo: cada conceito
que a IA conhece em inglês tem exatamente um equivalente em português
na Aprumo. Sinônimos em inglês (`length`/`size`/`count`/`len`) caem
todos no mesmo equivalente (`quantidade`) — é assim que o repertório
em inglês vira repertório em português sem perder conceito e sem
inventar sinônimo novo. Fonte única: `correspondencia.json`, indexada
no `mapa.db`; este arquivo é gerado dela, não editar na mão.

Consulta: `python3 consultar.py --ingles match length` ou
`python3 consultar.py --aprumo caso`.

## palavra-chave

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| fn / function / def | função |  |
| let / const | seja | constante; imutável por padrão |
| var / mut | variável | só local, nunca global |
| return | retorne |  |
| if | se |  |
| else | senão | obrigatório: se é expressão |
| match / switch | caso | exaustivo, conferido pelo compilador |
| try | tente | propagate, ? operator; propaga Resultado/Opcional, não é exceção |
| module | módulo |  |
| import / use | importe | sempre nomeado, sem curinga |
| type | tipo |  |
| struct / record / class | registro | data only; sem herança, sem método escondido |
| enum / union / sum type | variantes |  |
| newtype / distinct type | distinto |  |
| public / export | público |  |
| private | (padrão, sem palavra) | o que não é público já é privado |
| test | teste |  |
| assert | verifique |  |
| main | principal | declara as capacidades que o hospedeiro entrega |
| true | verdadeiro |  |
| false | falso |  |
| and | e |  |
| or | ou |  |
| not | não |  |
| scope | escopo | concorrência estruturada, fase 2 |
| spawn | dispare | só dentro de escopo, nada solto |
| await | aguarde |  |
| for each / for loop | para cada | uma forma só; com índice: para cada nome, índice em coleção |
| break | pare | só dentro de para cada; fora é APR509 |
| continue | continue | só dentro de para cada; fora é APR509 |

## conceito

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| async | (sem palavra) | sem coloração assíncrona: tarefa mora no escopo |
| exception / throw / raise | (não existe) | tradução literal: exceção; conceito recusado, erro esperado é Resultado |
| exception / exemption | exceção | tipo variantes com ExceçãoPara(Admin), tratada no caso |
| exception / unless | se / caso | em português a exceção à regra se diz com se: recuse as entradas, se for admin aceite a entrada; no código é se/senão ou caso, sem palavra exceção |
| any / dynamic | (não existe) | tipo sempre declarado ou inferido com nome; dado de intercâmbio é tipado pelo registro, mapa solto não entra (7.17) |
| path | caminho |  |
| folder / directory | pasta |  |
| file | arquivo |  |
| checked arithmetic | resultado(...) | dentro dos parênteses a conta avalia conferida e devolve Certo ou Erro; fora, conta devolve número direto |
| decimal literal | 19_90 | sublinhado ocupa o lugar da vírgula decimal brasileira, sem competir com a vírgula de argumentos; ponto separa milhar: 1.000_00 |
| scientific notation / exponent notation | número com escala (64 milhões, 1_5 bilhões) | mantissa + palavra de magnitude em português: mil, milhão/milhões, bilhão/bilhões, trilhão/trilhões, com concordância conferida (APR006); sem fileira de zeros e sem 6.4e7 |
| percent / percentage | 10% | literal Decimal dividido por 100; Decimal.para_percentual escreve, grande em escala (64 milhões por cento) |
| synonym | sinônimo | do tesauro pt-BR, só do sentido ancorado pela forma declarada; seção conjunta embutida na compilação |
| acronym / abbreviation | abreviação | forma declarada ou prefixo único de pelo menos três letras |
| generational handle / version stamp | bilhete | geração+versão conferidos antes de tocar a fileira; bilhete vencido é recusado sem tocar memória errada |
| pi | Flutuante.pi() | constante nomeada sem capacidade; nunca aproximação digitada |
| tau | Flutuante.tau() | exatamente o dobro de pi em double |
| Euler's number | Flutuante.e() | constante nomeada; e sozinho é a conjunção da língua |
| golden ratio | Flutuante.proporção_áurea() | (1 + raiz(5)) / 2 em double |
| infinity | Flutuante.infinito() | valor especial de Flutuante, sem capacidade |
| NaN | Flutuante.não_número() | diferente de si mesmo; domínio inválido devolve direto |
| enumerate | para cada nome, índice em | enumerar é a forma com índice do para cada, sem método concorrente |
| zip | (sem método) | parear não entra nesta fatia; índice do para cada com obter cobre, sem tipo par |
| alpha | alfa | alfa reto 0-255; sobre(fundo) compõe, com_alfa troca |
| draw / paint / render | desenhar | métodos da Imagem: preencher, ponto, linha, retângulo, círculo, elipse, triângulo, polígono |
| antialiasing / coverage / supersampling | cobertura | superamostragem fixa 4x4, alfa efetivo = alfa × cobertura |
| outline / stroke (shape) | contorno | retângulo_contorno e círculo_contorno |
| big-endian / byte order | maior_primeiro | maior_primeiro verdadeiro = octeto mais significativo primeiro; falso = little-endian |
| angle / radians | ângulo | ângulo sempre em radiano; grau não tem forma canônica |
| bounding sphere (acceleration) | esfera envolvente | malha, grupo e transformada cortam o raio antes de testar cada triângulo |
| frame | quadro | imagem de um instante; cena é função do tempo |
| frame rate / fps | quadros_por_segundo | ritmo do vídeo como dado declarado |
| animation / animate | animação por tempo | quadro calculado de t: posição, rotação, escala, luz e câmera |
| dithering (Floyd-Steinberg) | pontilhamento | erro de cor distribuído aos vizinhos, determinístico |
| loop (video) | laço infinito | GIF repete sem fim pelo bloco NETSCAPE |
| motion blur | borrão de movimento | fora nomeado: contorno é subquadros misturados |
| keyframe / timeline | quadro-chave / linha do tempo | fora nomeado nesta fatia; tempo é número do programa |
| font weight / bold | peso | em texto_vetorial é espessura do traço como fração do tamanho (0,13 normal, 0,20 pesado); em Fonte o peso é o arquivo (Archivo 400/700/900 são três valores) |
| letter-spacing / tracking | espaçamento | acréscimo entre glifos em pontos em texto_vetorial, pode ser negativo |
| antialiasing / coverage | cobertura suave | texto vetorial, arredondado e cartão por distância; texto_fonte por superamostragem 4x4 com máscara de subamostras |
| adaptive palette / median cut quantization | paleta adaptativa | 255 cores por corte mediano determinístico sobre amostra dos quadros no para_gif, índice 255 reservado ao transparente, substituindo o cubo fixo 3-3-2 |
| frame differencing / disposal method | diferença entre quadros (partes do Vídeo e recorte do GIF, 7.13) | só o recorte do que mudou fica guardado; fundo parado não acumula |
| baseline | linha de base | y de texto_fonte é a linha de base, não o topo da caixa alta como em texto_vetorial |
| units per em / em size / font size | Fonte.unidades_por_em / tamanho | escala do desenho é tamanho dividido por unidades_por_em |
| glyph / composite glyph | glifo / glifo composto | composto monta componente com escala, matriz 2x2, encaixe por ponto e métrica emprestada; quantidade em fonte.quantidade_glifos() |
| .notdef / missing glyph / tofu | glifo 0 | código sem mapa usa o .notdef da própria fonte com o avanço dele; na Archivo é vazio, avança e não pinta |
| kerning / hinting / shaping / ligature | fora nomeado (7.15) | avanço é só o de hmtx; sem ajuste de par, sem ajuste à grade e sem modelagem de texto; acento pré-composto é glifo do arquivo |
| CFF / OpenType OTTO / variable font / font collection | ErroDeFonte.FormatoNãoAceito | contorno cúbico, coleção ttcf e cmap sem formato 4 são erro nomeado na carga, nunca quebra |
| responsive design / media query | folha gerada responsiva | grade auto-fit, clamp e @media de tela estreita nascem na para_css; consulta nomeada pelo programa é fatia futura |
| flexbox / grid layout | cabeçalho flexível / classe grade | layout da folha gerada; eixo nomeado em português é fatia futura |
| fetch / HTTP request | fora nomeado (7.16) | rede no navegador não entrou; Rede é capacidade do hospedeiro, servidor é Servidor/ServiçoDeRede (7.18) |
| server / routes | Servidor (capacidade) + ServiçoDeRede/RotaDoServiço | rota/pedido/resposta como dado; rotear puro, soquete só pela capacidade (7.18) |
| JSON | para_json / Tipo.de_json(texto) | dado tipado pelo registro/variante declarado; analisar devolve o tipo ou ErroDeDado com caminho, nunca mapa solto (7.17) |
| XML | para_xml / Tipo.de_xml(texto) | árvore tipada pelo esquema; DOCTYPE recusado, lógico verdadeiro/falso (7.17) |
| YAML / config file | para_yaml / Tipo.de_yaml(texto) | subconjunto seguro; esquema decide o escalar, on/sim não viram lógico; âncora/etiqueta fora nomeados (7.17) |
| GraphQL query / schema | Consulta + consultar/consultar_texto | seleção conferida contra registro/variante; esquema é o tipo declarado, resposta JSON só com o pedido (7.17) |
| goroutine / channel / actor / process | escopo/dispare (reservado) | concorrência estruturada já reservada; canal/processo nomeado em português é a fatia |
| ownership / borrowing / lifetime | posse (proposto) | Aprumo é imutável por padrão; posse explícita só onde houver recurso/mutação local |
| trait / interface / protocol | capacidade declarada (proposto) | contrato nomeado sem herança; registro continua só dado |
| async / await / promise / future | aguarde (reservado) | sem coloração assíncrona: tarefa mora no escopo |
| stream / observable | fluxo (proposto) | sequência no tempo com cancelamento dentro do escopo |
| generics / type parameters | fora nomeado (seção 13) | genérico do usuário além do núcleo continua fora por decisão |
| macro / metaprogramming | (não existe) | recusado pelo desenho; gerador de código é ferramenta, não macro |
| exception | (não existe) | já traduzido: erro esperado é Resultado |
| alias (GraphQL) | apelido: campo | na sintaxe da consulta; campo repetido sem apelido recusa |
| inline fragment / union fragment | ... quando Construtor { ... } | fragmento sobre variante, conferido contra os construtores do tipo |
| __typename / introspection | __tipo | nome do tipo registro/variante; introspecção além disso fora nomeada |
| session / cookie | fora nomeado (7.18) | sessão como valor com dono é fatia futura; nada de global |
| parallel rendering / multicore | Vídeo.renderizar(quantidade, ritmo, quadro) | quadro é função pura do índice; hospedeiro paraleliza nos núcleos, resultado idêntico |
| static background / cached layer | fundo congelado do MontadorDeVídeo | princípio do MontadorDeImagem/congelar() aplicado ao vídeo |

## tipo

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| string / str | Texto |  |
| int / integer | Inteiro |  |
| float / double | Flutuante | nunca para dinheiro |
| decimal / money | Decimal |  |
| bool / boolean | Lógico |  |
| bytes / bytearray | Octetos |  |
| date / datetime | Data |  |
| duration | Duração |  |
| unit / void / NoneType | Unidade |  |
| list / array / vec | Lista |  |
| map / dict / hashmap | Mapa |  |
| set | Conjunto |  |
| option / maybe / optional | Opcional |  |
| result / either | Resultado |  |
| range | Intervalo | Intervalo.de(início, fim) fim exclusivo; com_passo para passo; vazio sem erro |
| grid / matrix | Grade | Grade<T> largura × altura, ordem de leitura; para cada entrega linha |
| color | Cor | canal Inteiro 0-255 com clamp; Cor.rgba/rgb, campos vermelho/verde/azul/alfa |
| gradient | Gradiente | linear/radial de duas cores e de_paradas com paradas múltiplas; cor_em(parte) |
| gradient stop / color stop | Parada | Parada.de(posição, cor) |
| point | Ponto | posição x/y Flutuante; y para baixo na tela |
| vector | Vetor | deslocamento x/y; comprimento, normalizar, girar |
| transform / affine transform | Transformação | identidade, transladar, girar, escalar, cisalhar, compor, aplicar |
| image / canvas / bitmap | Imagem; na página, Elemento.tela (canvas do jogo, 7.19) | grade de Cor desenhável; desenho devolve imagem nova em lote |
| noise / value noise / fbm | Ruído | Ruído.com_semente, valor2d em [-1,1], fbm com oitavas; determinístico |
| blend mode | Mistura | modo fechado por construtor: normal/multiplicar/tela/sobrepor/luz_suave/adicionar/escurecer/clarear/diferença; nunca texto solto |
| light / directional light | Luz | Luz.direcional(direção, cor, intensidade); direção aponta da superfície para a luz |
| material / PBR material | Material | Material.de(cor_base, rugosidade, metalicidade, relevo, iridescência) |
| canvas builder / batch drawing | MontadorDeImagem; jogo de coleta: Jogo.coleta + Interação.jogo (7.19) | montador mutável local: pinta no lugar, congelar() entrega Imagem; desenho devolve Unidade |
| video / movie | Vídeo | quadros + ritmo como dado, ritmo preso em 1-60 |
| font / typeface | Fonte | fonte TTF validada como valor; octetos como dado, arquivo lido pela capacidade (fatia 22, seção 7.15) |
| web page / page | Página | página web como dado imutável; HTML/CSS/JS são saída gerada (7.16) |
| element / DOM node | Elemento | construtor fechado: cabeçalho, navegação, seção, cartão, formulário; sem HTML solto |
| stylesheet / style declarations | Estilo | declarações como dado seguro; fora da forma segura é descartada na geração |
| event listener / click handler | Interação | comportamento fechado por construtor; sem JavaScript livre |
| request / HTTP request object | PedidoDoServiço | método em português (obter/enviar/...), caminho, corpo, consulta, cabeçalho, parâmetro |
| response / HTTP response | RespostaDoServiço | estado/corpo/tipo de conteúdo como dado; construtores json/texto/página/erro |

## construtor

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| some | Algum |  |
| none / null / nil / undefined | Nenhum | só dentro de Opcional; nulo solto não existe |
| ok | Certo |  |
| err / error value | Erro |  |
| scene | Cena | cena imutável como dado: fundo, formas e luzes; com_forma/com_luz devolvem cena nova |
| render / ray tracing | Cena.renderizar | traçador de raios próprio: raio primário, sombra por raio e rebote de reflexo até dois saltos, amostras determinísticas |
| camera / field of view | Câmera.de | posição, olhar_para, cima e campo_visão vertical em radianos preso a [0,05; 2,8] |
| geometry / solid | Forma | sólido fechado por construtor; forma inválida nunca é acertada pelo raio |
| sphere | Forma.esfera | centro, raio e superfície |
| ellipsoid | Forma.elipsoide | centro, raios por eixo e superfície; copa e corpo nascem daqui |
| box | Forma.caixa | caixa alinhada aos eixos: centro e meias-medidas |
| plane / ground plane | Forma.plano | plano infinito por ponto e normal; chão da cena |
| cylinder | Forma.cilindro | cilindro finito com tampas: base, eixo, raio e altura; tronco da árvore |
| triangle / mesh face | Forma.triângulo | triângulo avulso; malha de triângulos é Forma.malha (fatia 19), malha importada de arquivo fora nomeado |
| texture (procedural) | Textura | textura procedural fechada: lisa, xadrez, listras, ruído com semente, pontos; sem imagem externa |
| surface / shader | Superfície | material + textura; albedo é cor da textura multiplicada pela cor_base do material |
| bump mapping / normal perturbation | Material.relevo | gradiente do ruído perturba a normal antes de sombrear; casca de laranja e de árvore |
| point light | Luz3.pontual | atenua com intensidade/(1+0,05·d²) |
| directional light (3D) | Luz3.direcional | direção da superfície para a luz, sem atenuação |
| ambient light | Luz3.ambiente | soma sem direção, além da base fixa de 5% do albedo |
| shadow ray / cast shadow | sombra projetada | raio do ponto para cada luz; forma no caminho apaga difusa, especular e iridescência daquela luz |
| reflection bounce | rebote de reflexo | raio refletido traçado de novo até dois saltos, peso de Fresnel, rugosidade e metalicidade |
| albedo / diffuse color | albedo | cor da textura × cor_base do material, canal a canal |
| vector3 / point3 | Vetor3 / Ponto3 | deslocamento e posição no espaço são tipos distintos; ponto menos ponto é vetor |
| mesh | Forma.malha | vértices Lista<Ponto3> e triângulos Lista<Inteiro> de três em três, anti-horário visto de fora; índice inválido ou degenerado é ignorado |
| vertex / index buffer | vértices / triângulos | dado explícito da malha: posição por vértice, face por índice; sem UV nesta fatia |
| smooth normal / vertex normal | normal suave | calculada da própria malha na construção, média das faces ponderada pela área, interpolada no triângulo |
| winding order | ordem anti-horária de fora | é a ordem dos índices que aponta a normal para fora; invertida sombreia como lado de dentro, sem correção silenciosa |
| group / object / prefab | Forma.grupo | objeto reutilizável definido uma vez: várias formas e malhas como um valor só |
| instance / transform (position rotation scale) | Forma.transformada | instância consistente do objeto: posição, rotação em radianos x depois y depois z, escala por eixo; escala zero ou não-finita nunca acerta |
| latent space / weights (generative model) | saber latente nos pesos | o gerador sabe o detalhe de forma estatística nos pesos, não como código legível; traduzir é tornar explícito como dado na Aprumo |
| transmission / refraction (glass) | Material.vidro / transmissão | o raio atravessa dobrando pela lei de Snell, índice 1,5, misturado pelo Fresnel |
| subsurface scattering (skin) | Material.pele / subsuperfície | difusa abraça além do terminador e luz de trás vaza pela borda |
| anisotropy (hair, brushed metal) | Material.cabelo / anisotropia | brilho estica ao longo da tangente, não ponto redondo |
| fabric / cloth material | Material.tecido | fosco, relevo alto, subsuperfície leve |
| worn metal / roughness map look | Material.metal_gasto | metal com rugosidade e relevo de desgaste |
| physical material / PBR material | Material.físico | rugosidade, metalicidade, relevo, iridescência, transmissão, subsuperfície e anisotropia como dado |
| area light / soft shadow | Luz3.área | janela com raio; sombra suave pela fração visível amostrada em seis pontos determinísticos |
| depth of field / aperture / focal distance | Câmera.fotográfica | abertura e foco: amostras no disco da lente convergem no plano de foco |
| load font / font file / TrueType / TTF | Fonte.de | Fonte.de(octetos) -> Resultado<Fonte, ErroDeFonte>; parser nosso cmap formato 4 e glyf simples/composto, validação inteira na carga |
| header | Elemento.cabeçalho |  |
| nav / navigation | Elemento.navegação | com aria-label gerado |
| main | Elemento.conteúdo_principal | um por página, por desenho do programa |
| section | Elemento.seção | identificador + filhos |
| footer | Elemento.rodapé |  |
| heading / h1-h6 | Elemento.título | nível preso em 1-6 |
| paragraph | Elemento.parágrafo | texto escapado na geração |
| link / anchor / href | Elemento.ligação | destino perigoso vira # |
| button | Elemento.botão | texto + identificador para a Interação |
| image / img / alt text | Elemento.imagem | alternativo obrigatório por assinatura |
| list / ul / li | Elemento.lista |  |
| card / article | Elemento.cartão | article com título e texto |
| form | Elemento.formulário |  |
| input / form field / label | Elemento.campo | rótulo ligado por for/id; tipo em português (correio, senha, número) |
| textarea | Elemento.área_de_texto |  |
| theme / color scheme / dark mode | Página.com_tema / Interação.alternar_tema | tema é Cor da casa; alternar troca data-tema claro/escuro |
| toggle class | Interação.alternar_classe | com aria-expanded |
| counter | Interação.contador |  |
| submit handler / preventDefault | Interação.mostrar_mensagem | mensagem sem recarregar, role=status |
| live filter / search filter | Interação.filtrar_lista | filtra li ao digitar |
| field selection / selection set | Consulta.campo/campo_com | seleção como dado fechado; subseleção obrigatória em campo composto |
| route / endpoint / handler registration | RotaDoServiço.obter/enviar/substituir/apagar/corrigir | GET/POST/PUT/DELETE/PATCH viram verbo português; :nome captura parâmetro |
| video builder / frame accumulator | MontadorDeVídeo (Vídeo.montador + acrescentar + congelar) | fundo congelado, camada móvel compõe, só a diferença guarda |

## capacidade

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| filesystem read / fs read | LeituraDeArquivos |  |
| filesystem write / fs write | EscritaDeArquivos |  |
| network / http client | Rede |  |
| clock / time source | Relógio |  |
| random / rng | Aleatório |  |
| environment variables / env | Ambiente |  |
| logger / log | Diário | registrar/avisar no diário de eventos |
| command line arguments / argv / args | Argumentos | Argumentos.lista() devolve Lista<Texto> sem o nome do programa; restritos_ao_vocabulario canonicaliza; falsos em teste |
| fake / mock / stub | falsa | capability; ex.: LeituraDeArquivos.falsa([...]) em teste |
| capability narrowing / restrict | restrita_a |  |
| vocabulary restriction / allowlist arguments | restritos_ao_vocabulario | canonicaliza sem acento, abreviação e sinônimo do sentido ancorado; fora recusa com sugestão, ambiguidade é erro nomeado |

## método

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| read_text / read_file | ler_texto |  |
| write_text / write_file | escrever_texto |  |
| trim / strip | aparar |  |
| length / size / count / len | quantidade | um nome só para os quatro sinônimos |
| split | separar |  |
| join | juntar |  |
| contains / includes | conter |  |
| keys | chaves |  |
| values | valores |  |
| get | obter | map; devolve Opcional, nunca nulo |
| parse | analisar | devolve Resultado |
| format | para_texto | value to text |
| map | transformar | transform each |
| filter | filtrar |  |
| reduce / fold | reduzir |  |
| find / search | buscar | devolve Opcional |
| sort | ordenar |  |
| first / head | primeiro | devolve Opcional |
| last | último | devolve Opcional |
| is_empty | está_vazio |  |
| push / append / add | acrescentar | devolve coleção nova, não muta |
| remove / delete | remover | devolve coleção nova |
| now | agora | clock |
| today | hoje |  |
| choose / pick | escolher | random |
| shuffle | embaralhar |  |
| seed | semente | random |
| rename | mudar_nome | file; renomear não está no dicionário; composto verbo_objeto |
| exists | existe | file |
| sin | seno | Flutuante, ângulo em radiano: x.seno() |
| cos | cosseno | Flutuante, ângulo em radiano: x.cosseno() |
| tan | tangente | Flutuante, ângulo em radiano: x.tangente() |
| asin | arco_seno | fora de [-1, 1] devolve não-número |
| acos | arco_cosseno | fora de [-1, 1] devolve não-número |
| atan | arco_tangente |  |
| atan2 | arco_tangente2 | y.arco_tangente2(x), quadrante pelos sinais |
| exp | exponencial | grande demais devolve infinito |
| log / ln | logaritmo | natural; log(0) é -infinito, negativo é não-número |
| log10 | logaritmo10 |  |
| log2 | logaritmo2 |  |
| pow | potência | base.potência(expoente); inválida devolve não-número |
| sqrt | raiz_quadrada | negativo devolve não-número |
| cbrt | raiz_cúbica | aceita negativo |
| hypot | hipotenusa | a.hipotenusa(b), sem estouro intermediário |
| abs | absoluto | Flutuante e Inteiro; Inteiro no menor valor é estouro definido |
| sign / signum | sinal | mesmo tipo: -1, zero ou 1 |
| min | mínimo | dois valores; Flutuante propaga não-número |
| max | máximo | dois valores; Flutuante propaga não-número |
| clamp | limitar | x.limitar(mínimo, máximo) |
| floor | piso | devolve Flutuante |
| ceil | teto | devolve Flutuante |
| round | arredondar | meio-para-par, documentado; devolve Flutuante |
| trunc | truncar | em direção a zero; devolve Flutuante |
| fract | fração | parte fracionária com o sinal do valor |
| euclidean modulo / rem_euclid | módulo_euclidiano | resto nunca negativo; Inteiro e Flutuante |
| lerp | interpolar | Flutuante.interpolar(a, b, parte); fora de [0, 1] extrapola |
| smoothstep | passo_suave | Flutuante.passo_suave(borda0, borda1, x), preso a [0, 1] |
| is_finite | é_finito |  |
| is_infinite | é_infinito |  |
| is_nan | é_não_número |  |
| to_float / as f64 | para_flutuante | Inteiro/Decimal para Flutuante: double mais próximo, escrito no código |
| float to int conversion | para_inteiro | Flutuante para Inteiro: trunca e devolve Resultado |
| float to decimal conversion | para_decimal | Flutuante para Decimal: representação mais curta que volta ao mesmo flutuante, Resultado |
| slice | fatiar | índices presos ao intervalo da lista (clamp), nunca quebra |
| reverse | inverter | devolve lista nova |
| concat | concatenar | devolve lista nova |
| generate | gerar | Lista.gerar(quantidade, função do índice); Grade.gerar(largura, altura, função de x e y) |
| repeat | repetir | Lista.repetir(valor, quantidade); quantidade menor ou igual a zero é vazia |
| insert | inserir | fora de 0 até a quantidade devolve Nenhum |
| neighbors | vizinhos | 4 ortogonais em ordem de leitura: cima, esquerda, direita, baixo |
| width | largura | Grade.largura() |
| height | altura | Grade.altura() |
| step | passo | Intervalo.com_passo(início, fim, passo); passo zero é vazio |
| line / stroke | linha | Imagem.linha(de, para, espessura, cor), cápsula de pontas redondas |
| rectangle / rect | retângulo | preenchido; retângulo_contorno é a moldura |
| circle | círculo | preenchido; círculo_contorno é o anel |
| ellipse | elipse | centro, raio_x, raio_y, rotação em radiano |
| polygon | polígono | preenchido pela regra par-ímpar; triângulo é o caso de três pontos |
| fill | preencher | compõe alfa sobre o já pintado, não substitui |
| hash / hashCode | selo | hash determinístico estável: Inteiro.selo, Texto.selo, Octetos.selo; não criptográfico |
| crc / crc32 / checksum | crc32 | Octetos.crc32() IEEE, Inteiro não-negativo; adler32 idem |
| deflate / compress / zlib | comprimir | formato zlib RFC 1950 nível 6; descomprimir devolve Resultado com ErroDeCompressão |
| inflate / decompress / unzip | descomprimir | teto de 256 MiB contra bomba de descompressão |
| png / encode png / save png | para_png | Imagem.para_png() -> Octetos, 8 bits RGBA, filtro nenhum; escrever com EscritaDeArquivos |
| read file / readFile | ler_texto | LeituraDeArquivos.ler_texto, caminho relativo restrito |
| write file / writeFile | escrever_texto | EscritaDeArquivos.escrever_texto; escrever_octetos para binário/PNG |
| random float / random() | flutuante | Aleatório.flutuante() em [0,1) determinístico da semente |
| bitwise and / & | e_bits | bits de Inteiro são métodos, sem operador novo: e_bits, ou_bits, ou_exclusivo, inverter_bits |
| shift left / << | deslocar_esquerda | deslocar_direita é aritmético; fora de 0-63 é definido |
| hex / to hex | para_hexadecimal | Cor.para_hexadecimal #RRGGBBAA; Octetos.para_hexadecimal minúsculo sem prefixo |
| length / magnitude / norm (vector) | comprimento | Vetor.comprimento(); quantidade continua sendo o tamanho de coleção |
| blend | misturar | Cor.misturar(fundo, modo, força) e Imagem.misturar(camada, modo, opacidade) |
| shade / lighting | sombrear | Cor.sombrear(normal, vista, luz, material): difusa, especular, Fresnel, iridescência |
| freeze / build | congelar | MontadorDeImagem.congelar() copia uma vez e entrega Imagem imutável |
| blur | desfocar | Imagem.desfocar(raio): caixa separável pré-multiplicada, borda presa |
| glow / bloom | brilho | Imagem.brilho(raio, força): soma cópia desfocada pesada pela luminância |
| tone mapping | mapear_tom | Imagem.mapear_tom(exposição, contraste, saturação) fílmico |
| vignette | vinheta | Imagem.vinheta(força, suavidade) por distância ao centro |
| fog / atmospheric perspective | névoa | Imagem.névoa(cor, força, base): véu em passo suave até o chão |
| bump mapping | iluminar_relevo | Imagem.iluminar_relevo(ruído, escala, força, luz): normal do gradiente do ruído |
| noise texture | textura_ruído | Imagem.textura_ruído com fbm_torcido entre duas cores pelo modo |
| luminance | luminância | Cor.luminância() Rec. 709 sobre canal normalizado |
| iridescence | iridescente | Cor.iridescente(parte, força): paleta cíclica; no sombrear pesa pelo Fresnel |
| domain warping | fbm_torcido | Ruído.fbm_torcido(x, y, oitavas, torção) determinístico |
| ridged noise | crista | Ruído.crista em [-1,1]; turbulência é |fbm| mapeado |
| overlay / composite layer | Imagem.sobrepor | camada com deslocamento e opacidade sobre o render |
| text rendering / bitmap font | Imagem.texto | fonte 5x7 embutida como dado para ficha miúda; título com arquivo usa Imagem.texto_fonte (fatia 22), sem arquivo Imagem.texto_vetorial (fatia 21) |
| easing / ease in-out | suavizar | parte.suavizar() é suavização cúbica presa em 0-1 |
| GIF encoding | Vídeo.para_gif | GIF89a nosso: paleta adaptativa de 255 cores + índice transparente, diferença entre quadros recortada na caixa do que mudou, pontilhamento, LZW próprio |
| vector font / stroke font | Imagem.texto_vetorial | fonte de traços como dado da linguagem, acento pt-BR desenhado; (texto, x, y, tamanho, peso, espaçamento, cor), y é o topo da caixa alta |
| measure text / text width | Imagem.largura_texto_vetorial | método do tipo: largura total com espaçamento, para centrar antes de desenhar |
| ease-in | suavizar_entrada | parte ao cubo, presa em 0-1: começa devagar |
| ease-out | suavizar_saída | 1-(1-parte) ao cubo, presa em 0-1: termina devagar |
| ease-in-out (cubic) | suavizar_entrada_saída | cúbica dos dois lados, presa em 0-1 |
| linear gradient (vertical) | Imagem.gradiente_vertical | preenche a imagem de cima para baixo compondo sobre o fundo; gradiente_retângulo faz num retângulo |
| rounded rectangle / border-radius | Imagem.retângulo_arredondado | forma pela distância com sinal, raio preso à metade do menor lado |
| card / drop shadow / box-shadow | Imagem.cartão | arredondado com sombra suave deslocada para baixo; alfa da cor da sombra manda |
| crossfade / dissolve transition | Imagem.transicionar | mistura cruzada ponto a ponto com parte presa em 0-1; fora da outra vale transparente |
| outline font / filled glyph / text with font | Imagem.texto_fonte | (fonte, texto, x, y, tamanho, cor); (x, y) é a origem da linha de base, tamanho é o corpo (em) em pontos; montador tem o mesmo comando devolvendo Unidade |
| measure text with font / advance width | Fonte.largura | fonte.largura(texto, tamanho) soma avanços de hmtx vezes a escala, para centrar antes de desenhar |
| ascender / descender / line height | Fonte.ascendente / Fonte.descendente / Fonte.altura_linha | métricas do hhea em pontos no tamanho dado; descendente é profundidade positiva abaixo da base |
| class / className | com_classe | devolve Elemento novo; classe só com letra, dígito, hífen, sublinhado |
| id / identifier | com_identificador |  |
| inline style | Elemento.com_estilo | estilo como dado no elemento |
| CSS rule / selector | Página.com_estilo | classe + Estilo viram regra na folha gerada |
| render to HTML / innerHTML | para_html | gera documento inteiro escapado; innerHTML solto não existe |
| serialize / encode / marshal | para_json/para_xml/para_yaml | codifica pelo tipo declarado; Flutuante não finito é ErroDeDado.NãoRepresentável |
| deserialize / decode / unmarshal / parse JSON | Tipo.de_json/de_xml/de_yaml | devolve Resultado<Tipo, ErroDeDado>; campo ausente/desconhecido/repetido nomeado com caminho |
| query variables | consultar_com_variáveis | variável $nome só Inteiro (limite/deslocamento), entregue como Mapa<Texto, Inteiro> |
| router / dispatch | ServiçoDeRede.atender | roteamento puro e testável sem soquete; 404/405/500 JSON da casa |
| listen / serve / bind port | Servidor.servir/servir_uma | capacidade: só hospedeiro entrega a real; falso só em teste; 127.0.0.1 nesta fatia |
| path parameter / route param | pedido.parâmetro(nome) | segmento :nome do modelo de caminho |
| query string parameter | pedido.consulta(nome) | consulta ?nome=valor como Mapa<Texto, Texto> |

## comando

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| check | aprumo verificar | command |
| format | aprumo formatar | command |
| test | aprumo testar | command |
| run | aprumo executar | command |
| context pack for AI | aprumo contexto | gramática + assinaturas + esta correspondência, num arquivo só |
| api listing | aprumo api |  |

## ferramenta

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| build profile / release mode | --perfil rapido / --perfil arvore | bifurcação: rapido é o trem-bala de projeto pequeno e rápido, arvore é a árvore que floresce de projeto grande; mesma língua e semântica |

## intérprete

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| foreign function interface / FFI | a intérprete | categoria: negociação; não é tradutor de palavra: conhece a língua estrangeira e a Aprumo e traz o sentido (exceção vira Resultado, nulo vira Nenhum, mutação vira versão nova) |
| dynamic library / shared library | BibliotecaEstrangeira | aberta só pela capacidade Estrangeiras, pelo nome simples exato; restritas_a estreita e compõe interseção |
| symbol / exported function | declarar | biblioteca.declarar(nome, assinatura em português) devolve FunçãoEstrangeira ou ErroEstrangeiro.SímboloNãoEncontrado |
| function signature / prototype | assinatura | declarada em português como texto: inteiro32(ponteiro,texto); até 8 parâmetros, sem retorno octetos |
| handle | bilhete | posse na fronteira: fechar() sobe a geração e função/ponteiro/célula velhos são BilheteVencido sem tocar a biblioteca fechada |
| null pointer | Nenhum | retorno ponteiro nulo volta nulo e como_ponteiro() devolve Nenhum, com caso cobrado; nulo nunca solto na Aprumo |
| out parameter | célula | ValorEstrangeiro.célula() é o lugar de saída; conteúdo() lê a versão nova depois da negociação |
| buffer | memória | ValorEstrangeiro.memória(n) zerado; mutação estrangeira mora nele e a leitura devolve cópia nossa |
| struct layout / field offset | planta estrangeira | deslocamento e tamanho declarados pela intérprete com procedência de cabeçalho/versão/plataforma; planta errada pode quebrar o processo e não vira Resultado |
| calling convention / ABI | assinatura declarada | a ponte chama pela convenção da plataforma (libffi no nativo); assinatura mentida é fronteira insegura nomeada |
| callback | fora nomeado | callback estrangeiro não entrou na fatia 17; contorção é cliente extern "C" sem callback |
| variadic function | fora nomeado | variádica não entrou; declare a forma fixa que a negociação usa |
| exception (foreign) | Resultado | estado/exceção estrangeira traduz para Resultado na intérprete; exceção C++ atravessando a fronteira está fora nomeado |
| wrapper / binding | intérprete | módulo legível em Aprumo por cliente estrangeiro, com API em português; chamar mora dentro dele |
| enhance / sharpen / blur (image filter) | efeito pronto | produto negociado: GraphicsMagick entrega realce/nitidez/desfoque/relevo/óleo/carvão; cena, cor, ordem e força são decisão da Aprumo |

## página web

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| code block / pre | Elemento.código | bloco de código escapado como dado (7.16) |
| video element | Elemento.vídeo | vídeo com controles, origem conferida (7.16) |
| game (playable) | Jogo.coleta e Jogo.labirinto (gêneros fechados, 7.19/7.20) | jogo é dado sobre a página; JS gerado, nunca escrito à mão |
| game loop / requestAnimationFrame | laço gerado por Interação.jogo | passo de tempo limitado; lógica Aprumo no navegador espera WASM |
| keyboard input | controles gerados do jogo (setas/WASD, P pausa, R reinicia) | sem ouvinte solto fora de Interação |
| score / timer (game) | placar e mensagem nomeados em Interação.jogo | estado também em dataset da tela |
| pause / restart (game) | P pausa, R reinicia, gerado por Interação.jogo | partida reproduzível: primeiro alvo fixo, demais de semente fixa |
| sprite / physics engine | figura pré-desenhada gerada no labirinto (7.20), recortada pela profundidade; física fora nomeada | inimigo e objeto são desenho gerado ordenado por distância; sem motor de física |
| first-person shooter / FPS | Jogo.labirinto (primeira pessoa como dado, 7.20) | mapa em português linha a linha; raio por coluna gerado, fase e arte de quem escreve |
| raycasting | raio por coluna gerado por Interação.jogo | DDA sobre a grade do mapa, textura procedural 64x64 amostrada por coluna, chão/teto projetados, névoa |
| level map / tile map (game) | mapa: Lista<Texto> de Jogo.labirinto | # pedra, % metal, & pedra escura, J jogador, I inimigo, C chave, P porta, S saída, M munição, V vida |
| health / ammo / key / door (game) | vida, munição, chave e porta no estado gerado | placar nomeado e dataset da tela; porta só abre com a chave |
| touch controls (game) | botões de toque gerados sobre a tela | mover, virar, atirar e usar no celular, sem ouvinte solto fora de Interação |

## pet de tela

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| desktop pet / virtual pet | Pet.corvo(nome, tamanho) (7.21) | janela transparente sempre no topo; personagem e frases de quem escreve |

## rede neural pulsada

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| spiking neural network (SNN) | Cérebro.pulsado(neurônios, semente) | integração e disparo com vazamento; canais nomeados em português |

## neurônio de integração e disparo com vazamento

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| leaky integrate-and-fire neuron | Cérebro.estimular(canal, força) | dispara ao cruzar o limiar e volta ao repouso |

## motor de emoção

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| emotion engine / mood | Cérebro.emoção() | feliz, contente, curioso, observando, bravo, triste, assustado, dormindo |

## aprendizado por recompensa

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| reinforcement / reward learning | Cérebro.aprender(recompensa) | carinho reforça pesos; consequência enfraquece |

## janela sempre no topo

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| always on top / overlay window | programa gerado por Pet.para_c() | transparente, sem moldura, formato do pet |

## geometria de janela / pouso em barra de título

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| window geometry / title bar landing | Plataforma.de(x, y, largura) | só geometria; nunca título nem conteúdo |

## tempo ocioso

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| idle time | ambiente do programa gerado | privacidade: cursor, ociosidade e nome do processo; nada sai da máquina |

## bandeja do sistema

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| system tray | menu da bandeja no programa gerado (Windows) | no Linux/X11 o menu do pet cobre, nomeado |

## pânico

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| panic hotkey / kill switch | Ctrl+Alt+Shift+B no programa gerado | desliga na hora e fica desligado até religar |

## memória local persistente

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| persistent memory (pet) | Cérebro.para_texto() / Cérebro.de_texto(texto) | pesos e contadores em arquivo local; escrever é capacidade |

## corpo físico / gravidade / quique

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| physics body / gravity / bounce | Corpo.passo(segundos, gravidade, chão, plataformas) | puro e testável na língua |

## permissão de sobreposição

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| overlay permission / draw over other apps | programa gerado por Pet.para_android() | explicada em português na tela de controle antes de pedir; só para a carinha aparecer por cima |

## serviço em primeiro plano do pet

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| foreground service (pet) | notificação do programa gerado por Pet.para_android() | ações travessura, dormir e desligar (pânico) na notificação |

## pet de tela no celular

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| mobile desktop pet / screen pet app | Pet.para_android() | aplicativo Android completo gerado; carinho por vaivém do dedo, memória só no aparelho, sem rede |

## banco

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| time-travel database | BancoVersionado | ler qualquer versão antiga pelo caminho de pais |
| versioned database / branching database | BancoVersionado.gravar(pai, chave, valor, mensagem) | cada gravação é ramo imutável a partir do pai, só a diferença |
| snapshot | BancoVersionado.instantâneo(versão) | mapa materializado daquela versão |
| branch (version) | versão filha de um pai | ramo isolado: gravar a partir de versão antiga não toca as outras |
| commit | gravar com mensagem | mensagem mora na versão, histórico devolve o caminho |
| merge (branches) | não existe nesta fatia | fusão de ramos divergentes fora nomeada, sem chute |

## serviço

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| stateful service / state handler | ServiçoDeRede.com_banco(banco, tratador) | tratador puro devolve RespostaDoBanco; hospedeiro troca a referência |

## agente

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| sandbox | CaixaDeAreia | política como dado: nasce fechada, hospedeiro abre nome a nome |
| Model Context Protocol / MCP | aprumo mcp | servidor MCP por stdio com ferramentas em português |
| tool calling | executar_aprumo / verificar_aprumo / contexto_aprumo | ferramentas do servidor MCP da caixa |
| capability-based security | manifesto da assinatura conferido contra a concessão | sem concessão, a capacidade fisicamente não chega ao script |
| allowlist (capabilities) | CaixaDeAreia.permitir(nome) | abrir nome a nome; Estrangeiras e Servidor nunca entram |
| timeout (sandbox) | APR702 tempo esgotado na caixa | laço sem fim termina nomeado, sem travar o servidor |

## jogo

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| boolean operation | Jogo.labirinto_realista técnica operacao-booleana (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| bevel | Jogo.labirinto_realista técnica chanfro (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| modular kit | Jogo.labirinto_realista técnica kit-modular (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| triplanar mapping | Jogo.labirinto_realista técnica projecao-triplanar (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| displacement mapping | Jogo.labirinto_realista técnica deslocamento (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| set dressing | Jogo.labirinto_realista técnica ambientacao (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| path tracing | Jogo.labirinto_realista técnica tracado-de-caminhos (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| denoiser | Jogo.labirinto_realista técnica reducao-de-ruido (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| airborne dust | Jogo.labirinto_realista técnica poeira-em-suspensao (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| anisotropy | Jogo.labirinto_realista técnica anisotropia (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| edge wear | Jogo.labirinto_realista técnica desgaste-de-borda (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| holographic sight | Jogo.labirinto_realista técnica mira-holografica (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| spring recoil | Jogo.labirinto_realista técnica recuo-por-mola (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| dynamic light | Jogo.labirinto_realista técnica luz-dinamica (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| rigid body | Jogo.labirinto_realista técnica corpo-rigido (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| fluid simulation | Jogo.labirinto_realista técnica simulacao-de-fluidos (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| heat haze | Jogo.labirinto_realista técnica distorcao-de-calor (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| parallax mapping | Jogo.labirinto_realista técnica paralaxe (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| ricochet | Jogo.labirinto_realista técnica ricochete (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| Voronoi fracture | Jogo.labirinto_realista técnica fratura-de-voronoi (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| procedural destruction | Jogo.labirinto_realista técnica destruicao-procedural (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| auto exposure | Jogo.labirinto_realista técnica exposicao-automatica (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| anamorphic flare | Jogo.labirinto_realista técnica flare-anamorfico (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| film grain | Jogo.labirinto_realista técnica grao-de-filme (7.24) | técnica nomeada como dado em português, mecanismo no construtor nosso |
| instancing | Jogo.labirinto_realista técnica instanciamento (7.24) | truque nomeado do reel three.js trazido como mecanismo |
| ray marching | Jogo.labirinto_realista técnica marcha-de-raios (7.24) | truque nomeado do reel three.js trazido como mecanismo |
| occlusion shadow | Jogo.labirinto_realista técnica sombra-por-oclusao (7.24) | truque nomeado do reel three.js trazido como mecanismo |
| camera shake | Jogo.labirinto_realista técnica tremor-de-camera (7.24) | truque nomeado do reel three.js trazido como mecanismo |
| procedural vegetation | Jogo.labirinto_realista técnica vegetacao-procedural (7.24) | truque nomeado do reel three.js trazido como mecanismo |
| volumetric light shaft | Jogo.labirinto_realista técnica feixe-volumetrico (7.24) | truque nomeado do reel three.js trazido como mecanismo |
| pixel ratio cap | Mundo.limitar_pixels (7.26) | desenha só o que a tela mostra |
| instanced mesh | Mundo.instanciar_repetidos (7.26) | mil árvores, um desenho só |
| fog + view distance | Mundo.distância_de_vista (7.26) | o que tá longe não desenha |
| merge geometry | Mundo.juntar_partes (7.26) | junta a casa num pedaço só |
| texture atlas | Mundo.atlas_de_texturas (7.26) | uma imagem serve pra tudo |
| LOD / level of detail | Mundo.detalhe_por_distância (7.26) | longe, simplifica |
| shadow map | Mundo.sombra_pequena (7.26) | sombra bonita sem pesar |
| baked light | Mundo.luz_assada (7.26) | luz pronta, não calcula de novo |
| object pool | Mundo.reserva_de_objetos (7.26) | reaproveita, não cria de novo |
| delta time | Mundo.tempo_por_quadro + Mundo.passo (7.26) | mesma velocidade em qualquer aparelho |
| frustum culling | Mundo.cortar_fora_do_quadro (7.26) | atrás de você, não desenha |
| occlusion culling | Mundo.cortar_escondidos (7.26) | escondido atrás do muro não desenha |
| automatic quality | Mundo.qualidade_automática (7.26) | se pesar, alivia sozinho |
| attack assist | Impacto.com_mira_assistida (7.26) | golpe mira sozinho |
| slash trails | Impacto.com_rastro_da_lâmina (7.26) | rastro de luz na lâmina |
| blade impact | Impacto.com_trava_no_contato (7.26) | espada trava ao encostar |
| hit sparks | Impacto.com_faíscas (7.26) | faísca no ponto do corte |
| shockwave | Impacto.com_onda_de_choque (7.26) | anel de ar empurra em volta |
| landing dust | Impacto.com_poeira_ao_pousar (7.26) | poeira em cada pisada |
| enemy reaction | Impacto.com_reação_do_inimigo (7.26) | inimigo cambaleia |
| debris burst | Impacto.com_estilhaços (7.26) | folhas, lascas e pedrinhas |
| hit flash | Impacto.com_clarão_no_alvo (7.26) | inimigo pisca branco |
| hit stop | Impacto.com_congelamento_no_golpe (7.26) | tempo congela no golpe forte |
| impact sounds | Impacto.com_som_de_impacto (7.26) | som feito em código, sem arquivo |
| state machine (mission) | Missão (7.26) | missão em fases sem prender o jogador |
| proximity trigger | Mundo.perto (7.26) | conversa que não segura você |
| off-screen indicator | Mundo.direção_do_objetivo (7.26) | jogo aponta o lado certo |
| ground decals | Mundo.com_pegada (7.26) | pegada conta a história antes do monstro |
| collectibles | Mundo.com_coletável + Mundo.coletar (7.26) | quem sai do caminho é recompensado |
| ease with overshoot | Mundo.abertura_com_ultrapassagem (7.26) | passa do ponto e volta |
| enemy AI state machine | Criatura (7.26) | criatura decide uma coisa de cada vez |
| attack telegraph | Criatura.avisar_ataque (7.26) | ela avisa onde vai bater |
| vulnerability window | Criatura.guarda_aberta (7.26) | errou o ataque, a guarda abre |
| scene scalar | Mundo.com_brilho (7.26) | um número acende a vila inteira |
| timeline | Mundo.com_evento + Mundo.eventos_entre (7.26) | festa acontece sem te travar |
| localStorage with versioning | Missão.salvar + Missão.carregar (7.26) | fechou, abriu, continua de onde parou |
| chemistry engine | Química (7.26) | material + elemento + estado, três regras |
| material tag | Química.material_em (7.26) | etiqueta madeira/grama/metal/pedra |
| hot air current | Química.corrente_de_ar_quente (7.26) | fogo esquenta o ar e o ar sobe |
| motion generation between poses | Movimento.pose (7.26) | transição procedural; modelo neural é estrangeiro pela intérprete |

## som

| Inglês (treino) | Aprumo | Nota |
|---|---|---|
| sound | Som (7.25) | valor imutável mono 44100 Hz |
| oscillator | Som.tom (7.25) | forma nomeada em português |
| sine wave | Som.tom forma senoidal (7.25) |  |
| square wave | Som.tom forma quadrada (7.25) |  |
| sawtooth wave | Som.tom forma serra (7.25) |  |
| note | Som.nota (7.25) | dó ré mi fá sol lá si, oitava, pausa |
| melody | Som.melodia (7.25) | uma nota por batida, andamento em bpm |
| noise | Som.ruído (7.25) | rosa determinístico com semente |
| granular synthesis | Som.grãos (7.25) | partículas sonoras pentatônicas |
| particle engine | Som.grãos (7.25) | grão é partícula com janela e altura |
| envelope ADSR | Som.com_envelope (7.25) | ataque, decaimento, sustentação, soltura |
| low-pass filter | Som.com_filtro_passa_baixas (7.25) | um polo, corte em Hz |
| high-pass filter | Som.com_filtro_passa_altas (7.25) | um polo, corte em Hz |
| echo delay | Som.com_eco (7.25) | atraso e retorno nomeados |
| reverb | Som.com_reverberação (7.25) | rede de pentes, mistura 0 a 1 |
| mix down | Som.misturar (7.25) | soma amostra a amostra |
| normalize audio | Som.normalizar (7.25) | pico alvo 0,89 |
| wav file | Som.para_wav (7.25) | PCM 16 bits codificado pela língua |
| waveform | Som.para_svg (7.25) | forma de onda como dado |
| audio player | Elemento.áudio (7.25) | player na página como dado |
