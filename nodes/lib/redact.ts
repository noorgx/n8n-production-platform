// PII detection with checks that cut false positives: Luhn for card numbers, mod-97 for IBANs.
import { createHash } from 'node:crypto';

export type Kind = 'email' | 'phone' | 'card' | 'iban';
export type Mode = 'mask' | 'hash' | 'remove';

const PATTERNS: Record<Kind, RegExp> = {
	email: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g,
	iban: /\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?\b/g,
	card: /\b(?:\d[ -]?){13,19}\b/g,
	phone: /(?<![\w+])\+?\d[\d ()-]{7,}\d(?!\w)/g,
};
// Order matters: IBANs and cards contain digit runs that also look like phone numbers.
const ORDER: Kind[] = ['email', 'iban', 'card', 'phone'];

export function luhn(digits: string): boolean {
	const d = digits.replace(/\D/g, '');
	if (d.length < 13 || d.length > 19) return false;
	let sum = 0;
	for (let i = 0; i < d.length; i++) {
		let n = Number(d[d.length - 1 - i]);
		if (i % 2 === 1) {
			n *= 2;
			if (n > 9) n -= 9;
		}
		sum += n;
	}
	return sum % 10 === 0;
}

export function ibanValid(raw: string): boolean {
	const s = raw.replace(/\s/g, '').toUpperCase();
	if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(s)) return false;
	const moved = s.slice(4) + s.slice(0, 4);
	let rem = 0;
	for (const ch of moved) {
		const v = ch >= 'A' ? (ch.charCodeAt(0) - 55).toString() : ch;
		for (const c of v) rem = (rem * 10 + Number(c)) % 97;
	}
	return rem === 1;
}

function replacement(kind: Kind, value: string, mode: Mode, salt: string): string {
	if (mode === 'remove') return '';
	if (mode === 'hash') return `[${kind}:${createHash('sha256').update(salt + value).digest('hex').slice(0, 12)}]`;
	if (kind === 'email') {
		const [user, domain] = value.split('@');
		return `${user[0]}***@${domain}`;
	}
	const keep = value.replace(/\D/g, '').slice(-4);
	return `[${kind} ***${keep}]`;
}

export interface RedactResult {
	text: string;
	found: Partial<Record<Kind, number>>;
}

export function redactText(text: string, kinds: Kind[], mode: Mode = 'mask', salt = ''): RedactResult {
	const found: Partial<Record<Kind, number>> = {};
	let out = text;
	for (const kind of ORDER.filter((k) => kinds.includes(k))) {
		out = out.replace(PATTERNS[kind], (m) => {
			if (kind === 'card' && !luhn(m)) return m;
			if (kind === 'iban' && !ibanValid(m)) return m;
			// E.164 numbers have at most 15 digits; a 16-digit run that failed Luhn is not a phone number either.
			if (kind === 'phone' && (m.replace(/\D/g, '').length < 9 || m.replace(/\D/g, '').length > 15)) return m;
			if (m.startsWith('[') || m.includes('***')) return m;
			found[kind] = (found[kind] ?? 0) + 1;
			return replacement(kind, m, mode, salt);
		});
	}
	return { text: out, found };
}

/** Walks objects and arrays; only string values are scanned. Field names in `skip` are left untouched. */
export function redactValue(value: unknown, kinds: Kind[], mode: Mode, salt: string, skip: Set<string>, counts: Partial<Record<Kind, number>>): unknown {
	if (typeof value === 'string') {
		const r = redactText(value, kinds, mode, salt);
		for (const [k, n] of Object.entries(r.found)) counts[k as Kind] = (counts[k as Kind] ?? 0) + (n ?? 0);
		return r.text;
	}
	if (Array.isArray(value)) return value.map((v) => redactValue(v, kinds, mode, salt, skip, counts));
	if (value && typeof value === 'object') {
		return Object.fromEntries(Object.entries(value as Record<string, unknown>).map(([k, v]) => [k, skip.has(k) ? v : redactValue(v, kinds, mode, salt, skip, counts)]));
	}
	return value;
}
