"""
Executa um script do projeto com timeout e mais retentativas nas chamadas ao Gemini.

Por que existe: no plano gratuito do Gemini, algumas requisições ficam presas no
servidor por vários minutos (observado em 28/12/2026, enquanto requisições novas
respondiam em segundos). O ChatGoogleGenerativeAI criado por utils.get_llm não
define timeout, então uma única requisição presa trava a avaliação inteira.

Também acontecem picos de "503 UNAVAILABLE / high demand" mais longos que as 6
tentativas padrão do cliente (~30 s de backoff); quando todas falham, o juiz de
metrics.py devolve nota 0.0 para aquela métrica.

Este wrapper só ajusta o transporte: define um timeout padrão por requisição e
mais tentativas. O SDK do Google trata timeout, 429 e 503 como erros transitórios
e repete a chamada com backoff exponencial (limitado a 60 s entre tentativas).
Prompts, métricas, dataset e lógica de avaliação não mudam: o script alvo roda
sem alterações, como se fosse chamado diretamente.

Uso (na raiz do repositório):
    python src/run_with_timeout.py src/evaluate.py
    python src/run_with_timeout.py src/evaluate_v1.py

Variáveis opcionais: LLM_REQUEST_TIMEOUT (segundos por requisição, padrão 60) e
LLM_MAX_RETRIES (tentativas por chamada, padrão 10).
"""

import os
import runpy
import sys
from pathlib import Path

import langchain_google_genai

DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_RETRIES = 10


def install_transport_defaults(seconds: float, retries: int) -> None:
    base = langchain_google_genai.ChatGoogleGenerativeAI

    class ChatGoogleGenerativeAI(base):
        timeout: float | None = seconds
        max_retries: int = retries

    # utils.get_llm importa a classe dentro da função, no momento da chamada, então
    # trocar o atributo do módulo basta para que o modelo já nasça com esses padrões.
    langchain_google_genai.ChatGoogleGenerativeAI = ChatGoogleGenerativeAI


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Uso: python src/run_with_timeout.py <script.py> [argumentos...]")

    script = Path(sys.argv[1]).resolve()
    seconds = float(os.getenv("LLM_REQUEST_TIMEOUT") or DEFAULT_TIMEOUT_SECONDS)
    retries = int(os.getenv("LLM_MAX_RETRIES") or DEFAULT_MAX_RETRIES)
    install_transport_defaults(seconds, retries)
    print(f"[run_with_timeout] Gemini: timeout de {seconds:.0f}s por requisição, até {retries} tentativas")

    sys.argv = [str(script), *sys.argv[2:]]
    sys.path.insert(0, str(script.parent))
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
