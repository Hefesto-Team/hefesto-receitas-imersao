# Receitas do Modo imersão

As receitas que a comunidade escreve para o Modo imersão do Hefesto (a extensão
`hefesto-mod-imersao`). Uma receita diz o que o jogo faz na cena e como o DualSense responde: a
vibração, os gatilhos, a luz e o som. A extensão acha aqui a receita do jogo aberto, confere a
assinatura do índice e só então a baixa.

## Onde cada receita mora

```
steam/<chave>/<nome>.json      a chave é a do jogo (steam_app_<id>); o nome, minúsculas e hífen
anticheat.json                 os jogos com anticheat (chave, nome e a fonte da informação)
indice.json                    o índice: cada receita com a soma SHA-256 e o tamanho
indice.json.minisig            a assinatura do índice (formato do minisign)
```

## Mandar uma receita

1. Escreva a receita no Estúdio da extensão (os blocos, o grafo ou o texto) e exporte o JSON.
2. Abra um PR com o arquivo em `steam/<chave>/<nome>.json`, com a `jogo.chave` igual à da pasta.
3. O CI roda o validador da extensão (`ferramentas/validar.py`): o formato, os 64 KB, as
   expressões sem chamada fora da lista (sem `eval` nem `import`), a chave do jogo e, na receita
   que lê a memória, as `builds` declaradas.
4. Com o PR aceito, o CI refaz o `indice.json` e o assina (`ferramentas/indice.py --assinar`).

A receita que lê a memória chega à extensão com a chave «Memória» desligada; no jogo do
`anticheat.json`, ligá-la passa por um aviso.

## A assinatura

O índice é assinado com Ed25519 sobre o BLAKE2b-512 do arquivo, no formato do minisign, e a chave
pública vem dentro da extensão. Quem quiser conferir com o próprio minisign:

```
minisign -Vm indice.json -P RWRsvpXda7nQaYoylSuh7T/EnLZkT+oVI+Snnok9KNqlRsrhojRS+rOF
```

A semente da chave mora só no segredo `HEFESTO_RECEITAS_SEMENTE` do CI.

## Licença

As receitas (`steam/`, `anticheat.json` e o índice) são de domínio público, pela CC0 1.0
(`LICENSE-RECEITAS`): qualquer um as copia, muda e usa sem pedir. As ferramentas (`ferramentas/`
e o CI) são GPL-3.0-or-later (`LICENSE`).
