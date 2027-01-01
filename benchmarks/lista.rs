// x1 lista em Rust: construir 0..799 acrescentando, transformar,
// filtrar, reduzir; repetir o processo 30 vezes. Mesmo algoritmo
// e mesma entrada do .apr, na forma natural da linguagem (Vec).
fn processo() -> i64 {
    let mut numeros: Vec<i64> = Vec::new();
    for i in 0..800 {
        numeros.push(i);
    }
    let dobrados: Vec<i64> = numeros.iter().map(|n| n * 2).collect();
    let pares: Vec<i64> = dobrados.into_iter().filter(|n| n % 4 == 0).collect();
    pares.iter().sum()
}

fn main() {
    let mut acumulado: i64 = 0;
    for _ in 0..30 {
        acumulado += processo();
    }
    println!("{}", acumulado);
}
