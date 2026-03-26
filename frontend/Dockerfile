# Stage 1: Build (minimize disk: slim image, single RUN for deps + cache clean)
FROM node:22-alpine AS builder

WORKDIR /app

# Copy package files and install deps (no cache kept to save space)
COPY package.json package-lock.json ./
RUN npm ci && npm cache clean --force

# Copy source and build
COPY . .
RUN npm run build

# Stage 2: Production (minimal runner)
FROM node:22-alpine AS runner

WORKDIR /app

# Only what's needed to run the Nitro server
COPY --from=builder /app/.output ./.output
COPY --from=builder /app/package.json ./package.json

EXPOSE 3000

CMD ["node", ".output/server/index.mjs"]