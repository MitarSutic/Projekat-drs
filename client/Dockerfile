# 1) izgradnja: Vite pravi staticke fajlove
FROM node:24-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Adresa Engine-a se "ugradjuje" u klijent pri izgradnji (vidi VITE_API_URL u .env).
# Posle promene adrese treba ponovo: docker compose up -d --build client
ARG VITE_API_URL=http://127.0.0.1:5000
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# 2) posluzivanje: Nginx
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
