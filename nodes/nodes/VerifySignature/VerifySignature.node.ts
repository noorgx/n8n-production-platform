import { NodeConnectionTypes, NodeOperationError, type IExecuteFunctions, type INodeExecutionData, type INodeType, type INodeTypeDescription } from 'n8n-workflow';
import { verify, type Scheme } from '../../lib/signature';

export class VerifySignature implements INodeType {
	description: INodeTypeDescription = {
		displayName: 'Verify Webhook Signature',
		name: 'verifySignature',
		icon: 'file:verifySignature.svg',
		group: ['transform'],
		version: 1,
		description: 'Check HMAC signatures (Standard Webhooks, Stripe, GitHub) on raw webhook bodies; invalid requests go to the second output',
		defaults: { name: 'Verify Signature' },
		inputs: [NodeConnectionTypes.Main],
		outputs: [NodeConnectionTypes.Main, NodeConnectionTypes.Main],
		outputNames: ['Valid', 'Invalid'],
		properties: [
			{
				displayName: 'Scheme', name: 'scheme', type: 'options', default: 'standardWebhooks',
				options: [{ name: 'GitHub', value: 'github' }, { name: 'Standard Webhooks', value: 'standardWebhooks' }, { name: 'Stripe', value: 'stripe' }],
			},
			{ displayName: 'Secret', name: 'secret', type: 'string', typeOptions: { password: true }, default: '', required: true },
			{ displayName: 'Raw Body', name: 'rawBody', type: 'string', default: '={{ $json.rawBody }}', description: 'Exact request body as received' },
			{ displayName: 'Headers', name: 'headers', type: 'json', default: '={{ $json.headers }}' },
			{ displayName: 'Tolerance (Seconds)', name: 'tolerance', type: 'number', default: 300 },
		],
	};

	async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
		const items = this.getInputData();
		const ok: INodeExecutionData[] = [];
		const bad: INodeExecutionData[] = [];
		for (let i = 0; i < items.length; i++) {
			const secret = this.getNodeParameter('secret', i) as string;
			if (!secret) throw new NodeOperationError(this.getNode(), 'secret is required', { itemIndex: i });
			const raw = this.getNodeParameter('rawBody', i);
			const headers = this.getNodeParameter('headers', i) as Record<string, string>;
			const r = verify(this.getNodeParameter('scheme', i) as Scheme, secret, headers ?? {}, typeof raw === 'string' ? raw : JSON.stringify(raw),
				this.getNodeParameter('tolerance', i) as number);
			(r.valid ? ok : bad).push({ json: { ...items[i].json, _signature: r }, pairedItem: { item: i } });
		}
		return [ok, bad];
	}
}
