#!/usr/bin/env python3
"""O validador do repositório: cada receita passa pelo validador da extensão antes de entrar.

Roda no CI de cada PR, com a extensão ``hefesto-mod-imersao`` ao lado (``--extensao``). Recusa o
arquivo fora de ``steam/<chave>/<nome>.json``, a receita que o formato da extensão recusa (campo
desconhecido, mais de 64 KB, expressão com chamada fora da lista, que é onde o ``eval`` e o
``import`` escondidos caem), a receita de outro jogo que não o da pasta e a que lê a memória sem
declarar as ``builds`` para as quais o endereço vale. Confere também o ``anticheat.json``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
SOLTOS = {"README.md", "LICENSE", "LICENSE-RECEITAS", "anticheat.json", "indice.json",
          "indice.json.minisig", ".gitignore"}
PASTAS_DA_CASA = {"ferramentas", ".github", ".git"}
CHAVE = re.compile(r"^steam_app_[0-9]{1,12}$")


def carregar_a_extensao(pasta: Path) -> Any:
    """O ``comunidade`` da extensão, com o validador do formato atrás dele."""
    if not (pasta / "comunidade.py").is_file():
        raise SystemExit(f"{pasta} não é a extensão hefesto-mod-imersao")
    sys.path.insert(0, str(pasta))
    import comunidade

    return comunidade


def ler_o_anticheat(raiz: Path) -> tuple[set[str], list[str]]:
    """As chaves dos jogos com anticheat e os erros do arquivo."""
    try:
        dados = json.loads((raiz / "anticheat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return set(), [f"anticheat.json: não se lê ({exc})"]
    jogos = dados.get("jogos") if isinstance(dados, dict) and dados.get("formato") == 1 else None
    if not isinstance(jogos, list):
        return set(), ["anticheat.json: falta «formato» 1 e a lista «jogos»"]
    chaves: set[str] = set()
    erros: list[str] = []
    for i, jogo in enumerate(jogos):
        if (not isinstance(jogo, dict) or set(jogo) != {"chave", "nome", "fonte"}
                or not CHAVE.match(str(jogo.get("chave")))):
            erros.append(f"anticheat.json: o jogo {i} pede «chave», «nome» e «fonte»")
            continue
        chaves.add(jogo["chave"])
    return chaves, erros


def receitas(raiz: Path) -> list[Path]:
    return sorted(p for p in (raiz / "steam").rglob("*") if p.is_file()) if (
        raiz / "steam").is_dir() else []


def validar(raiz: Path, extensao: Any) -> list[str]:
    """Os erros do repositório, um por linha; vazio quando tudo entra."""
    from receita.formato import ReceitaRecusada, ler_receita

    erros: list[str] = []
    for item in sorted(raiz.iterdir()):
        if item.name not in SOLTOS | PASTAS_DA_CASA | {"steam"}:
            erros.append(f"{item.name}: fora do lugar (as receitas moram em steam/<chave>/)")
    _, do_anticheat = ler_o_anticheat(raiz)
    erros += do_anticheat
    for arquivo in receitas(raiz):
        relativo = arquivo.relative_to(raiz).as_posix()
        achado = extensao.CAMINHO_DA_RECEITA.match(relativo)
        if not achado:
            erros.append(f"{relativo}: fora de steam/<chave>/<nome>.json (nome em minúsculas e hífen)")
            continue
        bruto = arquivo.read_bytes()
        try:
            receita = ler_receita(bruto)
        except ReceitaRecusada as exc:
            erros += [f"{relativo}:{linha}: {frase}" for linha, frase in exc.erros]
            continue
        jogo = receita.dados.get("jogo", {})
        if jogo.get("chave") != achado.group(1):
            erros.append(f"{relativo}: a jogo.chave tem de ser {achado.group(1)}, a da pasta")
        if (jogo.get("leitura_de_memoria") == "pede"  # (noqa-acento)
                and not jogo.get("builds", {}).get("steam_buildid")):
            erros.append(f"{relativo}: a receita que lê a memória declara as builds em que vale")
    return erros


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--extensao", type=Path, required=True)
    argumentos.add_argument("--raiz", type=Path, default=RAIZ)
    lidos = argumentos.parse_args()
    erros = validar(lidos.raiz, carregar_a_extensao(lidos.extensao.resolve()))
    for erro in erros:
        print(erro)
    print(f"{len(receitas(lidos.raiz))} receita(s), {len(erros)} erro(s)")
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
