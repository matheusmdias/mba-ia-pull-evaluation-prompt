"""
Script para fazer push de prompts otimizados ao LangSmith Prompt Hub.

Este script:
1. Lê os prompts otimizados de prompts/bug_to_user_story_v2.yml
2. Valida os prompts
3. Faz push PÚBLICO para o LangSmith Hub como {USERNAME_LANGSMITH_HUB}/<chave do YAML>
4. Adiciona metadados (tags, descrição, técnicas utilizadas)

Uso:
    python src/push_prompts.py                          # push público (padrão do desafio)
    python src/push_prompts.py -m "iteração 3: ..."     # descreve o commit no LangSmith
    python src/push_prompts.py --private                # push privado (ver abaixo)

Prompt público exige um handle no LangSmith Hub. Enquanto o workspace não tem
handle, use --private com USERNAME_LANGSMITH_HUB=- ("-" significa "o workspace
atual" no SDK do LangSmith). Depois de criar o handle, ajuste o .env e rode o
script de novo sem --private: o mesmo prompt passa a ser público.
"""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langsmith import Client
from langsmith.utils import LangSmithConflictError, LangSmithUserError, get_host_url
from utils import load_yaml, check_env_vars, print_section_header, validate_prompt_structure

load_dotenv()

PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "bug_to_user_story_v2.yml"
INPUT_VARIABLE = "bug_report"


def build_prompt_template(prompt_data: dict) -> ChatPromptTemplate:
    """Monta o ChatPromptTemplate (system + user) e anexa os metadados ao manifesto."""
    template = ChatPromptTemplate.from_messages(
        [
            ("system", prompt_data["system_prompt"]),
            ("user", prompt_data["user_prompt"]),
        ]
    )
    # Os metadados vão junto no manifesto e aparecem em cada trace da avaliação.
    template.metadata = {
        "version": prompt_data.get("version", ""),
        "techniques_applied": list(prompt_data.get("techniques_applied", [])),
    }
    return template


def build_tags(prompt_data: dict) -> list[str]:
    tags = list(prompt_data.get("tags", [])) + list(prompt_data.get("techniques_applied", []))
    return list(dict.fromkeys(tags))


def build_readme(prompt_name: str, prompt_data: dict) -> str:
    repo_name = prompt_name.split("/")[-1]
    lines = [f"# {repo_name}", "", prompt_data.get("description", "").strip(), ""]

    techniques = prompt_data.get("techniques_applied", [])
    if techniques:
        rationale = prompt_data.get("techniques_rationale", {}) or {}
        lines += ["## Técnicas aplicadas", ""]
        for technique in techniques:
            reason = str(rationale.get(technique, "")).strip()
            lines.append(f"- **{technique}**" + (f": {reason}" if reason else ""))
        lines.append("")

    lines += [f"Entrada: `{{{INPUT_VARIABLE}}}` (relato de bug). Saída: User Story em português."]
    return "\n".join(lines)


def push_prompt_to_langsmith(
    prompt_name: str,
    prompt_data: dict,
    is_public: bool = True,
    commit_description: str | None = None,
) -> bool:
    """
    Faz push do prompt otimizado para o LangSmith Hub.

    Args:
        prompt_name: Nome do prompt ("handle/nome" ou "-/nome" para o workspace atual)
        prompt_data: Dados do prompt
        is_public: Se o prompt deve ficar público (padrão do desafio)
        commit_description: Descrição opcional do commit (ex.: o que mudou na iteração)

    Returns:
        True se sucesso, False caso contrário
    """
    client = Client()

    try:
        url = client.push_prompt(
            prompt_name,
            object=build_prompt_template(prompt_data),
            is_public=is_public,
            description=prompt_data.get("description", "").strip(),
            readme=build_readme(prompt_name, prompt_data),
            tags=build_tags(prompt_data),
            commit_description=commit_description,
        )
    except LangSmithConflictError as e:
        if "nothing to commit" not in str(e).lower():
            print(f"   ❌ Erro ao fazer push de '{prompt_name}': {e}")
            return False
        # O conteúdo é igual ao último commit. A visibilidade, a descrição e as tags já
        # foram atualizadas antes do commit, então não há nada a fazer.
        visibility = "público" if is_public else "privado"
        print(f"   ✓ Conteúdo igual ao último commit; metadados e visibilidade atualizados ({visibility})")
        return True
    except LangSmithUserError as e:
        print(f"   ❌ Erro ao fazer push de '{prompt_name}':\n{e}")
        if "handle" in str(e).lower():
            prompts_page = f"{get_host_url(None, client.api_url)}/prompts"
            print("\n   O workspace ainda não tem handle no LangSmith Hub, e prompt público exige um.")
            print(f"   Crie o handle em {prompts_page} (três pontinhos > Make Public) e ajuste")
            print("   USERNAME_LANGSMITH_HUB no .env. Enquanto isso, publique como privado com")
            print("   USERNAME_LANGSMITH_HUB=- e: python src/push_prompts.py --private")
        return False
    except Exception as e:
        print(f"   ❌ Erro ao fazer push de '{prompt_name}': {e}")
        return False

    visibility = "público" if is_public else "privado"
    print(f"   ✓ Push concluído ({visibility}): {url}")
    return True


