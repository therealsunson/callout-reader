// Bundles the page's script and styles into the Python package, which writes them into every page it makes.
import { build } from 'esbuild'

const out = process.argv[2] ?? '../src/callout_reader/viewer'
await build({
  entryPoints: { viewer: 'src/main.tsx', style: 'src/viewer.css' },
  outdir: out,
  bundle: true,
  minify: true,
  target: ['es2022', 'chrome111', 'firefox115', 'safari16.4'],
  define: { 'process.env.NODE_ENV': '"production"' },
  legalComments: 'inline',
})
