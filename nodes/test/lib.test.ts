import { createHmac } from 'node:crypto';
import { describe, expect, it } from 'vitest';
import { ibanValid, luhn, redactText, redactValue } from '../lib/redact';
import { verify } from '../lib/signature';

describe('redact', () => {
	it('masks emails, real cards and IBANs; leaves numbers that only look like them', () => {
		const r = redactText('Mail ann.lee@example.com, card 4111 1111 1111 1111, not a card 4111 1111 1111 1112, IBAN GB82 WEST 1234 5698 7654 32',
			['email', 'card', 'iban', 'phone']);
		expect(r.text).toBe('Mail a***@example.com, card [card ***1111], not a card 4111 1111 1111 1112, IBAN [iban ***5432]');
		expect(r.found).toEqual({ email: 1, card: 1, iban: 1 });
	});
	it('masks phone numbers but not short numbers or order ids', () => {
		const r = redactText('Call +44 20 7946 0958 about order 12345', ['phone']);
		expect(r.text).toBe('Call [phone ***0958] about order 12345');
	});
	it('hash mode is stable per salt and hides the value', () => {
		const a = redactText('x@y.io', ['email'], 'hash', 's1').text;
		expect(a).toMatch(/^\[email:[0-9a-f]{12}\]$/);
		expect(redactText('x@y.io', ['email'], 'hash', 's1').text).toBe(a);
		expect(redactText('x@y.io', ['email'], 'hash', 's2').text).not.toBe(a);
	});
	it('walks nested objects and skips listed fields', () => {
		const counts = {};
		const out = redactValue({ id: 'a@b.co', contact: { emails: ['c@d.co'] }, n: 5 }, ['email'], 'mask', '', new Set(['id']), counts);
		expect(out).toEqual({ id: 'a@b.co', contact: { emails: ['c***@d.co'] }, n: 5 });
		expect(counts).toEqual({ email: 1 });
	});
	it('checksums', () => {
		expect(luhn('4111111111111111')).toBe(true);
		expect(luhn('4111111111111112')).toBe(false);
		expect(ibanValid('GB82WEST12345698765432')).toBe(true);
		expect(ibanValid('GB82WEST12345698765433')).toBe(false);
	});
});

describe('signatures', () => {
	const now = 1_700_000_000;
	it('Standard Webhooks spec vector', () => {
		const h = { 'webhook-id': 'msg_p5jXN8AQM9LWM0D4loKWxJek', 'webhook-timestamp': '1614265330', 'webhook-signature': 'v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE=' };
		expect(verify('standardWebhooks', 'whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw', h, '{"test": 2432232314}', 300, 1614265330)).toEqual({ valid: true });
		expect(verify('standardWebhooks', 'whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw', h, '{"test": 1}', 300, 1614265330).valid).toBe(false);
		expect(verify('standardWebhooks', 'whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw', h, '{"test": 2432232314}', 300, 1614265330 + 301).reason).toBe('timestamp outside tolerance');
	});
	it('Stripe', () => {
		const body = '{"id":"evt_1"}';
		const sig = createHmac('sha256', 'whsec_x').update(`${now}.${body}`).digest('hex');
		expect(verify('stripe', 'whsec_x', { 'Stripe-Signature': `t=${now},v1=${sig}` }, body, 300, now).valid).toBe(true);
		expect(verify('stripe', 'whsec_y', { 'Stripe-Signature': `t=${now},v1=${sig}` }, body, 300, now).valid).toBe(false);
	});
	it('GitHub', () => {
		const body = '{"zen":"ok"}';
		const sig = 'sha256=' + createHmac('sha256', 's3cret').update(body).digest('hex');
		expect(verify('github', 's3cret', { 'X-Hub-Signature-256': sig }, body).valid).toBe(true);
		expect(verify('github', 's3cret', {}, body).reason).toBe('missing x-hub-signature-256');
	});
});
