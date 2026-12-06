// A news-image entry (Node 22, standard library only). The front page was
// rendered at build time by fetch_news.py (RSS headlines of 6 December 2026)
// and draw_image.py (the newspaper layout) and baked into the entry.png
// beside this file. The grading container has no network, so this program
// copies that image to the output directory. It runs twice and writes the
// same bytes both times.
//
//   mkdir -p out && MAKEFUN_OUTPUT_DIR=out node main.ts

import { copyFileSync, mkdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? '/output';
const source = new URL('./entry.png', import.meta.url);
const target = join(outDir, 'entry.png');

mkdirSync(outDir, { recursive: true });
copyFileSync(source, target);

// The gate's limits, checked here so a local run reports a bad image
// before it is submitted, instead of the grader refusing it silently.
const MAX_BYTES = 1048576;
const MAX_SIDE = 1024;
const bytes = statSync(source).size;
const head = readFileSync(source).subarray(0, 33);
const pngMagic = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
const isPng = pngMagic.every((v, i) => head[i] === v);
const width = isPng ? head.readUInt32BE(16) : 0;
const height = isPng ? head.readUInt32BE(20) : 0;
if (!isPng) console.error('main.ts: entry.png is not a PNG file');
if (bytes > MAX_BYTES) console.error(`main.ts: entry.png is ${bytes} bytes (max ${MAX_BYTES})`);
if (width > MAX_SIDE || height > MAX_SIDE) {
  console.error(`main.ts: entry.png is ${width}x${height} pixels (max ${MAX_SIDE}x${MAX_SIDE})`);
}
