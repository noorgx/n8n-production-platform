# n8n with the ops-toolkit community nodes baked in (no runtime npm install on start).
FROM node:22-bookworm AS nodes
WORKDIR /src
COPY nodes/package.json nodes/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY nodes/ ./
RUN npm run build && npm test && npm prune --omit=dev

FROM n8nio/n8n:3.6.4
# Installed where n8n looks for community packages, so node types are "n8n-nodes-ops-toolkit.<name>" exactly as after an
# npm install from the community nodes screen (N8N_CUSTOM_EXTENSIONS would load them as "CUSTOM.<name>" instead).
ARG PKG=/home/node/.n8n/nodes/node_modules/n8n-nodes-ops-toolkit
USER root
RUN mkdir -p $PKG && echo '{"name":"installed-nodes","private":true,"dependencies":{"n8n-nodes-ops-toolkit":"1.0.0"}}' > /home/node/.n8n/nodes/package.json \
 && chown -R node:node /home/node/.n8n
COPY --from=nodes --chown=node:node /src/package.json /src/index.js $PKG/
COPY --from=nodes --chown=node:node /src/dist $PKG/dist
USER node
