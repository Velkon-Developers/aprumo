// x1 texto em Rust: concatenar "aprumo " 800 vezes, quantidade
// de caracteres e conter; repetir o processo 40 vezes. Mesmo
// algoritmo e mesma entrada do .apr, na forma natural (String).
fn processo() -> i64 {
    let mut texto = String::new();
    for _ in 0..800 {
        texto.push_str("aprumo ");
    }
    let bonus: i64 = if texto.contains("aprumo aprumo") { 1 } else { 0 };
    texto.chars().count() as i64 + bonus
}

fn main() {
    let mut acumulado: i64 = 0;
    for _ in 0..40 {
        acumulado += processo();
    }
    println!("{}", acumulado);
}
