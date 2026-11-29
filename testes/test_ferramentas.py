"""As ferramentas do repositório das receitas: o validador recusa o que não é receita nem
arquivo conhecido, o índice não carrega campo que a extensão não lê, e o CI assina só com código
fixado. Roda com ``python3 -m unittest discover -s testes`` e ``EXTENSAO`` apontando a extensão."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "ferramentas"))

import indice
import validar

RECEITA = {"formato": 1, "motor": ">=1,<2", "jogo": {"chave": "steam_app_1"}}
BAIXADA = r"repository: Hefesto-Team/hefesto-mod-imersao\n((?:\s+[a-z-]+: .*\n)+)"
FLUXO = (RAIZ / ".github" / "workflows" / "receitas.yml").read_text(encoding="utf-8")


def _pasta_da_extensao() -> Path:
    pasta = Path(os.environ.get("EXTENSAO") or RAIZ.parent / "hefesto-mod-imersao")
    if not (pasta / "comunidade.py").is_file():
        raise unittest.SkipTest("sem a extensão: aponte EXTENSAO")
    return pasta.resolve()


def _extensao() -> Any:
    return validar.carregar_a_extensao(_pasta_da_extensao())


def _repositorio(pasta: Path) -> Path:
    """Um repositório de mentira só com o que entra: soltos, ferramentas, fluxo e uma receita."""
    for conhecido in validar.CONHECIDOS:
        destino = pasta / conhecido
        destino.parent.mkdir(parents=True, exist_ok=True)
        origem = RAIZ / conhecido
        if origem.is_file():
            shutil.copy(origem, destino)
        else:
            destino.write_text("", encoding="utf-8")
    receita = pasta / "steam" / "steam_app_1" / "primeira.json"
    receita.parent.mkdir(parents=True)
    receita.write_text(json.dumps(RECEITA), encoding="utf-8")
    return pasta


class OValidadorRecusaOQueNaoEReceita(unittest.TestCase):
    def setUp(self) -> None:
        self.extensao = _extensao()
        self._pasta = tempfile.TemporaryDirectory(prefix="hv-i29-")
        self.addCleanup(self._pasta.cleanup)
        self.raiz = _repositorio(Path(self._pasta.name))

    def erros(self) -> list[str]:
        return validar.validar(self.raiz, self.extensao)

    def test_o_repositorio_so_com_o_que_entra_passa(self) -> None:
        self.assertEqual(self.erros(), [])

    def test_o_arquivo_novo_em_qualquer_pasta_fora_de_steam_recusa(self) -> None:
        for novo in ("ferramentas/extra.py", ".github/workflows/outro.yml", "testes/outro.py",
                     "ferramentas/fundo/oculto.py", "solto.json", ".github/actions/x/action.yml"):
            with self.subTest(novo=novo):
                arquivo = self.raiz / novo
                arquivo.parent.mkdir(parents=True, exist_ok=True)
                arquivo.write_text("x", encoding="utf-8")
                self.assertTrue(any(e.startswith(f"{novo}: fora do lugar") for e in self.erros()),
                                self.erros())
                arquivo.unlink()

    def test_o_que_nao_e_receita_dentro_de_steam_recusa(self) -> None:
        (self.raiz / "steam" / "steam_app_1" / "ferramenta.py").write_text("x", encoding="utf-8")
        self.assertTrue(any("ferramenta.py" in e for e in self.erros()), self.erros())

    def test_o_atalho_recusa_em_qualquer_lugar(self) -> None:
        (self.raiz / "ferramentas" / "atalho.py").symlink_to(self.raiz / "README.md")
        self.assertTrue(any(e.startswith("ferramentas/atalho.py: atalho") for e in self.erros()),
                        self.erros())

    def test_o_atalho_para_uma_pasta_recusa_dentro_e_fora_do_git(self) -> None:
        fora = Path(self._pasta.name + "-fora")
        (fora / "sub").mkdir(parents=True)
        self.addCleanup(shutil.rmtree, fora)
        for atalho in ("steam/steam_app_2", "ferramentas/pasta"):
            (self.raiz / atalho).symlink_to(fora)
        for com_git in (False, True):
            if com_git:
                if shutil.which("git") is None:
                    self.skipTest("sem o git")
                git = ["git", "-C", str(self.raiz)]
                subprocess.run([*git, "init", "-q"], check=True)
                subprocess.run([*git, "add", "-A"], check=True)
            with self.subTest(com_git=com_git):
                erros = self.erros()
                for atalho in ("steam/steam_app_2", "ferramentas/pasta"):
                    self.assertTrue(any(e.startswith(f"{atalho}: atalho") for e in erros), erros)

    def test_o_pycache_que_o_git_nao_rastreia_nao_conta_e_o_rastreado_conta(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("sem o git")
        cache = self.raiz / "ferramentas" / "__pycache__"
        cache.mkdir()
        (cache / "validar.cpython-312.pyc").write_bytes(b"x")
        self.assertEqual(self.erros(), [])
        git = ["git", "-C", str(self.raiz), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "add", "-f", "ferramentas/__pycache__"], check=True)
        self.assertTrue(any("__pycache__" in e and "fora do lugar" in e for e in self.erros()),
                        self.erros())

    def test_a_extensao_baixada_pelo_ci_nao_conta_mas_a_rastreada_conta(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("sem o git")
        baixada = self.raiz / ".extensao" / "comunidade.py"
        baixada.parent.mkdir()
        baixada.write_text("x", encoding="utf-8")
        self.assertEqual(self.erros(), [])
        git = ["git", "-C", str(self.raiz)]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "add", "-f", ".extensao/comunidade.py"], check=True)
        self.assertTrue(any(e.startswith(".extensao/comunidade.py: fora do lugar")
                            for e in self.erros()), self.erros())

    def test_o_anticheat_json_nao_e_mais_arquivo_conhecido(self) -> None:
        (self.raiz / "anticheat.json").write_text('{"formato": 1, "jogos": []}', encoding="utf-8")
        self.assertTrue(any(e.startswith("anticheat.json: fora do lugar") for e in self.erros()))
        self.assertFalse(hasattr(validar, "ler_o_anticheat"))

    def test_a_receita_com_a_chave_de_quebra_de_linha_no_caminho_nao_entra(self) -> None:
        torta = self.raiz / "steam" / "steam_app_1" / "outra.json\n"
        torta.write_text(json.dumps(RECEITA), encoding="utf-8")
        self.assertTrue(any("outra.json" in e for e in self.erros()), self.erros())


class OIndiceSoCarregaOQueAExtensaoLe(unittest.TestCase):
    def test_a_entrada_do_indice_nao_traz_anticheat(self) -> None:
        extensao = _extensao()
        with tempfile.TemporaryDirectory(prefix="hv-i29-") as pasta:
            raiz = _repositorio(Path(pasta))
            itens = json.loads(indice.montar(raiz, extensao))["receitas"]
        self.assertEqual(len(itens), 1)
        self.assertEqual(set(itens[0]), {"chave", "arquivo", "tamanho", "sha256", "memoria"})


PRIMEIRA = RAIZ / "steam" / "steam_app_1912410" / "minecraft-dungeons-ii.json"


class APrimeiraReceitaEntraNoIndiceAssinado(unittest.TestCase):
    def test_o_repositorio_de_agora_passa_no_validador_e_a_primeira_receita_e_do_jogo_da_pasta(
            self) -> None:
        extensao = _extensao()
        self.assertEqual(validar.validar(RAIZ, extensao), [])
        dados = json.loads(PRIMEIRA.read_text(encoding="utf-8"))
        self.assertEqual(dados["jogo"]["chave"], "steam_app_1912410")

    def test_a_primeira_receita_entra_no_indice_e_a_extensao_confere_a_assinatura_e_a_data(
            self) -> None:
        extensao = _extensao()
        semente, ident = bytes(range(32)), b"provas00"
        publica = extensao.chave_publica_minisign(semente, ident)
        anterior = extensao.CHAVE_PUBLICA
        with tempfile.TemporaryDirectory(prefix="hv-i29-") as pasta:
            raiz = _repositorio(Path(pasta))
            destino = raiz / "steam" / "steam_app_1912410" / PRIMEIRA.name
            destino.parent.mkdir(parents=True)
            shutil.copy(PRIMEIRA, destino)
            argv = ["indice.py", "--extensao", str(_pasta_da_extensao()), "--raiz", str(raiz)]
            ambiente = {"HEFESTO_RECEITAS_SEMENTE": (semente + ident).hex()}
            extensao.CHAVE_PUBLICA = publica
            try:
                with mock.patch.dict(os.environ, ambiente), mock.patch.object(
                        sys, "argv", [*argv, "--assinar"]):
                    self.assertEqual(indice.main(), 0)
                with mock.patch.object(sys, "argv", [*argv, "--conferir"]):
                    self.assertEqual(indice.main(), 0)
                lido = extensao.ler_o_indice((raiz / "indice.json").read_bytes(),
                                             (raiz / "indice.json.minisig").read_bytes(), publica)
            finally:
                extensao.CHAVE_PUBLICA = anterior
        self.assertIn(("steam_app_1912410", "minecraft-dungeons-ii", False),
                      [(e.chave, e.nome, e.memoria) for e in lido])
        self.assertGreaterEqual(lido.data.year, 2026)


def _jobs() -> dict[str, str]:
    partes = re.split(r"^  ([a-z_]+):\n", FLUXO.split("\njobs:\n", 1)[1], flags=re.MULTILINE)
    return {partes[i]: partes[i + 1] for i in range(1, len(partes) - 1, 2)}


class OFluxoAssinaSoComCodigoFixado(unittest.TestCase):
    def test_toda_baixada_da_extensao_leva_o_commit_fixo_e_o_mesmo(self) -> None:
        blocos = re.findall(BAIXADA, FLUXO)
        self.assertEqual(len(blocos), 2)
        refs = [re.search(r"ref: (\S+)", b) for b in blocos]
        for achado in refs:
            self.assertIsNotNone(achado)
            self.assertRegex(achado.group(1), r"[0-9a-f]{40}")  # type: ignore[union-attr]
        self.assertEqual(len({a.group(1) for a in refs}), 1)  # type: ignore[union-attr]
        self.assertNotRegex(FLUXO, r"ref: (main|master|HEAD)")

    def test_o_segredo_e_a_escrita_so_estao_no_job_de_assinar_que_nao_roda_em_pr(self) -> None:
        jobs = _jobs()
        self.assertEqual(set(jobs), {"validar", "assinar"})
        self.assertNotIn("HEFESTO_RECEITAS_SEMENTE", jobs["validar"])
        self.assertNotIn("contents: write", jobs["validar"])
        self.assertIn("HEFESTO_RECEITAS_SEMENTE", jobs["assinar"])
        self.assertIn("contents: write", jobs["assinar"])
        self.assertIn("github.event_name == 'push'", jobs["assinar"])
        self.assertIn("refs/heads/main", jobs["assinar"])
        self.assertNotIn("pull_request", jobs["assinar"])
        topo = FLUXO.split("\njobs:\n", 1)[0]
        self.assertIn("permissions:\n  contents: read", topo)
        self.assertNotIn("secrets.", jobs["validar"])
        self.assertEqual(FLUXO.count("secrets."), 1)

    def test_a_baixada_da_extensao_nao_deixa_a_credencial_no_disco(self) -> None:
        for job, texto in _jobs().items():
            for bloco in re.findall(BAIXADA, texto):
                self.assertIn("persist-credentials: false", bloco, job)


if __name__ == "__main__":
    unittest.main()
