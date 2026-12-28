"""
Avalia o prompt original (v1) para a comparação v1 vs v2 do README.

O src/evaluate.py (que não deve ser alterado) avalia apenas
{USERNAME_LANGSMITH_HUB}/bug_to_user_story_v2. Este script reaproveita as mesmas
funções dele (mesmo dataset, mesmas 5 métricas e mesmos modelos do .env):

1. Publica no workspace, como prompt privado, a cópia local do v1
   (prompts/bug_to_user_story_v1.yml, gerada pelo pull_prompts.py). Isso é
   necessário porque o evaluate.py puxa os prompts do workspace configurado em
   LANGSMITH_ENDPOINT, e o original pode estar em outro deployment.
2. Roda o experimento no LangSmith e exibe o resultado no mesmo formato do evaluate.py.

Uso: python src/evaluate_v1.py
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client
from evaluate import create_evaluation_dataset, display_results, run_experiment
from push_prompts import push_prompt_to_langsmith
from utils import check_env_vars, load_yaml, print_section_header

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parent.parent
PROMPT_V1_PATH = REPO_ROOT / "prompts" / "bug_to_user_story_v1.yml"
PROMPT_KEY = "bug_to_user_story_v1"


def main():
    print_section_header("AVALIAÇÃO DO PROMPT ORIGINAL (v1)")

    required_vars = ["LANGSMITH_API_KEY", "LANGSMITH_PROJECT", "USERNAME_LANGSMITH_HUB",
                     "LLM_PROVIDER", "LLM_MODEL", "EVAL_MODEL"]
    if not check_env_vars(required_vars):
        return 1

    prompts = load_yaml(str(PROMPT_V1_PATH))
    if not prompts or PROMPT_KEY not in prompts:
        print(f"❌ {PROMPT_V1_PATH.name} não encontrado. Rode antes: python src/pull_prompts.py")
        return 1

    prompt_name = f"{os.getenv('USERNAME_LANGSMITH_HUB').strip()}/{PROMPT_KEY}"
    print(f"📦 Publicando a cópia local do v1 como {prompt_name} (privado)")
    if not push_prompt_to_langsmith(
        prompt_name,
        prompts[PROMPT_KEY],
        is_public=False,
        commit_description="Cópia de leonanluppi/bug_to_user_story_v1 para o baseline da avaliação",
    ):
        return 1

    client = Client()
    dataset_name = f"{os.getenv('LANGSMITH_PROJECT')}-eval"
    # Caminho relativo à raiz do repositório, como no evaluate.py.
    os.chdir(REPO_ROOT)
    create_evaluation_dataset(client, dataset_name, "datasets/bug_to_user_story.jsonl")

    scores, experiment_url = run_experiment(client, prompt_name, dataset_name)
    display_results(prompt_name, scores)
    print(f"\nExperimento no LangSmith:\n  {experiment_url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
