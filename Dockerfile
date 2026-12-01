FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libstdc++6 libgcc-s1 zlib1g libzstd1 liblz4-1 liblzma5 && rm -rf /var/lib/apt/lists/*
WORKDIR /work
ENTRYPOINT ["python", "build.py"]
