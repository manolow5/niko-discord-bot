# Imagem do bot de musica 'niko'. Builda no GitHub Actions e roda no ZimaOS.
FROM python:3.13-slim

# ffmpeg: decodifica/transmite o audio (ja traz a libopus, usada pra codificar voz)
# ca-certificates: o ffmpeg precisa validar TLS ao buscar o stream do YouTube
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Deno: runtime JavaScript que o yt-dlp usa pra resolver os desafios do YouTube.
# Sem um runtime JS, o YouTube (2025+) serve formatos quebrados/curtos e o audio
# nao toca. O yt-dlp detecta o binario "deno" no PATH automaticamente.
COPY --from=denoland/deno:bin /deno /usr/local/bin/deno

# Roda como usuario nao-root (boa pratica de seguranca)
RUN useradd --create-home --uid 10001 appuser

WORKDIR /app

# Dependencias primeiro pra aproveitar o cache de camadas do Docker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Codigo da aplicacao
COPY bot.py .
COPY music ./music

# Logs aparecem na hora (sem buffering) nos logs do container
ENV PYTHONUNBUFFERED=1

USER appuser

CMD ["python", "bot.py"]
