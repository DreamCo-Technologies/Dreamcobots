use std::collections::BTreeMap;
use std::io::{self, BufRead};

fn main() {
    let stdin = io::stdin();
    let mut counts: BTreeMap<String, usize> = BTreeMap::new();

    for line in stdin.lock().lines().map_while(Result::ok) {
        if let Some(rest) = line.strip_prefix('[') {
            if let Some(end) = rest.find(']') {
                let level = rest[..end].to_string();
                *counts.entry(level).or_insert(0) += 1;
            }
        }
    }

    for (level, count) in counts {
        println!("{}:{}", level, count);
    }
}
