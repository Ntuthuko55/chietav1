import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const manifestUrl = new URL('../frontend/package.json', import.meta.url);
const require = createRequire(manifestUrl);
const parse = require('spdx-expression-parse');
const lock = JSON.parse(readFileSync(new URL('package-lock.json', manifestUrl), 'utf8'));

const allowed = new Set([
  '0BSD', 'Apache-2.0', 'BlueOak-1.0.0', 'BSD-2-Clause', 'BSD-3-Clause',
  'CC0-1.0', 'CC-BY-3.0', 'CC-BY-4.0', 'ISC', 'MIT', 'MIT-0', 'MPL-2.0', 'OFL-1.1', 'Python-2.0',
]);

// This version omits the licence field. Its installed distribution declares MIT in LICENSE.
const reviewed = new Map([['browser-assert@1.2.1', 'MIT']]);

function isApproved(expression) {
  if ('license' in expression) return !expression.exception && !expression.plus && allowed.has(expression.license);
  const left = isApproved(expression.left);
  const right = isApproved(expression.right);
  return expression.conjunction === 'or' ? left || right : left && right;
}

const packages = Object.entries(lock.packages).filter(([path]) => path.startsWith('node_modules/'));
const results = packages.map(([path, pkg]) => {
  const name = path.split('node_modules/').at(-1);
  const id = `${name}@${pkg.version}`;
  return { id, license: pkg.license || reviewed.get(id) };
});

const unapproved = results.filter(({ license }) => {
  try {
    return !license || !isApproved(parse(license));
  } catch {
    return true;
  }
});

if (process.argv.includes('--json')) console.log(JSON.stringify(results, null, 2));
if (unapproved.length) {
  for (const dependency of unapproved) {
    console.error(`${dependency.id} needs licence review (${dependency.license || 'missing'})`);
  }
  process.exitCode = 1;
} else {
  console.error(`Licence policy passed for ${results.length} frontend dependency entries.`);
}
