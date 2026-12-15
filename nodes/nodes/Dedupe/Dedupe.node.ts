import { NodeConnectionTypes, NodeOperationError, type IExecuteFunctions, type INodeExecutionData, type INodeType, type INodeTypeDescription } from 'n8n-workflow';
import { createHash } from 'node:crypto';
import { RespClient, type KeyStore } from '../../lib/resp';

/** Exposed for tests: swap the store factory. */
export const storeFactory = { make: (c: Record<string, unknown>): KeyStore => new RespClient({
	host: String(c.host), port: Number(c.port), user: (c.user as string) || undefined, password: (c.password as string) || undefined,
	db: Number(c.database) || 0, tls: Boolean(c.tls),
}) };

export class Dedupe implements INodeType {
	description: INodeTypeDescription = {
		displayName: 'Dedupe (Redis)',
		name: 'opsDedupe',
		icon: 'file:dedupe.svg',
		group: ['transform'],
		version: 1,
		description: 'Route items seen before (across executions and workers) to a second output. Atomic SET NX with expiry.',
		defaults: { name: 'Dedupe' },
		inputs: [NodeConnectionTypes.Main],
		outputs: [NodeConnectionTypes.Main, NodeConnectionTypes.Main],
		outputNames: ['New', 'Duplicate'],
		credentials: [{ name: 'opsRedisApi', required: true }],
		properties: [
			{ displayName: 'Key', name: 'key', type: 'string', default: '={{ $json.email }}', required: true, description: 'Value that identifies a duplicate' },
			{ displayName: 'Namespace', name: 'namespace', type: 'string', default: '={{ $workflow.id }}', description: 'Keys are scoped per namespace' },
			{ displayName: 'Remember For (Seconds)', name: 'ttl', type: 'number', default: 86400, typeOptions: { minValue: 1 } },
			{ displayName: 'Normalize', name: 'normalize', type: 'boolean', default: true, description: 'Whether to trim and lower-case the key first' },
		],
	};

	async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
		const items = this.getInputData();
		const store = storeFactory.make(await this.getCredentials('opsRedisApi'));
		const fresh: INodeExecutionData[] = [];
		const dupes: INodeExecutionData[] = [];
		try {
			for (let i = 0; i < items.length; i++) {
				let key = String(this.getNodeParameter('key', i) ?? '');
				if (!key) throw new NodeOperationError(this.getNode(), 'dedupe key is empty', { itemIndex: i });
				if (this.getNodeParameter('normalize', i)) key = key.trim().toLowerCase();
				const ns = String(this.getNodeParameter('namespace', i));
				const hashed = createHash('sha256').update(key).digest('hex');   // no raw PII stored in Redis
				const isNew = await store.setIfAbsent(`n8n:dedupe:${ns}:${hashed}`, String(Date.now()), this.getNodeParameter('ttl', i) as number);
				(isNew ? fresh : dupes).push({ json: items[i].json, pairedItem: { item: i } });
			}
		} finally {
			store.close();
		}
		return [fresh, dupes];
	}
}
