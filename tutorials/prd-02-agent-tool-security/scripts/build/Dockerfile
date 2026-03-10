FROM docker.io/llamastack/distribution-starter:0.2.16

USER root

RUN pip install --no-cache-dir llama-stack-provider-trustyai-fms==0.1.4 && \
    mkdir -p /app/providers.d/remote/safety && \
    chmod -R a+rX /usr/local/lib/python3.12/site-packages/

COPY trustyai_fms.yaml /app/providers.d/remote/safety/trustyai_fms.yaml
