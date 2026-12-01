import { readFileSync, writeFileSync } from 'node:fs';
import openapiTS, { astToString } from 'openapi-typescript';

let input = '';
for await (const chunk of process.stdin.setEncoding('utf8')) input += chunk;
const schema = JSON.parse(input);
const runSeed = schema.components.schemas.RunRequest.properties.seed;
const compareSeed = schema.components.schemas.CompareRequest.properties.seed;
const seed = {min: runSeed.minimum, max: runSeed.maximum, default: runSeed.default};
if (!Object.values(seed).every(Number.isInteger) ||
    seed.min !== compareSeed.minimum || seed.max !== compareSeed.maximum || seed.default !== compareSeed.default) {
  throw new Error('Experiment and comparison requests must expose the same integer seed limits and default.');
}

const output = new URL('../src/engine/openapi.generated.ts', import.meta.url);
const types = astToString(await openapiTS(schema, {defaultNonNullable: false}));
const contents = `// Generated from FastAPI by scripts/api-types.\n\n${types}\n` +
  `export const experimentSeed = ${JSON.stringify(seed)} as const;\n`;

if (process.argv.includes('--check')) {
  if (readFileSync(output, 'utf8') !== contents) {
    throw new Error('OpenAPI types are out of date. Run ./scripts/api-types.');
  }
} else {
  writeFileSync(output, contents);
}
