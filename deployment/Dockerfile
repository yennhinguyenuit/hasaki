FROM frappe/bench@sha256:5586b288629c0d0c52434611eaac8e89e1d1ed2d6f13f9ff49731b172154940f
USER frappe
RUN python3.12 -c "import sys; assert sys.version_info[:3] == (3, 12, 15)"
RUN mkdir -p /home/frappe/hasaki-bench
# This image has a recent MariaDB client whose default requires TLS. The local
# database is confined to this private Compose network and has no host port.
RUN printf '[client]\nskip-ssl\n' > /home/frappe/.my.cnf && chmod 600 /home/frappe/.my.cnf
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    NODE_OPTIONS=--max-old-space-size=1536 \
    PIP_CONSTRAINT=/opt/hasaki/requirements/frappe15-py312.constraints.txt \
    UV_CONSTRAINT=/opt/hasaki/requirements/frappe15-py312.constraints.txt
WORKDIR /home/frappe
CMD ["bash", "/opt/hasaki/scripts/bench-entrypoint.sh"]
