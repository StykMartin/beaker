FROM quay.io/centos/centos:stream10 AS base
RUN dnf install -y --setopt=install_weak_deps=False \
        cpio createrepo_c krb5-libs mariadb-connector-c openldap python3 python3-dnf python3-pwquality \
        python3-rpm \
    && dnf clean all

FROM base AS build
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/beaker UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
RUN dnf install -y --setopt=install_weak_deps=False \
        gcc krb5-devel mariadb-connector-c-devel openldap-devel python3-devel \
    && uv venv --system-site-packages --python /usr/bin/python3 /opt/beaker
WORKDIR /src
COPY pyproject.toml uv.lock ./
COPY Common/pyproject.toml Common/
COPY Server/pyproject.toml Server/
RUN uv sync --locked --package beaker-server --no-install-workspace
RUN uv sync --locked --inexact --only-group container
COPY Common Common
COPY Server Server
RUN uv sync --locked --inexact --no-editable --package beaker-server \
    && cp -r Server/bkr/server/static /opt/beaker/lib/python3.12/site-packages/bkr/server/

FROM build AS assets
RUN dnf install -y --setopt=install_weak_deps=False nodejs nodejs-npm \
    && npm install --global --ignore-scripts uglify-js@3.19.3 \
    && uv sync --locked --inexact --only-group assets
RUN cd Server/assets \
    && /opt/beaker/bin/python -c 'from bkr.server import assets; print("\n".join(assets.list_asset_sources(".")))' \
        | xargs -I{} install -D -m0644 {} /usr/share/bkr/server/assets/{}
RUN PATH=/opt/beaker/bin:$PATH BEAKER_CONFIG_FILE=/src/Server/server.cfg \
    python -c 'from bkr.server.util import load_config; load_config(); from bkr.server.assets import get_asset_urls; print(get_asset_urls())'

FROM base
ENV PATH=/opt/beaker/bin:$PATH PYTHONUNBUFFERED=1
COPY --from=build /opt/beaker /opt/beaker
COPY --from=assets /usr/share/bkr/server/assets /usr/share/bkr/server/assets
COPY --from=assets /var/cache/beaker/assets /var/cache/beaker/assets
COPY Server/server.cfg /etc/beaker/server.cfg
RUN useradd --uid 1001 --gid 0 --no-create-home beaker \
    && install -d -o beaker -g 0 -m 0775 /var/lib/beaker /var/www/beaker \
        /var/www/beaker/logs /var/www/beaker/rpms /var/www/beaker/repos /var/www/beaker/harness
USER beaker
EXPOSE 8080
CMD ["gunicorn", "--bind", ":8080", "--workers", "8", "--timeout", "300", "--max-requests", "1000", \
     "--max-requests-jitter", "100", "--worker-tmp-dir", "/dev/shm", "--no-control-socket", \
     "--access-logfile", "-", "bkr.server.wsgi:application"]
