FROM nginx:1.27-alpine

# Install openssl for self-signed fallback generation and gettext for envsubst
RUN apk add --no-cache openssl gettext

RUN rm -f /etc/nginx/conf.d/default.conf

# Copy template and entrypoint
COPY docker/nginx/templates/default.conf.template /etc/nginx/templates/default.conf.template
COPY docker/nginx/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 80 443

ENTRYPOINT ["/entrypoint.sh"]
CMD ["nginx", "-g", "daemon off;"]
