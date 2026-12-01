import { relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const root = fileURLToPath(new URL('../', import.meta.url));
const configPath = resolve(root, 'tsconfig.json');
const config = ts.readConfigFile(configPath, ts.sys.readFile);
if (config.error) throw new Error(ts.flattenDiagnosticMessageText(config.error.messageText, '\n'));
const {fileNames, options} = ts.parseJsonConfigFileContent(config.config, ts.sys, root);
const sourceRoot = resolve(root, 'src');
const files = new Set(fileNames.filter(file => file.startsWith(sourceRoot + sep)));
const moduleCache = ts.createModuleResolutionCache(root, file => file, options);

const allowedImports = {
  'main.tsx': ['components', 'engine', 'pages', 'visualizations'],
  pages: ['components', 'engine', 'pages', 'visualizations'],
  components: ['components', 'engine', 'visualizations'],
  visualizations: ['engine', 'visualizations'],
  engine: ['engine'],
};

const layer = file => relative(sourceRoot, file).split(sep)[0];
const label = file => relative(root, file);
const violations = [];
const edges = new Map();
for (const file of files) {
  const { importedFiles } = ts.preProcessFile(ts.sys.readFile(file), true, true);
  const targets = new Set();
  for (const {fileName} of importedFiles) {
    const target = ts.resolveModuleName(fileName, file, options, ts.sys, moduleCache).resolvedModule?.resolvedFileName;
    if (!files.has(target)) continue;
    targets.add(target);
    if (!allowedImports[layer(file)]?.includes(layer(target))) {
      violations.push(`${label(file)} imports ${label(target)}`);
    }
  }
  edges.set(file, targets);
}

const visited = new Set();
const path = [];
function visit(file) {
  const start = path.indexOf(file);
  if (start >= 0) {
    violations.push(`Circular dependency: ${[...path.slice(start), file].map(label).join(' -> ')}`);
    return;
  }
  if (visited.has(file)) return;
  path.push(file);
  for (const target of edges.get(file)) visit(target);
  path.pop();
  visited.add(file);
}
for (const file of files) visit(file);

if (violations.length) {
  console.error(violations.join('\n'));
  process.exitCode = 1;
}
