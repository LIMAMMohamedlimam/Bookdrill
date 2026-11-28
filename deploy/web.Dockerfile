# BookDrill PWA: built with Vite, served by nginx, which proxies /api to the api service.
FROM node:22-slim AS build
RUN npm install -g pnpm@10.28.0
WORKDIR /web
COPY web/package.json web/pnpm-lock.yaml web/pnpm-workspace.yaml web/.npmrc ./
RUN pnpm install --frozen-lockfile
COPY web ./
RUN pnpm exec vite build

FROM nginx:1.27-alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 80
