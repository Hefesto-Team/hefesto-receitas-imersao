#!/usr/bin/env python3
"""O ``indice.json`` e a assinatura dele, no fecho de cada PR aceito.

``--assinar`` monta o índice (cada receita com a chave, o caminho, o tamanho, a soma SHA-256 e se lê
a memória) e o assina com a semente de ``HEFESTO_RECEITAS_SEMENTE`` (64 hex da semente e 16 hex da
identidade da chave), no formato do minisign, com a data da assinatura no comentário de confiança
(a extensão recusa o índice sem ela ou mais velho que o guardado). ``--conferir`` refaz o índice e confere que o publicado é ele, assinado pela chave
pública que vem na extensão.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from validar import RAIZ, carregar_a_extensao, receitas, validar


def montar(raiz: Path, extensao: Any) -> bytes:
    """O índice em bytes, em ordem de caminho."""
    from receita.formato import ler_receita

    itens = []
    for arquivo in receitas(raiz):
        relativo = arquivo.relative_to(raiz).as_posix()
        achado = extensao.CAMINHO_DA_RECEITA.fullmatch(relativo)
        bruto = arquivo.read_bytes()
        jogo = ler_receita(bruto).dados.get("jogo", {})
        itens.append({"chave": achado.group(1), "arquivo": relativo, "tamanho": len(bruto),
                      "sha256": hashlib.sha256(bruto).hexdigest(),
                      "memoria": jogo.get("leitura_de_memoria") == "pede"})  # (noqa-acento)
    return (json.dumps({"formato": 1, "receitas": itens}, ensure_ascii=False, indent=2)
            + "\n").encode("utf-8")


def _ja_assinado(raiz: Path, indice: bytes, extensao: Any) -> bool:
    try:
        publicado = (raiz / "indice.json").read_bytes()
        extensao.ler_o_indice(publicado, (raiz / "indice.json.minisig").read_bytes(),
                              extensao.CHAVE_PUBLICA)
    except (OSError, ValueError):
        return False
    return publicado == indice


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--extensao", type=Path, required=True)
    argumentos.add_argument("--raiz", type=Path, default=RAIZ)
    modo = argumentos.add_mutually_exclusive_group(required=True)
    modo.add_argument("--assinar", action="store_true")
    modo.add_argument("--conferir", action="store_true")
    lidos = argumentos.parse_args()
    extensao = carregar_a_extensao(lidos.extensao.resolve())
    if erros := validar(lidos.raiz, extensao):
        print("\n".join(erros))
        return 1
    indice = montar(lidos.raiz, extensao)
    if lidos.assinar:
        if _ja_assinado(lidos.raiz, indice, extensao):
            print("o índice assinado já é o das receitas de agora")
            return 0
        segredo = bytes.fromhex(os.environ["HEFESTO_RECEITAS_SEMENTE"].strip())
        semente, ident = segredo[:32], segredo[32:40]
        if extensao.chave_publica_minisign(semente, ident) != extensao.CHAVE_PUBLICA:
            print("a semente não é a da chave pública que vem na extensão")
            return 1
        quando = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        minisig = extensao.assinar_minisign(semente, ident, indice, f"indice {quando}")
        (lidos.raiz / "indice.json").write_bytes(indice)
        (lidos.raiz / "indice.json.minisig").write_text(minisig, encoding="utf-8")
        print(f"assinado: {len(json.loads(indice)['receitas'])} receita(s)")
        return 0
    publicado = (lidos.raiz / "indice.json").read_bytes()
    try:
        extensao.ler_o_indice(publicado, (lidos.raiz / "indice.json.minisig").read_bytes(),
                              extensao.CHAVE_PUBLICA)
    except ValueError as exc:
        print(f"a assinatura do índice publicado não fecha: {exc}")
        return 1
    if publicado != indice:
        print("o indice.json publicado não é o das receitas de agora")
        return 1
    print("o índice publicado fecha com as receitas e com a chave da extensão")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
