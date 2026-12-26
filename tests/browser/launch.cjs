/* Start a browser, on Linux the packaged Chromium; shared by the isolated suite and the local review check. */
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright-core');

async function launch(temp) {
  // Windows has Microsoft Edge, which is also what its owner will use.
  if (process.platform === 'win32') return chromium.launch({channel: 'msedge'});
  // The npm package includes the libraries needed on lean Linux images. Extract
  // to an isolated temporary directory; do not modify system libraries.
  process.env.TMPDIR = temp;
  const chromiumEntry = require.resolve('@sparticuz/chromium');
  const archive = path.join(path.dirname(chromiumEntry), '..', 'bin', 'al2023.tar.br');
  const libRoot = path.join(temp, 'al2023');
  fs.mkdirSync(libRoot, {recursive: true});
  const tar = path.join(temp, 'libraries.tar');
  fs.writeFileSync(tar, zlib.brotliDecompressSync(fs.readFileSync(archive)));
  execFileSync('tar', ['-xf', tar, '-C', libRoot]);
  const libraryPath = path.join(libRoot, 'lib');
  const packed = (await import('@sparticuz/chromium')).default;
  // Keep normal same-origin enforcement. Browser sandbox is unavailable in this
  // container; never use this development-only runner with real data.
  const args = packed.args.filter(arg => !['--disable-web-security', '--allow-running-insecure-content',
                                           '--disable-site-isolation-trials', '--single-process', '--no-zygote',
                                           '--disable-features=AudioServiceOutOfProcess,IsolateOrigins,site-per-process',
                                           '--in-process-gpu', '--ignore-gpu-blocklist', '--use-gl=angle',
                                           '--use-angle=swiftshader', '--enable-unsafe-swiftshader'].includes(arg));
  // This SSR smoke suite needs no GPU/WebGL. Software rendering avoided repeatable
  // intermittent startup crashes in the local lean Linux container; it does not
  // establish GPU rendering correctness or guarantee stability on other hosts.
  args.push('--disable-gpu');
  return chromium.launch({executablePath: await packed.executablePath(), args, headless: true,
    env: {...process.env, LD_LIBRARY_PATH: [libraryPath, process.env.LD_LIBRARY_PATH || ''].filter(Boolean).join(':')}});
}

module.exports = { launch };
