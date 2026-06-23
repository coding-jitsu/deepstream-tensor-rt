FROM FROM nvcr.io/nvidia/deepstream:8.0-samples-multiarch

RUN apt-get update && apt-get install -y \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install pyzmq orjson

WORKDIR /app

COPY ./app /app

CMD ["python3", "main.py"]