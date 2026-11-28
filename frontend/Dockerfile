# syntax=docker/dockerfile:1.7
FROM node:22-alpine AS build
WORKDIR /app
# Optional: trust an extra CA when building behind a TLS-intercepting proxy (--secret id=extra_ca,src=ca.crt)
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/extra_ca; fi; \
    npm ci --no-audit --no-fund
COPY . .
ARG VITE_API_BASE_URL=/api/v1
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build
# Pin the inline theme script in the CSP by hash instead of allowing 'unsafe-inline'.
RUN HASH=$(node -e "const h=require('fs').readFileSync('dist/index.html','utf8');const m=h.match(/<script>([\s\S]*?)<\/script>/);console.log(require('crypto').createHash('sha256').update(m[1]).digest('base64'))") \
    && sed "s|sha256-REPLACED_AT_BUILD|sha256-$HASH|g" nginx.conf > /tmp/nginx.conf

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY --from=build /tmp/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD wget -qO- http://127.0.0.1:8080/health || exit 1
