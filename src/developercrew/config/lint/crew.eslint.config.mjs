// The TypeScript and Node profile's size limits as an ESLint flat config, run from outside the
// repository. The TypeScript parser comes from the target's own install; without it, .ts is skipped.
import { createRequire } from 'node:module';
import { join } from 'node:path';

const LIMITS = {
	'max-lines': ['error', { max: 300, skipBlankLines: true, skipComments: true }],
	'max-lines-per-function': ['error', { max: 50, skipBlankLines: true, skipComments: true }],
	'max-params': ['error', { max: 3 }],
	'max-depth': ['error', { max: 3 }],
	'max-nested-callbacks': ['error', { max: 3 }],
	complexity: ['error', { max: 10 }],
};

function targetParser() {
	const require = createRequire(join(process.cwd(), 'package.json'));
	for (const name of ['@typescript-eslint/parser', 'typescript-eslint']) {
		try {
			const found = require(name);
			return found.parser ?? found;
		} catch {
			continue;
		}
	}
	return null;
}

const parser = targetParser();
const javascript = { files: ['**/*.{js,mjs,cjs,jsx}'], languageOptions: { ecmaVersion: 'latest', sourceType: 'module' }, rules: LIMITS };
const typescript = parser && { files: ['**/*.{ts,mts,cts,tsx}'], languageOptions: { parser, ecmaVersion: 'latest', sourceType: 'module' }, rules: LIMITS };

export default [{ ignores: ['**/node_modules/**', '**/dist/**', '**/build/**'] }, javascript, ...(typescript ? [typescript] : [])];
