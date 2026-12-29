FROM nginx:stable-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce
ARG HEALTH=healthy
COPY index.html /usr/share/nginx/html/index.html
COPY estilos/style.css /usr/share/nginx/html/estilos/style.css
COPY aws-lab/nginx.conf /etc/nginx/conf.d/default.conf
COPY aws-lab/health/${HEALTH}.conf /etc/nginx/health.conf
RUN nginx -t
EXPOSE 8080
