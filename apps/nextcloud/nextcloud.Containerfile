ARG NEXTCLOUD_VERSION
FROM docker.io/library/nextcloud:${NEXTCLOUD_VERSION}-apache
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends libsmbclient-dev $PHPIZE_DEPS; \
    pecl install smbclient; \
    docker-php-ext-enable smbclient; \
    apt-mark manual libsmbclient0 'libsmbclient*'; \
    apt-get purge -y --auto-remove $PHPIZE_DEPS; \
    rm -rf /var/lib/apt/lists/* /tmp/pear
