"""
Testes automatizados para validação de prompts.
"""
import re
import sys
from pathlib import Path

import pytest
import yaml

# Adicionar src ao path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from utils import validate_prompt_structure
from push_prompts import validate_prompt

PROMPT_V2_PATH = Path(__file__).parent.parent / "prompts" / "bug_to_user_story_v2.yml"
PROMPT_KEY = "bug_to_user_story_v2"
EXAMPLE_BLOCK = re.compile(r"<exemplo_(\d+)[^>]*>(.*?)</exemplo_\1>", re.DOTALL)


def load_prompts(file_path: str):
    """Carrega prompts do arquivo YAML."""
    with open(file_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


@pytest.fixture(scope="module")
def prompt() -> dict:
    prompts = load_prompts(PROMPT_V2_PATH)
    assert PROMPT_KEY in prompts, f"Chave '{PROMPT_KEY}' não encontrada em {PROMPT_V2_PATH.name}"
    return prompts[PROMPT_KEY]


def _all_text(value) -> str:
    """Junta todos os textos do prompt (inclusive metadados aninhados)."""
    if isinstance(value, dict):
        return "\n".join(_all_text(v) for v in value.values())
    if isinstance(value, list):
        return "\n".join(_all_text(v) for v in value)
    return str(value)


class TestPrompts:
    def test_prompt_has_system_prompt(self, prompt):
        """Verifica se o campo 'system_prompt' existe e não está vazio."""
        assert str(prompt.get("system_prompt") or "").strip(), "'system_prompt' ausente ou vazio"

    def test_prompt_has_role_definition(self, prompt):
        """Verifica se o prompt define uma persona (ex: "Você é um Product Manager")."""
        system_prompt = prompt["system_prompt"].lower()

        assert re.search(r"você é (um|uma) [^.\n]*(product manager|analista|product owner)", system_prompt), (
            "O system_prompt não define uma persona (esperado algo como 'Você é um Product Manager...')"
        )

    def test_prompt_mentions_format(self, prompt):
        """Verifica se o prompt exige formato Markdown ou User Story padrão."""
        system_prompt = prompt["system_prompt"].lower()

        requires_markdown = "markdown" in system_prompt
        requires_user_story = all(part in system_prompt for part in ("como um", "eu quero", "para que"))

        assert requires_markdown or requires_user_story, (
            "O prompt não exige Markdown nem o formato padrão de User Story (Como um / eu quero / para que)"
        )

    def test_prompt_has_few_shot_examples(self, prompt):
        """Verifica se o prompt contém exemplos de entrada/saída (técnica Few-shot)."""
        examples = EXAMPLE_BLOCK.findall(prompt["system_prompt"])
        complete = [
            body for _, body in examples
            if "Relato de bug:" in body and "Resposta esperada:" in body.split("Relato de bug:", 1)[1]
        ]

        assert len(complete) >= 2, (
            f"Esperados ao menos 2 exemplos com entrada (Relato de bug) e saída (Resposta esperada), "
            f"encontrados: {len(complete)}"
        )

    def test_prompt_no_todos(self, prompt):
        """Garante que você não esqueceu nenhum `[TODO]` no texto."""
        assert "TODO" not in _all_text(prompt), "O prompt ainda contém TODO"

    def test_minimum_techniques(self, prompt):
        """Verifica (através dos metadados do yaml) se pelo menos 2 técnicas foram listadas."""
        techniques = [t for t in prompt.get("techniques_applied") or [] if str(t).strip()]

        assert len(techniques) >= 2, f"Mínimo de 2 técnicas em 'techniques_applied', encontradas: {techniques}"

    def test_prompt_structure_is_valid(self, prompt):
        """Extra: validação central de utils.py (campos obrigatórios, sem TODO, técnicas)."""
        is_valid, errors = validate_prompt_structure(prompt)
        assert is_valid, f"Estrutura inválida: {errors}"

    def test_template_only_uses_bug_report_in_user_prompt(self, prompt):
        """Extra: mesma validação do push (só {bug_report}, e só no user prompt)."""
        is_valid, errors = validate_prompt(prompt)
        assert is_valid, f"Template inválido: {errors}"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
