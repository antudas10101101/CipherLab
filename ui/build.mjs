// Bundle local assets so the application also works without internet or Node at runtime.
import { build } from 'esbuild'
import { readFile, writeFile, copyFile, mkdir } from 'node:fs/promises'
const out = '../cipherlab/static'
await mkdir(out, { recursive: true })
await build({
  entryPoints: ['src/app.tsx'],
  outfile: out + '/app.js',
  bundle: true,
  minify: true,
  target: ['firefox115', 'chrome115', 'safari16.5'],
  jsx: 'automatic',
  legalComments: 'inline',
  define: { 'process.env.NODE_ENV': '"production"' },
  loader: { '.woff2': 'file' },
  assetNames: '[name]',
})
for (const name of ['index.html', 'mark.svg']) await copyFile(name, out + '/' + name)
const packages = [
  'react',
  'react-dom',
  'scheduler',
  'lucide-react',
  'd3-shape',
  'd3-path',
  'd3-scale',
  'd3-array',
  'internmap',
  'd3-color',
  'd3-format',
  'd3-time',
  'd3-time-format',
  'd3-interpolate',
  '@fontsource-variable/inter',
  '@fontsource/ibm-plex-mono',
]
const licenses = await Promise.all(
  packages.map(
    async (name) => name + '\n' + (await readFile('node_modules/' + name + '/LICENSE', 'utf8')),
  ),
)
await writeFile(out + '/notices.txt', licenses.join('\n\n'))
