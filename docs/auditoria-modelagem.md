# Aprumo — auditoria de modelagem, realismo e texturas (31/12/2026)

Pedido de o autor: negociar com o que realmente faz diferença —
capacidade de modelagem, criação, realismo, texturas — em vez
de efeito cosmético. Inventário só de leitura nesta máquina,
nada instalado, sem sudo. Como a intérprete negocia hoje:
capacidade `Estrangeiras` como única porta, biblioteca externa
via dlopen/libffi no nativo e ctypes no interpretador,
assinatura declarada em português (até 8 parâmetros), sentido
traduzido (estado/exceção → `Resultado`, nulo → `Nenhum`,
mutação → versão nova, fechar vence o bilhete), intérprete
legível em Aprumo por produto (`casa/interprete-imagem-pronta.apr`
negociou GraphicsMagick na v4).

## Inventário do que está instalado

### Ausente — nenhum produto de modelagem/renderização pronto

- Blender/Cycles: ausente (sem binário, sem `bpy`).
- POV-Ray: ausente.
- LuxCoreRender: ausente (sem `luxcoreui`/`luxconsole`, sem pyluxcore).
- Embree: ausente. OSPRay: ausente.
- assimp: ausente. OpenCV: ausente (sem binário, sem `cv2`).
- trimesh, pyrender, open3d, moderngl, pygame, noise, skimage: ausentes no Python.
- ImageMagick (`convert`/`magick`): ausente.

### Presente — mas não é modelagem nem realismo pronto

- **GraphicsMagick 1.3.46 Q16** (`gm`, `libGraphicsMagick-Q16.so.3`,
  `libGraphicsMagickWand-Q16.so.2`): já negociado na v4. Filtro
  de imagem maduro, não modela, não renderiza cena 3D, não cria
  textura/material físico. Repetir seria o efeito cosmético que
  o autor recusou.
- **Mesa/OpenGL software** (`libGL.so.1`, `libGLX_mesa.so.0`,
  `swrast_dri.so`, `kms_swrast_dri.so`, `zink_dri.so`) e
  **carregador Vulkan** (`libvulkan.so.1`) sem ICD listado em
  `/usr/share/vulkan/icd.d/`, sem `libEGL`/`libGLES`/`libOSMesa`
  no `ldconfig`, sem `glxinfo`/`vulkaninfo`. É rasterizador cru
  por software: negociar ele é escrever shader, geometria, luz
  e material nós mesmos — construir o produto, não negociar o
  produto pronto. Não faz a diferença pedida.
- **ffmpeg 9.1**: vídeo/filtro, não modelagem.
- **Python com PIL 10.2, numpy 1.26, scipy 1.11, matplotlib**:
  imagem e conta, não renderização física.
- **Cairo, Pango, HarfBuzz, FreeType, librsvg** e **1.875 fontes**
  (`fc-list`): texto/vetor 2D e fonte de verdade — útil para
  tipografia na imagem, não para modelagem/realismo 3D.
- **libpng/libjpeg/libtiff/libwebp, SDL2**: formato e janela.
- Máquina: 4 núcleos, ~7,8 GiB de RAM (quase toda em uso no
  momento do inventário), 135 GB livres no home. Renderização
  física em CPU aqui é viável para cena parada em minutos, não
  para tempo real nem cena pesada com pressa.

**Veredito do inventário:** não há produto pronto de
modelagem/criação/realismo/textura instalado e negociável pela
intérprete. Contornar com GraphicsMagick de novo ou shader
Mesa na mão seria cosmético ou construção nossa disfarçada.
Nada foi negociado nesta rodada; a decisão de baixar é de o autor.

## Produtos que trariam a capacidade

### 1. Blender + Cycles — o que faz diferença inteira (recomendado)

- Entrega pronto: modelagem, escultura, materiais físicos
  (Principled BSDF), texturas procedurais e por imagem, luz
  global por path tracing (Cycles), denoise, composição.
  É o pacote completo que o autor nomeou: modelagem, criação,
  realismo, texturas.
- Licença: GPL (a arte produzida é de quem produz; a obrigação
  é sobre distribuir o programa modificado).
- Tamanho: tarball Linux oficial ~388 MB (página de download
  atual); descompactado na casa de ~1 GB. Home tem 135 GB livres.
- Instalação no home sem sudo: viável e é o caminho oficial —
  baixar o `.tar.xz`, descompactar em `~/`, rodar o binário.
  Roda headless, sem tela, renderizando em CPU.
- Custo de negociar: a intérprete atual negocia biblioteca por
  dlopen; Blender não é biblioteca, é programa com Python
  embutido (`bpy`). Negociação pede uma fatia: capacidade de
  processo externo declarada (ou geração de cena + chamada
  headless), intérprete em Aprumo que descreve cena/modelo/
  material/luz em português e traduz para o roteiro do produto,
  PNG de volta como versão nova nossa. Cena e composição
  continuam decisão nossa; modelagem e luz física são o produto.
- Preço de uso: renderização Cycles em 4 núcleos leva minutos
  por imagem boa — a faixa de ~6 s da v3 não se mantém em
  fotorrealismo; mantém-se em prévia rápida (Eevee/amostras
  baixas) e a imagem final paga o tempo da luz de verdade.

### 2. LuxCoreRender (pyluxcore) — renderizador físico puro

- Entrega pronto: path tracing fisicamente correto, cáustica,
  dispersão, materiais e texturas — realismo de luz superior
  em vidro/cáustica; modelagem não (precisa de cena/malha de
  fora, normalmente via Blender).
- Licença: Apache-2.0.
- Tamanho: wheel `pyluxcore` Linux cp312 ~95 MB no PyPI
  (a máquina tem Python 3.12); standalone na casa de
  150–300 MB segundo resenhas.
- Instalação no home sem sudo: viável via `pip install --target`
  no home ou tarball standalone descompactado.
- Custo de negociar: API é C++/Python; pela intérprete atual
  (dlopen C) não entra direto — pediria ponte Python embutido
  (fora do corte da fatia 17, nomeado) ou processo externo.
  Sem modelagem, sozinho não fecha o pedido.

### 3. POV-Ray — ray tracer de cena em texto, leve e antigo

- Entrega pronto: ray tracing com geometria CSG, texturas
  procedurais clássicas, radiosity; sem modelagem visual,
  cena descrita em linguagem própria.
- Licença: AGPL-3.0-or-later.
- Tamanho: fonte na casa de dezenas de MB; binário oficial só
  para Windows — no Linux compila do fonte.
- Instalação no home sem sudo: viável compilando com o gcc já
  presente, instalando em `~/`.
- Custo de negociar: processo externo + intérprete gerando a
  descrição de cena; realismo datado perto de Cycles/LuxCore.
  Barato de baixar, teto de qualidade menor.

### 4. Embree / OSPRay — núcleo, não produto

- Embree (Apache-2.0, pacote Linux ~13 MB) é kernel de
  interseção de raio: acelera quem já renderiza, não modela,
  não tem material nem luz prontos. OSPRay (Apache-2.0) é
  motor de visualização científica sobre Embree/OpenVKL/
  OpenImageDenoise, dependências pesadas para montar no home.
- Negociar qualquer um dos dois é voltar a construir o
  renderizador nós mesmos. Não recomendado para este pedido.

## Decisão que falta de o autor

Baixar o Blender (~388 MB, home, sem sudo) e abrir a fatia da
negociação com ele — capacidade de processo declarada,
intérprete de cena em Aprumo, v5 modelada/renderizada pelo
produto com composição nossa — ou escolher outro produto da
lista, ou guardar. Nada é baixado sem o sim dele.
