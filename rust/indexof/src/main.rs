// Streaming search for a needle in a file, 64KiB chunks, using the
// `memchr` crate's memmem (the idiomatic optimized substring search in
// Rust — the same class of algorithm as glibc's memmem used by the C
// version). See src/bin/indexof_naive.rs for the original naive search
// kept for comparison.
//
// Handles needles that straddle chunk boundaries by carrying over the
// last (needle.len() - 1) bytes of each chunk.
//
// Usage: ./indexof [--mem] [file]
//   --mem: load the first 256MiB into memory and time the search alone
//          (isolates the search cost from I/O and process startup).

use memchr::memmem::Finder;
use std::fs::File;
use std::io::{self, Read};
fn mem_bench(file: File) -> io::Result<()> {
    let (pattern, _) = indexof::workload();
    let finder = Finder::new(pattern.as_bytes());
    indexof::memory(file, |data| finder.find(data))
}

fn stream_bench(mut file: File) -> io::Result<()> {
    let (pattern, chunk) = indexof::workload();
    let needle = pattern.as_bytes();
    let finder = Finder::new(needle);
    let overlap = needle.len() - 1;
    let mut buf = vec![0u8; overlap + chunk];
    let mut tail = 0usize; // carried-over bytes at the start of buf
    let mut offset = 0u64; // global index of buf[0]
    let mut chunks = 0u64;

    loop {
        let n = file.read(&mut buf[tail..tail + chunk])?;
        if n == 0 {
            return Ok(());
        }
        chunks += 1;
        let total = tail + n;
        if let Some(i) = finder.find(&buf[..total]) {
            println!("Number of chunks: {}", chunks);
            println!("Found index at: {}", offset + i as u64);
            return Ok(());
        }
        let keep = overlap.min(total);
        buf.copy_within(total - keep..total, 0);
        offset += (total - keep) as u64;
        tail = keep;
    }
}

fn main() -> io::Result<()> {
    let mut mem_mode = false;
    let mut path = String::from("../../../sample_file/file.bin");
    for arg in std::env::args().skip(1) {
        if arg == "--mem" {
            mem_mode = true;
        } else {
            path = arg;
        }
    }

    let file = File::open(&path)?;
    if mem_mode {
        mem_bench(file)
    } else {
        stream_bench(file)
    }
}
