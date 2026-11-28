# Nextcloud: compartilhar uma pasta do Windows

Para uma pasta de outro computador da casa (ex.: os HDs de jogos de um PC com Windows) aparecer no Nextcloud em
`/Discos/<computador>/<nome>`, o Windows precisa compartilhá-la na rede. O Nextcloud só lê: nada é gravado nem apagado
no computador.

## 1. Um usuário só para o Nextcloud

Um usuário local, sem senha da sua conta Microsoft e só com leitura, limita o que o Nextcloud consegue fazer.

1. Abra o **PowerShell como administrador** (botão direito no menu Iniciar → **Terminal (Admin)**).
2. Crie o usuário (troque a senha por uma forte e guarde no seu gerenciador de senhas):

   ```powershell
   $senha = Read-Host -AsSecureString "Senha do usuário nextcloud"
   New-LocalUser -Name "nextcloud" -Password $senha -PasswordNeverExpires -UserMayNotChangePassword -Description "Leitura pelo Nextcloud"
   ```

O usuário não entra no grupo de administradores e não aparece na tela de login como conta de uso diário.

## 2. Compartilhar a pasta, só leitura

1. No Explorador de Arquivos, botão direito na pasta (ou no próprio HD, ex.: `E:\`) → **Propriedades** → aba
   **Compartilhamento** → **Compartilhamento Avançado...**.
2. Marque **Compartilhar esta pasta** e dê um **nome do compartilhamento** sem espaços (ex.: `Jogos`). É esse nome que
   aparece na lista do instalador.
3. **Permissões** → remova **Todos** → **Adicionar...** → `nextcloud` → **OK** → deixe só **Leitura** marcada.
4. **OK** até fechar. Na aba **Segurança** da mesma janela, confira que `nextcloud` (ou o grupo **Usuários**) tem
   **Leitura e execução**; se não tiver, **Editar...** → **Adicionar...** → `nextcloud` → **Leitura e execução**.

Pela linha de comando, o mesmo compartilhamento (troque `E:\Jogos` e `Jogos`):

```powershell
New-SmbShare -Name "Jogos" -Path "E:\Jogos" -ReadAccess "nextcloud"
```

## 3. Rede privada

O Windows só aceita compartilhamento numa rede marcada como **Privada**.

1. **Configurações** → **Rede e Internet** → **Ethernet** (ou **Wi-Fi**) → a rede de casa.
2. Em **Tipo de perfil de rede**, escolha **Rede privada**.

Isso já libera o **Compartilhamento de Arquivos e Impressoras** no firewall para a rede de casa.

## 4. IP fixo

O Nextcloud acessa o computador pelo IP. Reserve o IP dele no roteador (DHCP estático, pelo endereço MAC), para não
mudar depois de um reinício do roteador.

## 5. No Astroverso

`astroverso` → **nextcloud** → **Pastas de outros computadores** → **Adicionar**, com o nome do computador, o IP, o
usuário `nextcloud` e a senha. O instalador entra no computador e lista as pastas compartilhadas para você marcar uma
ou várias; cada uma vira `/Discos/<computador>/<compartilhamento>`, com a leitura testada antes de salvar.

| Mensagem | O que conferir |
|---|---|
| recusou o usuário ou a senha | O usuário `nextcloud` e a senha; a permissão de **Leitura** no compartilhamento |
| não compartilha nenhuma pasta | O compartilhamento (passo 2) |
| não respondeu | O computador ligado, o IP e a rede como **Privada** (passo 3) |

Com o computador desligado, a pasta fica indisponível no Nextcloud até ele voltar; nada é apagado.
