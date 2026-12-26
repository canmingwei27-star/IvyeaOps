FROM node:22-alpine
WORKDIR /updater
COPY deploy/docker/updater/agent.mjs deploy/docker/updater/core.mjs deploy/docker/updater/engine.mjs ./
ENV NODE_ENV=production
ENTRYPOINT ["node", "agent.mjs"]
