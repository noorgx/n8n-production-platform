// Minimal Redis client (RESP2) for one job: SET key value NX EX ttl. No runtime dependencies in the node package.
import net from 'node:net';
import tls from 'node:tls';

export interface RedisOptions {
	host: string;
	port: number;
	password?: string;
	user?: string;
	db?: number;
	tls?: boolean;
	timeoutMs?: number;
}

export interface KeyStore {
	setIfAbsent(key: string, value: string, ttlSeconds: number): Promise<boolean>;
	close(): void;
}

const encode = (args: string[]) => `*${args.length}\r\n` + args.map((a) => `$${Buffer.byteLength(a)}\r\n${a}\r\n`).join('');

export class RespClient implements KeyStore {
	private sock: net.Socket;
	private buf = '';
	private waiting: Array<{ resolve: (v: string | null) => void; reject: (e: Error) => void }> = [];
	private ready: Promise<void>;

	constructor(o: RedisOptions) {
		this.sock = o.tls ? tls.connect({ host: o.host, port: o.port, servername: o.host }) : net.connect({ host: o.host, port: o.port });
		this.sock.setTimeout(o.timeoutMs ?? 5000, () => this.fail(new Error('redis timeout')));
		this.sock.on('data', (d) => this.onData(d.toString('utf8')));
		this.sock.on('error', (e) => this.fail(e));
		this.ready = new Promise((resolve, reject) => {
			this.sock.once(o.tls ? 'secureConnect' : 'connect', async () => {
				try {
					if (o.password) await this.cmd(o.user ? ['AUTH', o.user, o.password] : ['AUTH', o.password]);
					if (o.db) await this.cmd(['SELECT', String(o.db)]);
					resolve();
				} catch (e) {
					reject(e as Error);
				}
			});
			this.sock.once('error', reject);
		});
	}

	private fail(e: Error) {
		for (const w of this.waiting.splice(0)) w.reject(e);
		this.sock.destroy();
	}

	private onData(chunk: string) {
		this.buf += chunk;
		while (this.waiting.length) {
			const nl = this.buf.indexOf('\r\n');
			if (nl < 0) return;
			const line = this.buf.slice(0, nl);
			const type = line[0];
			if (type === '$') {
				const len = Number(line.slice(1));
				if (len < 0) {
					this.buf = this.buf.slice(nl + 2);
					this.waiting.shift()!.resolve(null);
					continue;
				}
				if (this.buf.length < nl + 2 + len + 2) return;
				const val = this.buf.slice(nl + 2, nl + 2 + len);
				this.buf = this.buf.slice(nl + 2 + len + 2);
				this.waiting.shift()!.resolve(val);
				continue;
			}
			this.buf = this.buf.slice(nl + 2);
			const w = this.waiting.shift()!;
			if (type === '-') w.reject(new Error(`redis: ${line.slice(1)}`));
			else w.resolve(line.slice(1));
		}
	}

	private cmd(args: string[]): Promise<string | null> {
		return new Promise((resolve, reject) => {
			this.waiting.push({ resolve, reject });
			this.sock.write(encode(args));
		});
	}

	async setIfAbsent(key: string, value: string, ttlSeconds: number): Promise<boolean> {
		await this.ready;
		return (await this.cmd(['SET', key, value, 'NX', 'EX', String(ttlSeconds)])) === 'OK';
	}

	close() {
		this.sock.end();
	}
}
