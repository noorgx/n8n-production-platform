import { NodeConnectionTypes, type IDataObject, type IExecuteFunctions, type INodeExecutionData, type INodeType, type INodeTypeDescription } from 'n8n-workflow';
import { redactValue, type Kind, type Mode } from '../../lib/redact';

export class PiiRedact implements INodeType {
	description: INodeTypeDescription = {
		displayName: 'PII Redact',
		name: 'piiRedact',
		icon: 'file:piiRedact.svg',
		group: ['transform'],
		version: 1,
		description: 'Mask, hash or remove emails, phone numbers, card numbers (Luhn-checked) and IBANs (mod-97 checked)',
		defaults: { name: 'PII Redact' },
		inputs: [NodeConnectionTypes.Main],
		outputs: [NodeConnectionTypes.Main],
		usableAsTool: true,
		properties: [
			{
				displayName: 'Detect', name: 'kinds', type: 'multiOptions', default: ['email', 'phone', 'card', 'iban'],
				options: [
					{ name: 'Card Number', value: 'card' }, { name: 'Email', value: 'email' },
					{ name: 'IBAN', value: 'iban' }, { name: 'Phone', value: 'phone' },
				],
			},
			{
				displayName: 'Mode', name: 'mode', type: 'options', default: 'mask',
				options: [
					{ name: 'Mask (Keep Last 4)', value: 'mask' }, { name: 'Hash (Salted SHA-256)', value: 'hash' }, { name: 'Remove', value: 'remove' },
				],
			},
			{ displayName: 'Salt', name: 'salt', type: 'string', typeOptions: { password: true }, default: '', displayOptions: { show: { mode: ['hash'] } } },
			{ displayName: 'Fields to Skip', name: 'skip', type: 'string', default: '', description: 'Comma-separated field names left untouched (e.g. ID)' },
			{ displayName: 'Add Summary Field', name: 'summary', type: 'boolean', default: true, description: 'Whether to add _redacted with counts per kind' },
		],
	};

	async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
		const items = this.getInputData();
		const out: INodeExecutionData[] = [];
		for (let i = 0; i < items.length; i++) {
			const kinds = this.getNodeParameter('kinds', i) as Kind[];
			const mode = this.getNodeParameter('mode', i) as Mode;
			const salt = mode === 'hash' ? (this.getNodeParameter('salt', i) as string) : '';
			const skip = new Set((this.getNodeParameter('skip', i) as string).split(',').map((s) => s.trim()).filter(Boolean));
			const counts = {};
			const json = redactValue(items[i].json, kinds, mode, salt, skip, counts) as IDataObject;
			if (this.getNodeParameter('summary', i)) json._redacted = counts;
			out.push({ json, pairedItem: { item: i } });
		}
		return [out];
	}
}