def validate_prompt(prompt_data: dict) -> tuple[bool, list]:
    """
    Valida a estrutura do prompt antes do push.

    Além da validação base de utils.py (campos obrigatórios, system_prompt sem TODO,
    mínimo de 2 técnicas), garante que o template tenha exatamente a variável
    {bug_report}, só no user prompt. Chaves literais não escapadas nos exemplos
    viram variáveis extras e quebram a avaliação em tempo de execução.

    Args:
        prompt_data: Dados do prompt

    Returns:
        (is_valid, errors) - Tupla com status e lista de erros
    """
    _, errors = validate_prompt_structure(prompt_data)

    user_prompt = prompt_data.get("user_prompt", "") or ""
    if not user_prompt.strip():
        errors.append("user_prompt está vazio")

    try:
        template = build_prompt_template(prompt_data)
    except Exception as e:
        errors.append(f"Template inválido: {e}")
        return False, errors

    variables = set(template.input_variables)
    if variables != {INPUT_VARIABLE}:
        errors.append(
            f"O template deve ter apenas a variável {{{INPUT_VARIABLE}}}, encontradas: {sorted(variables)}"
        )

    placeholder = f"{{{INPUT_VARIABLE}}}"
    if placeholder in prompt_data.get("system_prompt", ""):
        errors.append(f"{placeholder} deve aparecer só no user_prompt, não no system_prompt")
    if placeholder not in user_prompt:
        errors.append(f"user_prompt deve conter {placeholder}")

    return len(errors) == 0, errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Push dos prompts otimizados para o LangSmith Hub")
    parser.add_argument("--private", action="store_true", help="publica como privado (sem handle no Hub)")
    parser.add_argument("-m", "--message", help="descrição do commit no LangSmith (ex.: o que mudou)")
    return parser.parse_args()


def main():
    """Função principal"""
    args = parse_args()
    print_section_header("PUSH DE PROMPTS OTIMIZADOS PARA O LANGSMITH")

    if not check_env_vars(["LANGSMITH_API_KEY", "USERNAME_LANGSMITH_HUB"]):
        return 1

    username = os.getenv("USERNAME_LANGSMITH_HUB", "").strip()

    prompts = load_yaml(str(PROMPT_FILE))
    if not prompts:
        print(f"❌ Não foi possível carregar prompts de {PROMPT_FILE}")
        return 1

    all_ok = True

    for key, prompt_data in prompts.items():
        prompt_name = f"{username}/{key}"
        print(f"📦 {prompt_name}")

        is_valid, errors = validate_prompt(prompt_data)
        if not is_valid:
            print("   ❌ Prompt inválido:")
            for error in errors:
                print(f"      - {error}")
            all_ok = False
            continue

        techniques = ", ".join(prompt_data.get("techniques_applied", []))
        print(f"   ✓ Estrutura válida (técnicas: {techniques})")

        if not push_prompt_to_langsmith(
            prompt_name,
            prompt_data,
            is_public=not args.private,
            commit_description=args.message,
        ):
            all_ok = False

    if not all_ok:
        print("\n❌ Alguns prompts falharam na validação ou no push. Veja os erros acima.")
        return 1

    print("\n✅ Push concluído! Próximo passo: python src/evaluate.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
