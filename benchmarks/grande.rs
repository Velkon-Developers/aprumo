// x1 de projeto grande em Rust (31/12/2026): mesmo algoritmo e
// mesma entrada do grande.apr. Versões na forma natural da std:
// cópia explícita com capacidade reservada (uma cópia da fileira
// por versão; Rc::make_mut copiaria de novo ao crescer no push).
// Texto é ASCII, então len() em bytes é a quantidade.
fn main() {
    let mut cabeca: Vec<i64> = Vec::new();
    for i in 0..20000 {
        cabeca.push(i);
    }
    let mut texto = String::new();
    for _ in 0..4000 {
        texto.push_str("aprumo ");
    }
    let mut acumulado: i64 = 0;
    for restante in (1..=150).rev() {
        let mut lote: Vec<Vec<i64>> = Vec::new();
        for atual in 0..40 {
            let mut versao = Vec::with_capacity(cabeca.len() + 1);
            versao.extend_from_slice(&cabeca);
            versao.push(1000000 + atual);
            lote.push(versao);
        }
        let mut soma: i64 = 0;
        for versao in &lote {
            soma += versao.iter().sum::<i64>() % 1000000007;
        }
        drop(lote);
        let mut lote_texto: Vec<String> = Vec::new();
        for atual in 0..40 {
            let mut versao = String::with_capacity(texto.len() + 3);
            versao.push_str(&texto);
            versao.push_str(&format!(" v{}", atual % 10));
            lote_texto.push(versao);
        }
        let mut textos: i64 = 0;
        for versao in &lote_texto {
            textos += versao.len() as i64
                + if versao.contains("zebra") { 1 } else { 0 };
        }
        drop(lote_texto);
        cabeca.push(restante);
        texto.push('x');
        acumulado += soma % 1000000007 + textos;
    }
    println!("{}", acumulado);
}
