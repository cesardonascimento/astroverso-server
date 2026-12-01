# Proton: caixa de e-mail no domínio principal

A caixa das automações fica num subdomínio (`inbox@server.<domínio>`), e o domínio principal fica livre para uma caixa
de e-mail de verdade: recebe e envia para qualquer pessoa, com os apps de celular e de computador do provedor. Este
passo a passo usa o **Proton** (planos pagos aceitam domínio próprio). Nada disso passa pela máquina: o Proton recebe e
envia, e você lê pelos apps dele.

Nos exemplos, `<domínio>` é o domínio principal. O assistente do Proton mostra os valores certos de cada registro.

## Antes de começar

- **O Email Routing da Cloudflare precisa estar desligado no domínio principal.** Com ele ligado, a Cloudflare trava
  os registros MX e não deixa criar os do Proton. Numa instalação nova do app `mail`, a caixa já fica no subdomínio.
  Se ela ainda estiver no domínio principal, use a ação **Trocar o endereço da caixa** do app `mail`: ela muda a
  caixa para o subdomínio e oferece desligar o Email Routing do domínio principal.
- Um plano pago do Proton com domínio próprio (o Mail Plus aceita 1 domínio; o Unlimited, 3).
- Não mexa nos registros do subdomínio `server` (MX e TXT com `server` no nome) nem no `cf2024-1._domainkey`: são da
  caixa das automações, criados pela Cloudflare (o DKIM `cf2024-1` assina os envios do Astroverso e não conflita com os
  do Proton).

## 1. Adicionar o domínio no Proton

1. Entre em <https://account.proton.me> → **Configurações** → **Nomes de domínio** (*Domain names*) → **Adicionar
   domínio**.
2. Digite `<domínio>` e avance. O assistente mostra, em abas, os registros a criar: verificação, MX, SPF, DKIM e DMARC.
3. Deixe o assistente aberto e crie cada registro na Cloudflare (passo 2), voltando a ele para conferir.

## 2. Criar os registros na Cloudflare

Painel da Cloudflare → o domínio → **DNS** → **Records** → **Add record**. Copie os valores exatos do assistente do
Proton. Nos registros **CNAME**, deixe o **Proxy status** desligado (**DNS only**, nuvem cinza).

| Tipo | Nome | Conteúdo (do assistente) | Observação |
|---|---|---|---|
| TXT | `@` | `protonmail-verification=...` | Prova que o domínio é seu |
| MX | `@` | `mail.protonmail.ch`, prioridade 10 | Recebe os e-mails |
| MX | `@` | `mailsec.protonmail.ch`, prioridade 20 | Servidor reserva |
| TXT | `@` | `v=spf1 include:_spf.protonmail.ch ~all` | Só pode haver um `v=spf1` em `@`: edite o que já existe (o da Cloudflare, `include:_spf.mx.cloudflare.net`, fica depois de desligar o Email Routing) |
| CNAME | `protonmail._domainkey` | o do assistente | DKIM (assinatura dos envios) |
| CNAME | `protonmail2._domainkey` | o do assistente | DKIM |
| CNAME | `protonmail3._domainkey` | o do assistente | DKIM |
| TXT | `_dmarc` | o do assistente (ex.: `v=DMARC1; p=quarantine`) | Se já existir um `_dmarc`, edite |

Em cada aba do assistente, clique em **Verificar** (ou **Próximo**). A Cloudflare publica na hora, mas o Proton pode
levar alguns minutos (às vezes horas) para enxergar.

## 3. Criar os endereços

1. **Configurações** → **Endereços** (ou **Usuários e endereços**, conforme o plano) → **Adicionar endereço**.
2. Escolha o nome (ex.: `voce`) e o domínio `<domínio>`.
3. Se quiser receber em qualquer endereço do domínio (ex.: um diferente para cada cadastro), ligue o **pega-tudo**
   (*catch-all*) nas configurações do domínio, em **Nomes de domínio**.

## 4. Mandar e-mails às automações (opcional)

Para as automações lerem e-mails que chegam no Proton (contas, boletos...), crie no Proton um encaminhamento para a
caixa do subdomínio, só com os e-mails que interessam: veja [encaminhamento.md](encaminhamento.md#proton).

## Conferir

1. No Proton, **Nomes de domínio** mostra o domínio com todos os itens verdes.
2. De outra conta, mande um e-mail para o endereço novo e responda. A resposta não pode cair no spam.
3. Um e-mail do Astroverso (ação **Enviar um e-mail de teste** do app `mail`) continua chegando: ele sai do subdomínio,
   pela Cloudflare.

## Problemas comuns

| Sintoma | O que conferir |
|---|---|
| A Cloudflare não deixa criar ou apagar um MX em `@` ("managed by Email Routing") | O Email Routing ainda está ligado no domínio principal: ação **Trocar o endereço da caixa** do app `mail` ou painel → **Email** → **Email Routing** → **Settings** |
| O Proton não verifica um registro | Copiado com espaço a mais, CNAME com o proxy ligado, ou ainda propagando: espere e verifique de novo |
| Envios do Proton caem no spam | Falta o SPF, um DKIM ou o DMARC; ou há dois `v=spf1` em `@` |
| Os e-mails do Astroverso passaram a cair no spam depois do DMARC | O DMARC do domínio principal vale também para o subdomínio: confira se a ação **Enviar um e-mail de teste** chega e, se não chegar, troque `p=quarantine` por `p=none` enquanto investiga |
