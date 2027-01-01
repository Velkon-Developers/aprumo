# Auditoria — motor auto-hospedeiro (fatia 23)

Pedido do mantenedor em 31/12/2026: montar o motor de verdade para a
Aprumo não depender de nenhuma outra linguagem, como Python.
Retoma explicitamente o auto-hospedeiro antes guardado.

## O que existe hoje

- `aprumo/aprumo.py` — leitor, conferidor, interpretador,
  biblioteca, formatador, diagnósticos e contexto embutido
  (9.504 linhas de Python).
- `aprumo/gerador_c.py` — gerador Aprumo → C (17.115 linhas de
  Python), compilado com gcc para código de máquina.
- Programa compilado já roda sem Python; quem depende de Python
  é a ferramenta que lê, confere e gera.

## O que falta na língua para escrever o próprio motor

1. **Texto como dado de trabalho de compilador** — fatiar por
   posição, código de caractere, comparar prefixo, montar texto
   grande em lote. Parte existe (montador, fatiar); conferir
   custo e cobertura antes de contornar.
2. **Estrutura recursiva de árvore** — AST pede variante
   recursiva ou codificação como dado; conferir se variantes
   recursivas com Lista do próprio tipo compilam nos dois
   perfis.
3. **Mapa nome → declaração** com busca rápida e ordem de
   inserção para diagnóstico estável.
4. **Arquivo e processo** — ler fonte, escrever C/executável e
   chamar o compilador C do sistema sem Python no caminho;
   capacidade de processo declarada, se faltar, entra nomeada.
5. **Saída e código de saída** — diagnóstico humano e JSON,
   manifesto, códigos de saída iguais aos da ferramenta atual.
6. **Contexto embutido** — `aprumo contexto` sem ler a
   especificação ao lado: texto grande como constante ou dado
   gerado no bootstrap.
7. **Bootstrap** — compilar o motor em Aprumo com o motor
   Python uma última vez; depois o executável nativo compila a
   si mesmo (ponto fixo) e roda com PATH sem python3.

## Corte honesto

Motor completo com equivalência total nos programas da
suíte é o alvo; o que não couber nesta fatia fica nomeado como
limite, sem contorno silencioso. O motor Python fica como
referência até a equivalência provar; depois vira legado de
bootstrap, não caminho de uso.
