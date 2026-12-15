import type { ICredentialType, INodeProperties } from 'n8n-workflow';

export class OpsRedisApi implements ICredentialType {
	name = 'opsRedisApi';
	displayName = 'Ops Toolkit Redis';
	documentationUrl = 'https://github.com/noorgx/n8n-production-platform#dedupe';
	properties: INodeProperties[] = [
		{ displayName: 'Host', name: 'host', type: 'string', default: 'redis' },
		{ displayName: 'Port', name: 'port', type: 'number', default: 6379 },
		{ displayName: 'User', name: 'user', type: 'string', default: '' },
		{ displayName: 'Password', name: 'password', type: 'string', typeOptions: { password: true }, default: '' },
		{ displayName: 'Database', name: 'database', type: 'number', default: 0 },
		{ displayName: 'TLS', name: 'tls', type: 'boolean', default: false },
	];
}
