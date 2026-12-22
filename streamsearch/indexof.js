'use strict';
// Streaming Boyer-Moore-Horspool search (the algorithm Busboy/Multer use
// via the streamsearch package). SBMH natively handles needles that
// straddle chunk boundaries, so no manual overlap is needed here.
//
// Usage: node indexof.js [file]

const path = require('path');
const fs = require('fs');
const CHUNK = Number(process.env.BENCH_CHUNK ?? 65536);
const NEEDLE = Buffer.from(process.env.BENCH_NEEDLE ?? '--boundary--');
if (!NEEDLE.length || !Number.isInteger(CHUNK) || CHUNK < 1 || CHUNK > 16777216)
    throw new Error('Invalid benchmark parameters');
const StreamSearch = require('./sbmh.js'); // https://github.com/mscdex/streamsearch

const file = process.argv[2] || path.join(__dirname, '../sample_file/file.bin');
const reader = fs.createReadStream(file, { highWaterMark: CHUNK });

let ind = 0;
let chunks = 0;
const ss = new StreamSearch(NEEDLE, (isMatch, data, start, end) => {
    ind += end - start;
    if (isMatch) {
        console.log('Number of chunks:', chunks);
        console.log('Found index at:', ind);
        reader.destroy();
    }
});

// Destroying the reader alone does not stop the current push().
ss.maxMatches = 1;

reader.on('data', (chunk) => {
    chunks++;
    ss.push(chunk);
});
