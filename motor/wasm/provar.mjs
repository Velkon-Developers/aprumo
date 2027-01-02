// Prova do playground WebAssembly fora do navegador (Node):
// verifica e executa, com o interpretador em Aprumo no módulo.
// Uso: node motor/wasm/provar.mjs [--suite]
// Sem --suite: os três exemplos do playground, com assert de
// saída executada (19_90 imprime 10,00; 64 milhões imprime os
// números; capacidade sem declarar recusa APR402).
// Com --suite: compara o veredito wasm com o binário nativo
// motor/prova em conformidade/passa + conformidade/recusa.
// Recusa é diagnóstico APR abaixo de 600; APR601/APR602, erro
// de principal e saída do Diário são programa aceito.
import { readFileSync, readdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const raiz = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const caminhoWasm = join(
  raiz, 'publicacao/aprumo-linguagem/site/aprumo-verificador.wasm');
const modulo = await WebAssembly.compile(readFileSync(caminhoWasm));

const imports = WebAssembly.Module.imports(modulo);
const importsEsperados = [
  'sin', 'cos', 'tan', 'exp', 'log', 'cbrt', 'asin', 'acos',
  'atan', 'log2', 'log10', 'pow', 'atan2',
];
const importsAchados = imports.map((item) => item.module + '.' + item.name);
const importsOk = imports.every(
  (item) => item.module === 'env' && importsEsperados.includes(item.name));
if (!importsOk) {
  console.error('imports inesperados:', importsAchados);
  process.exit(1);
}
const env = {
  sin: Math.sin, cos: Math.cos, tan: Math.tan, exp: Math.exp,
  log: Math.log, cbrt: Math.cbrt, asin: Math.asin, acos: Math.acos,
  atan: Math.atan, log2: Math.log2, log10: Math.log10,
  pow: Math.pow, atan2: Math.atan2,
};

async function verificar(fonte) {
  // instância nova por verificação: globais e heap zerados
  const instancia = await WebAssembly.instantiate(modulo, { env });
  const ex = instancia.exports;
  const dados = new TextEncoder().encode(fonte);
  const ponteiro = ex.entrada_reservar(dados.length);
  new Uint8Array(ex.memory.buffer, ponteiro, dados.length).set(dados);
  let trap = null;
  try {
    ex.verificar(dados.length);
  } catch (erro) {
    trap = erro.message;
  }
  const saida = new TextDecoder().decode(
    new Uint8Array(ex.memory.buffer, ex.saida_dados(), ex.saida_tamanho()));
  return { saida, trap, memoriaMiB: ex.memory.buffer.byteLength / 1048576 };
}

const exemplos = [
  ['19_90 (Decimal)', `função preço_com_desconto(preço: Decimal, desconto: Decimal) -> Decimal {
  retorne preço - desconto
}

função principal(diário: Diário) -> Unidade {
  seja preço = 19_90
  diário.registrar(preço_com_desconto(preço, 9_90).para_texto())
  retorne unidade
}
`, '10,00'],
  ['64 milhões (escala)', `função principal(diário: Diário) -> Unidade {
  diário.registrar((64 milhões).para_texto())
  diário.registrar((213 milhões + 1).para_texto())
  retorne unidade
}
`, '64000000\n213000001'],
  ['capacidade sem declarar', `// espera: APR402
função roubar() -> Resultado<Texto, ErroDeArquivo> {
  retorne arquivos.ler_texto("segredo.txt")
}
`, 'erro APR402'],
];

let falhas = 0;
for (const [nome, fonte, esperado] of exemplos) {
  const inicio = Date.now();
  const { saida, trap } = await verificar(fonte);
  const ok = !trap && saida.startsWith(esperado);
  if (!ok) falhas++;
  console.log(`== ${nome} (${Date.now() - inicio}ms) ${ok ? 'ok' : 'FALHOU'}`);
  console.log(saida.trimEnd());
  if (trap) console.log('trap:', trap);
}

if (process.argv.includes('--suite')) {
  const arquivos = [];
  for (const pasta of ['passa', 'recusa']) {
    for (const nome of readdirSync(join(raiz, 'conformidade', pasta))) {
      if (nome.endsWith('.apr')) arquivos.push(`conformidade/${pasta}/${nome}`);
    }
  }
  const nativo = {};
  const saidaNativa = execFileSync(join(raiz, 'motor/prova'), arquivos,
    { cwd: raiz, encoding: 'utf8', timeout: 600000 });
  for (const linha of saidaNativa.trim().split('\n')) {
    const [caminho, veredito, codigo] = linha.split('|');
    if (caminho !== 'total') {
      nativo[caminho] = codigo ? `${veredito}|${codigo}` : veredito;
    }
  }
  let iguais = 0;
  const inicio = Date.now();
  for (const caminho of arquivos) {
    const fonte = readFileSync(join(raiz, caminho), 'utf8');
    const { saida, trap } = await verificar(fonte);
    const achado = saida.match(/^erro (APR(\d+))/);
    const recusa = achado && Number(achado[2]) < 600;
    const veredito = trap
      ? `trap|${trap}`
      : recusa
        ? `recusa|${achado[1]}`
        : 'aceita';
    if (veredito === nativo[caminho]) {
      iguais++;
    } else {
      console.log(`diverge ${caminho}: wasm=${veredito} nativo=${nativo[caminho]}`);
    }
  }
  console.log(`suite: ${iguais}/${arquivos.length} vereditos iguais ` +
    `ao nativo em ${Date.now() - inicio}ms`);
  console.log('(ingles-codificacao.apr diverge por desenho: é ISO-8859 ' +
    'e texto de navegador é sempre UTF-8, então APR001 de ' +
    'codificação não chega ao conferidor)');
}

process.exit(falhas ? 1 : 0);
