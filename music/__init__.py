"""Pacote do bot de musica 'niko'.

Configura o bundle de certificados CA via `certifi` assim que o pacote e
importado. Isso e necessario porque o Python do python.org no macOS nao instala
os certificados CA por padrao, fazendo o yt-dlp e a conexao com o Discord
falharem com 'CERTIFICATE_VERIFY_FAILED'. Definir SSL_CERT_FILE resolve para
todos os clientes SSL do processo (yt-dlp, aiohttp). Roda antes de qualquer
conexao de rede porque o pacote e importado no load_extension, antes de
`bot.start()`.
"""

import os

try:
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except ImportError:  # certifi opcional; sistemas com CA configurada nao precisam
    pass
