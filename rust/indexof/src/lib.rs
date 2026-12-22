pub fn workload() -> (String, usize) {
    let pattern = std::env::var("BENCH_NEEDLE").unwrap_or_else(|_| "--boundary--".into());
    let chunk = std::env::var("BENCH_CHUNK").map_or(65536, |s| s.parse().expect("Invalid chunk"));
    assert!(!pattern.is_empty() && (1..=16777216).contains(&chunk));
    (pattern, chunk)
}

use std::{
    fs::File,
    hint::black_box,
    io::{self, Read},
    time::Instant,
};

pub fn memory(mut file: File, mut search: impl FnMut(&[u8]) -> Option<usize>) -> io::Result<()> {
    let size = file.metadata()?.len().min(256 << 20) as usize;
    let mut data = vec![0; size];
    file.read_exact(&mut data)?;
    let mut elapsed = 0.0;
    let mut found = -1;
    for _ in 0..10 {
        let start = Instant::now();
        let result = black_box(search(black_box(&data)));
        let duration = start.elapsed();
        elapsed += duration.as_secs_f64();
        found = result.map_or(-1, |i| i as i64);
        println!("sample_ns={} index={found}", duration.as_nanos());
    }
    let avg = elapsed / 10.0;
    println!(
        "mem-search bytes={size} runs=10 avg_ms={:.2} throughput_gib_s={:.2} index={found}",
        avg * 1000.0,
        size as f64 / avg / (1u64 << 30) as f64
    );
    Ok(())
}
