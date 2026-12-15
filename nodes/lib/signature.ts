// Webhook signature checks for three common schemes. Constant-time comparison, timestamp tolerance against replays.
import { createHmac, timingSafeEqual } from 'node:crypto';

export type Scheme = 'standardWebhooks' | 'stripe' | 'github';

export interface Check {
	valid: boolean;
	reason?: string;
}

const eq = (a: string, b: string) => {
	const x = Buffer.from(a);
	const y = Buffer.from(b);
	return x.length === y.length && timingSafeEqual(x, y);
};

export function verify(scheme: Scheme, secret: string, headers: Record<string, string | undefined>, rawBody: string, toleranceS = 300, nowS = Math.floor(Date.now() / 1000)): Check {
	const h = Object.fromEntries(Object.entries(headers).map(([k, v]) => [k.toLowerCase(), v ?? '']));
	if (scheme === 'github') {
		const sig = h['x-hub-signature-256'];
		if (!sig?.startsWith('sha256=')) return { valid: false, reason: 'missing x-hub-signature-256' };
		const expected = 'sha256=' + createHmac('sha256', secret).update(rawBody).digest('hex');
		return eq(sig, expected) ? { valid: true } : { valid: false, reason: 'signature mismatch' };
	}
	if (scheme === 'stripe') {
		const parts = Object.fromEntries((h['stripe-signature'] ?? '').split(',').map((p) => p.split('=', 2) as [string, string]));
		const t = Number(parts.t);
		if (!t || !parts.v1) return { valid: false, reason: 'missing stripe-signature' };
		if (Math.abs(nowS - t) > toleranceS) return { valid: false, reason: 'timestamp outside tolerance' };
		const expected = createHmac('sha256', secret).update(`${t}.${rawBody}`).digest('hex');
		return eq(parts.v1, expected) ? { valid: true } : { valid: false, reason: 'signature mismatch' };
	}
	const id = h['webhook-id'];
	const ts = Number(h['webhook-timestamp']);
	const sigs = h['webhook-signature'];
	if (!id || !ts || !sigs) return { valid: false, reason: 'missing webhook-id / webhook-timestamp / webhook-signature' };
	if (Math.abs(nowS - ts) > toleranceS) return { valid: false, reason: 'timestamp outside tolerance' };
	const key = Buffer.from(secret.replace(/^whsec_/, ''), 'base64');
	const expected = createHmac('sha256', key).update(`${id}.${ts}.${rawBody}`).digest('base64');
	const ok = sigs.split(' ').some((s) => s.startsWith('v1,') && eq(s.slice(3), expected));
	return ok ? { valid: true } : { valid: false, reason: 'signature mismatch' };
}
