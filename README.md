# Receitas do Modo imersão

As receitas que a comunidade escreve para o Modo imersão do Hefesto (a extensão
`hefesto-mod-imersao`). Uma receita diz o que o jogo faz na cena e como o DualSense responde: a
vibração, os gatilhos, a luz e o som. A extensão acha aqui a receita do jogo aberto, confere a
assinatura do índice e só então a baixa.

## Onde cada receita mora

```
steam/<chave>/<nome>.json      a chave é a do jogo (steam_app_<id>); o nome, minúsculas e hífen
indice.json                    o índice: cada receita com a soma SHA-256 e o tamanho
indice.json.minisig            a assinatura do índice (formato do minisign)
```

A primeira receita é a do Minecraft Dungeons II (`steam/steam_app_1912410/minecraft-dungeons-ii.json`), a
mesma que a extensão traz estudada: o índice assinado a lista quando o CI roda no `main`.

## Mandar uma receita

1. Escreva a receita em JSON, no formato 1 que o README da extensão descreve (o Estúdio saiu da extensão em 16/11/2026).
2. Abra um PR com o arquivo em `steam/<chave>/<nome>.json`, com a `jogo.chave` igual à da pasta.
3. O CI roda o validador da extensão (`ferramentas/validar.py`): o formato, os 64 KB, as
   expressões sem chamada fora da lista (sem `eval` nem `import`), a chave do jogo e, na receita
   que lê a memória, as `builds` declaradas. Todo arquivo que não seja uma receita em `steam/` nem
   um dos arquivos conhecidos do repositório (os de cima, `ferramentas/`, o fluxo do CI e os
   testes), em qualquer pasta, e todo atalho, recusam o PR.
4. Com o PR aceito no `main`, um job à parte refaz o `indice.json` e o assina
   (`ferramentas/indice.py --assinar`), com a extensão baixada num commit fixo do fluxo. O PR nunca
   roda código com o segredo.

A receita que lê a memória chega à extensão com a chave «Memória» desligada. O aviso de anticheat
é um só, o do Hefesto, na chave «Memória neste jogo»: o repositório não guarda lista de anticheat.

## A assinatura

O índice é assinado com Ed25519 sobre o BLAKE2b-512 do arquivo, no formato do minisign, e a chave
pública vem dentro da extensão. Quem quiser conferir com o próprio minisign:

```
minisign -Vm indice.json -P RWRsvpXda7nQaYoylSuh7T/EnLZkT+oVI+Snnok9KNqlRsrhojRS+rOF
```

O comentário de confiança da assinatura leva a data (`indice AAAA-MM-DDTHH:MM:SSZ`): a extensão
recusa o índice sem data ou mais velho que o que já guardou, para a assinatura velha não trazer de
volta a receita que um índice novo retirou. A semente da chave mora só no segredo
`HEFESTO_RECEITAS_SEMENTE` do CI, que só o job de assinar do `main` lê.

## Licença

As receitas (`steam/` e o índice) são de domínio público, pela CC0 1.0
(`LICENSE-RECEITAS`): qualquer um as copia, muda e usa sem pedir. As ferramentas (`ferramentas/`
e o CI) são GPL-3.0-or-later (`LICENSE`).
