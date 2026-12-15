FROM nginx:stable-alpine
RUN apk upgrade --no-cache
COPY index.html /usr/share/nginx/html/index.html
COPY admin/ /usr/share/nginx/html/admin/
EXPOSE 80
