# ── Frontend: nginx serving static files ─────────────────────────────────────
FROM nginx:alpine

# Remove the default nginx welcome page
RUN rm -rf /usr/share/nginx/html/*

# Copy static frontend assets
COPY index.html  /usr/share/nginx/html/index.html
COPY app.js      /usr/share/nginx/html/app.js
COPY index.css   /usr/share/nginx/html/index.css

# Copy custom nginx config
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
