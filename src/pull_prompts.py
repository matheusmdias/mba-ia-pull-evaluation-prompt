"""
Script para fazer pull de prompts do LangSmith Prompt Hub.

Este script:
1. Conecta ao LangSmith Prompt Hub onde o prompt semente está publicado
2. Faz pull do prompt semente do desafio (leonanluppi/bug_to_user_story_v1)
3. Salva localmente em prompts/bug_to_user_story_v1.yml

Sobre os endpoints (deployments) do LangSmith:

- O prompt semente é público e está no Hub do deployment principal
  (https://api.smith.langchain.com).
- Se o seu workspace também está nesse deployment, o pull usa as suas
  credenciais do .env (LANGSMITH_API_KEY).
- Se o seu workspace está em outro deployment (ex.: AWS ou EU, definido em
  LANGSMITH_ENDPOINT), a sua API key não é válida no deployment principal.
  Como o prompt é público, o pull é feito sem credenciais nesse caso.

O endpoint de onde o prompt é puxado pode ser trocado com a variável
LANGSMITH_HUB_PULL_ENDPOINT (padrão: https://api.smith.langchain.com).
"""

import os
import sys
import warnings
from datetime import date
from pathlib import Path

import yaml
from dotenv import load_dotenv
from langchain_core.prompts import (
    ChatPromptTemplate,
    HumanMessagePromptTemplate,
    SystemMessagePromptTemplate,
)
from langsmith import Client
from langsmith.utils import LangSmithMissingAPIKeyWarning
from utils import save_yaml, check_env_vars, print_section_header

load_dotenv()

SEED_PROMPT = "leonanluppi/bug_to_user_story_v1"
PUBLIC_HUB_ENDPOINT = "https://api.smith.langchain.com"
OUTPUT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "bug_to_user_story_v1.yml"


def _represent_multiline_as_block(dumper: yaml.Dumper, value: str) -> yaml.ScalarNode:
    # Grava textos de várias linhas no estilo bloco (|), legível como o YAML original,
    # em vez de uma única string cheia de "\n".
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


yaml.add_representer(str, _represent_multiline_as_block)


def resolve_hub_endpoint() -> tuple[str, bool]:
    """
    Returns:
        (endpoint do Hub de onde o prompt será puxado,
         se ele é o mesmo deployment do workspace configurado em LANGSMITH_ENDPOINT)
    """
    hub_endpoint = (os.getenv("LANGSMITH_HUB_PULL_ENDPOINT") or PUBLIC_HUB_ENDPOINT).strip().rstrip("/")
    workspace_endpoint = (os.getenv("LANGSMITH_ENDPOINT") or PUBLIC_HUB_ENDPOINT).strip().rstrip("/")
    return hub_endpoint, hub_endpoint == workspace_endpoint


def build_hub_client(hub_endpoint: str, use_credentials: bool) -> Client:
    if use_credentials:
        return Client(api_url=hub_endpoint)

    # Deployment diferente do workspace: a API key do .env não vale lá. O prompt é
    # público, então o pull é anônimo (api_key="" impede o SDK de ler a chave do
    # ambiente). O aviso de "API key ausente" é esperado e não se aplica aqui.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", LangSmithMissingAPIKeyWarning)
        return Client(api_url=hub_endpoint, api_key="", auto_batch_tracing=False)


def extract_messages(prompt: ChatPromptTemplate) -> tuple[str, str]:
    """Extrai os templates de system e user de um ChatPromptTemplate."""
    system_prompt, user_prompt = "", ""

    for message in prompt.messages:
        if isinstance(message, SystemMessagePromptTemplate):
            system_prompt = message.prompt.template
        elif isinstance(message, HumanMessagePromptTemplate):
            user_prompt = message.prompt.template
        else:
            raise ValueError(f"Tipo de mensagem não suportado no prompt: {type(message).__name__}")

    if not system_prompt.strip():
        raise ValueError("O prompt puxado não tem system prompt")

    return system_prompt, user_prompt


def pull_prompts_from_langsmith(client: Client, hub_endpoint: str) -> bool:
    print(f"Puxando prompt: {SEED_PROMPT}")

    try:
        # O prompt semente tem dono explícito ("owner/nome"). O SDK bloqueia esse pull
        # por padrão porque um prompt do Hub é um objeto LangChain serializado; aqui a
        # origem é conhecida (prompt do desafio), então o risco é aceito.
        prompt = client.pull_prompt(SEED_PROMPT, dangerously_pull_public_prompt=True)
        system_prompt, user_prompt = extract_messages(prompt)
    except Exception as e:
        print(f"❌ Erro ao puxar o prompt '{SEED_PROMPT}': {e}")
        return False

    commit_hash = (prompt.metadata or {}).get("lc_hub_commit_hash", "")
    print(f"   ✓ Prompt recebido (commit {commit_hash[:8] or 'desconhecido'})")
    print(f"   ✓ Variáveis de entrada: {', '.join(prompt.input_variables)}")

    prompt_data = {
        "bug_to_user_story_v1": {
            "description": "Prompt para converter relatos de bugs em User Stories",
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "version": "v1",
            "tags": ["bug-analysis", "user-story", "product-management"],
            "source": {
                "hub": hub_endpoint,
                "prompt": SEED_PROMPT,
                "commit": commit_hash,
                "pulled_at": date.today().isoformat(),
            },
        }
    }

    if not save_yaml(prompt_data, str(OUTPUT_PATH)):
        return False

    print(f"   ✓ Prompt salvo em: prompts/{OUTPUT_PATH.name}")
    return True


def main():
    """Função principal"""
    print_section_header("PULL DO PROMPT INICIAL (LANGSMITH PROMPT HUB)")

    hub_endpoint, same_deployment = resolve_hub_endpoint()
    if same_deployment and not check_env_vars(["LANGSMITH_API_KEY"]):
        return 1

    access = "com as credenciais do .env" if same_deployment else "sem credenciais, prompt público"
    print(f"Hub: {hub_endpoint} ({access})")

    client = build_hub_client(hub_endpoint, use_credentials=same_deployment)
    if not pull_prompts_from_langsmith(client, hub_endpoint):
        return 1

    print("\n✅ Pull concluído!")
    print("Próximo passo: analise prompts/bug_to_user_story_v1.yml e otimize em")
    print("prompts/bug_to_user_story_v2.yml.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
