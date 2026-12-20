FROM node:22-alpine
WORKDIR /app
ENV API_INTERNAL=http://api:8000 NEXT_TELEMETRY_DISABLED=1
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build && chown -R node /app/.next
USER node
CMD ["npm","start"]
