#!/usr/bin/env python3
"""O validador do repositório: cada receita passa pelo validador da extensão antes de entrar.

Roda no CI de cada PR, com a extensão ``hefesto-mod-imersao`` ao lado (``--extensao``). Recusa todo
arquivo que não seja receita em ``steam/<chave>/<nome>.json`` nem um dos arquivos conhecidos do
repositório (:data:`CONHECIDOS`), em qualquer profundidade, e o atalho (link simbólico) em qualquer
lugar; recusa a receita que o formato da extensão recusa (campo desconhecido, mais de 64 KB,
expressão com chamada fora da lista, que é onde o ``eval`` e o ``import`` escondidos caem), a
receita de outro jogo que não o da pasta e a que lê a memória sem declarar as ``builds`` para as
quais o endereço vale. O aviso de anticheat não mora aqui: é o do Hefesto, na chave «Memória neste
jogo».
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
CONHECIDOS = frozenset({
    "README.md", "LICENSE", "LICENSE-RECEITAS", "indice.json", "indice.json.minisig", ".gitignore", ".mailmap",
    ".github/workflows/receitas.yml", "ferramentas/indice.py", "ferramentas/validar.py",
    "testes/test_ferramentas.py",
})
PASTA_DA_EXTENSAO = ".extensao"


def carregar_a_extensao(pasta: Path) -> Any:
    """O ``comunidade`` da extensão, com o validador do formato atrás dele."""
    if not (pasta / "comunidade.py").is_file():
        raise SystemExit(f"{pasta} não é a extensão hefesto-mod-imersao")
    sys.path.insert(0, str(pasta))
    import comunidade

    return comunidade


def _do_git(raiz: Path) -> set[str] | None:
    """Os caminhos que o git vê: os rastreados e os novos que o ``.gitignore`` não esconde;
    ``None`` fora de um checkout. O que o git ignora e ninguém rastreia (``__pycache__``, a
    extensão baixada em ``.extensao``) não entra, e o arquivo posto à força no PR é rastreado."""
    achados: set[str] = set()
    try:
        for extra in ([], ["--others", "--exclude-standard"]):
            feito = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", *extra],
                                   capture_output=True, check=True, timeout=30)
            achados |= {p for p in feito.stdout.decode("utf-8", "replace").split("\0") if p}
    except (OSError, subprocess.SubprocessError):
        return None
    return achados


def arquivos_do_repositorio(raiz: Path) -> list[str]:
    """Todo arquivo e atalho do repositório, relativo à raiz. Num checkout do git, o que ele vê;
    fora dele, tudo fora a pasta ``.git``, o ``__pycache__`` e a ``.extensao`` do CI."""
    do_git = _do_git(raiz)
    if do_git is not None:
        return sorted(p for p in do_git if os.path.lexists(raiz / p)
                      and ((raiz / p).is_symlink() or not (raiz / p).is_dir()))
    achados = []
    for caminho in sorted(raiz.rglob("*")):
        relativo = caminho.relative_to(raiz).as_posix()
        partes = relativo.split("/")
        if partes[0] in (".git", PASTA_DA_EXTENSAO) or "__pycache__" in partes:
            continue
        if caminho.is_symlink() or caminho.is_file():
            achados.append(relativo)
    return achados


def receitas(raiz: Path) -> list[Path]:
    return sorted(p for p in (raiz / "steam").rglob("*") if p.is_file()) if (
        raiz / "steam").is_dir() else []


def validar(raiz: Path, extensao: Any) -> list[str]:
    """Os erros do repositório, um por linha; vazio quando tudo entra."""
    from receita.formato import ReceitaRecusada, ler_receita

    erros: list[str] = []
    for relativo in arquivos_do_repositorio(raiz):
        if (raiz / relativo).is_symlink():
            erros.append(f"{relativo}: atalho não entra (só o arquivo de verdade)")
        elif relativo not in CONHECIDOS and not relativo.startswith("steam/"):
            erros.append(f"{relativo}: fora do lugar (as receitas moram em steam/<chave>/)")
    for arquivo in receitas(raiz):
        relativo = arquivo.relative_to(raiz).as_posix()
        if arquivo.is_symlink():
            continue
        achado = extensao.CAMINHO_DA_RECEITA.fullmatch(relativo)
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
