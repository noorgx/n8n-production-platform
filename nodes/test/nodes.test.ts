import { describe, expect, it } from 'vitest';
import { Dedupe, storeFactory } from '../nodes/Dedupe/Dedupe.node';
import { PiiRedact } from '../nodes/PiiRedact/PiiRedact.node';
import { VerifySignature } from '../nodes/VerifySignature/VerifySignature.node';

// Minimal IExecuteFunctions: parameters per node, items in, getCredentials for Dedupe.
function ctx(items: object[], params: Record<string, unknown>, creds: Record<string, unknown> = {}) {
	return {
		getInputData: () => items.map((json) => ({ json })),
		getNodeParameter: (name: string, i: number) => (typeof params[name] === 'function' ? (params[name] as (i: number) => unknown)(i) : params[name]),
		getCredentials: async () => creds,
		getNode: () => ({ name: 'test', type: 'x', typeVersion: 1, position: [0, 0], parameters: {} }),
	} as never;
}

describe('PII Redact node', () => {
	it('redacts every item and reports counts', async () => {
		const out = await new PiiRedact().execute.call(ctx([{ note: 'reach me at a@b.co' }, { note: 'none' }],
			{ kinds: ['email'], mode: 'mask', skip: '', summary: true }));
		expect(out[0].map((x) => x.json)).toEqual([{ note: 'reach me at a***@b.co', _redacted: { email: 1 } }, { note: 'none', _redacted: {} }]);
	});
});

describe('Dedupe node', () => {
	it('sends repeats (case and spaces ignored) to the second output, across executions', async () => {
		const seen = new Set<string>();
		let closed = 0;
		storeFactory.make = () => ({ setIfAbsent: async (k: string) => (seen.has(k) ? false : (seen.add(k), true)), close: () => closed++ });
		const params = { key: (i: number) => [' Ann@X.io', 'ann@x.io', 'bob@x.io'][i], namespace: 'leads', ttl: 60, normalize: true };
		const [fresh, dupes] = await new Dedupe().execute.call(ctx([{ n: 1 }, { n: 2 }, { n: 3 }], params));
		expect(fresh.map((x) => x.json.n)).toEqual([1, 3]);
		expect(dupes.map((x) => x.json.n)).toEqual([2]);
		const [again] = await new Dedupe().execute.call(ctx([{ n: 4 }], { ...params, key: () => 'bob@x.io' }));
		expect(again).toEqual([]);
		expect([...seen].every((k) => /^n8n:dedupe:leads:[0-9a-f]{64}$/.test(k))).toBe(true);   // hashed, no raw email
		expect(closed).toBe(2);
	});
});

describe('Verify Signature node', () => {
	it('routes invalid requests to the second output with the reason', async () => {
		const [ok, bad] = await new VerifySignature().execute.call(ctx([{ id: 1 }], { scheme: 'github', secret: 's', rawBody: '{}', headers: {}, tolerance: 300 }));
		expect(ok).toEqual([]);
		expect(bad[0].json._signature).toEqual({ valid: false, reason: 'missing x-hub-signature-256' });
	});
});
