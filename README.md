# Streaming Deck

**Transforme um celular Android antigo em um painel de atalhos (estilo Stream Deck) para o seu PC com Windows, sem fio pelo Wi-Fi de casa (ou pelo cabo USB, se preferir).**

Toque num botão no celular e o programa abre no notebook, com cerca de 4 ms entre o toque e o PC. Não precisa de conta, app da loja nem internet: basta o celular e o PC estarem na mesma rede.

![Painel no celular](docs/painel.jpg)

> 🇺🇸 *English summary at the end.*

---

## Recursos

- **Ícones reais dos programas**, extraídos do Windows em alta resolução.
- **Editor visual no PC**: adicione programas instalados, arquivos, pastas ou sites com poucos cliques, arraste para reorganizar e mude cores e temas. O celular atualiza sozinho.
- **Várias páginas** com troca por deslize e grade configurável (colunas × linhas).
- **App em tela cheia no celular**: instalado como aplicativo (PWA), na horizontal e sem barra do navegador.
- **Sem fio**: celular e PC conversam pela rede Wi-Fi de casa. O pareamento é feito uma vez, com um PIN de 6 dígitos (ou QR code) mostrado no editor.
- **Resposta rápida**: conexão permanente (WebSocket), com cerca de 4 ms por toque.
- **Leve no PC**: parado, o servidor usa ~25 MB de RAM. Os controles de sistema e o indicador na tela só são carregados no primeiro uso e descarregados depois de 5 min sem uso.
- **Cabo USB opcional**: ative no editor para o painel abrir sozinho ao plugar o cabo (`adb reverse`).
- **Se o programa já estiver aberto**, o botão só traz a janela para a frente, em vez de abrir outra cópia.
- **Página "Controles" pronta**: anterior, play/pausar, próximo, volume −/+, brilho −/+ e microfone (liga/muta). Cada botão mostra o nível atual (volume %, brilho %, microfone ligado ou mudo), e o PC exibe o indicador na tela: o nativo do Windows para volume e um no estilo Windows 11 para brilho e microfone. Os botões de mídia funcionam com YouTube, Spotify e outros players.
- **YouTube com mini player no deck**: o botão abre o YouTube numa janela própria no PC e o vídeo aparece numa telinha no celular, com anterior, play/pausar, próximo, volume, barra de progresso e toque duplo para voltar ou avançar 10 s. Para continuar assistindo só no deck, minimize a janela no PC ou toque em "Esconder no PC"; o áudio continua no PC. Requer Brave, Chrome ou Edge instalado.
- **Protegido na rede**: só celulares pareados com o PIN acessam o painel, e o editor só abre no próprio PC.
- **Sem dependências Python**: usa apenas a biblioteca padrão.

![Editor no PC](docs/editor.jpg)

## Desempenho medido

Medições num Samsung Galaxy A03s (Android 13, aparelho de entrada):

| Medida | Wi-Fi 2,4 GHz | Cabo USB |
|---|---|---|
| Toque → comando chega ao PC (mediana) | **3,7 ms** | **3,7 ms** |
| Toque → comando chega ao PC (95% dos toques) | 18,8 ms | 8,8 ms |
| Painel desenhado, com o app já em segundo plano | ~0,3 s | ~0,2 s |

No Wi-Fi de 5 GHz os picos costumam ser menores.

O tempo para o programa abrir no PC depende do próprio programa. Um Photoshop, por exemplo, leva os segundos dele para iniciar.

## Requisitos

- **PC:** Windows 10 ou 11, com [Python 3.10+](https://www.python.org/downloads/). Na instalação do Python, marque **"Add Python to PATH"**.
- **Celular:** Android 7 ou mais novo, com o Google Chrome.
- **Mesma rede Wi-Fi** para o celular e o PC (o PC pode estar no cabo de rede do mesmo roteador).
- *(Opcional)* **cabo USB de dados**, só se for usar o modo com cabo.

## Instalação

### 1. No PC

1. Baixe este repositório: botão verde **Code → Download ZIP**. Extraia onde quiser, por exemplo em `Documentos\STREAMING DECK`.
2. Rode **`INSTALAR.bat`**. Ele baixa o ADB oficial do Google e cria um atalho na Área de Trabalho.
3. Rode **`INICIAR.bat`**. O editor abre em `http://localhost:8765/editor`.

Na primeira execução, a página 1 é preenchida com programas que você já tem instalados (navegador, Adobe, DaVinci, VS Code etc.).

### 2. Liberar no firewall (uma vez)

1. No Windows, deixe a rede da sua casa como **Privada**: **Configurações → Rede e Internet →** sua rede **→ Perfil de rede: Privada**.
2. Rode **`tools\liberar_wifi.bat`** e aceite o pedido de administrador. Ele libera a porta 8765 só em redes privadas.

### 3. No celular

1. Conecte o celular no mesmo Wi-Fi do PC.
2. No Chrome, abra `chrome://flags`, procure **"Insecure origins treated as secure"**, escreva o endereço mostrado no editor (ex.: `http://192.168.1.10:8765`), mude para **Enabled** e toque em **Relaunch**. Sem isso o Chrome não deixa instalar o app numa rede local.
3. Abra o endereço no Chrome (ou leia o QR code do editor) e digite o **PIN** do painel **"Conexão Wi-Fi"** do editor.
4. Toque em **⋮ → Instalar app** e confirme. Abra sempre pelo ícone **Streaming Deck**: ele entra em tela cheia, na horizontal.

**Dica:** reserve um IP fixo para o PC nas configurações do roteador (DHCP reservado). Se o IP do PC mudar, o app instalado deixa de achar o PC.

<details>
<summary>Modo com cabo USB (opcional)</summary>

1. **Configurações → Sobre o telefone → Informações do software.** Toque **7 vezes** em **Número de compilação** para liberar as Opções do desenvolvedor.
2. **Configurações → Opções do desenvolvedor →** ative **Depuração USB**.
3. No editor, marque **"Usar também o cabo USB"** e conecte o cabo. No aviso **"Permitir depuração USB?"**, marque **"Sempre permitir deste computador"** e toque em **Permitir**.
4. O painel abre sozinho em `http://localhost:8765`. Instale pelo **⋮ → Instalar app**.

</details>

### 4. (Opcional) Iniciar junto com o Windows

Rode **`LIGAR INICIO AUTOMATICO.bat`**. O servidor passa a iniciar escondido sempre que o Windows ligar. Para desfazer, use `DESLIGAR INICIO AUTOMATICO.bat`.

## Uso

- **Editar botões:** abra `http://localhost:8765/editor` no PC. Clique num espaço **+** para adicionar e num botão para editar, testar, trocar o ícone ou remover. Tudo é salvo sozinho.
- **Tipos de atalho:**
  - programa instalado, com busca por nome;
  - qualquer arquivo, `.exe`, `.bat` ou pasta, com argumentos opcionais;
  - site (abre no navegador padrão);
  - controles do sistema e YouTube com mini player (aba **Controles** do editor).
- **YouTube:** na primeira vez, a janela do YouTube abre num perfil separado do navegador. Se quiser suas inscrições e recomendações, faça login nela uma vez.
- **No celular:** deslize para os lados para trocar de página. O pontinho verde no canto indica a conexão com o PC.

## Scripts incluídos

| Arquivo | O que faz |
|---|---|
| `INSTALAR.bat` | Baixa o ADB e cria o atalho na Área de Trabalho |
| `INICIAR.bat` | Liga o servidor e abre o editor |
| `PARAR.bat` | Desliga o servidor |
| `LIGAR/DESLIGAR INICIO AUTOMATICO.bat` | Inicia (ou não) o servidor junto com o Windows |
| `tools\liberar_wifi.bat` | Libera a porta 8765 no firewall para redes privadas |
| `tools\diag.bat` | Diagnóstico do celular e da conexão (`logs\diag.txt`) |
| `tools\otimizar_celular.bat` | Otimização **segura e reversível** do celular (detalhes abaixo) |
| `tools\reverter_otimizacao.bat` | Desfaz a otimização |
| `tools\tela.bat` | Salva um print da tela do celular em `logs\tela.png` |

O `otimizar_celular.bat`:
- limpa o cache dos apps;
- acelera as animações;
- mantém o Chrome fora da economia de bateria, para o painel não ser encerrado;
- compila os apps.

Ele **não apaga** fotos, vídeos nem arquivos pessoais.

## Solução de problemas

| Sintoma | Causa provável |
|---|---|
| Página não abre no celular | Celular em outra rede (ex.: rede de visitantes), rede do PC como **Pública** ou `liberar_wifi.bat` não executado |
| Celular pede o PIN de novo | Os dados do Chrome foram apagados, ou um novo PIN foi gerado no editor |
| Sem "Instalar app" / sem tela cheia | Falta o passo do `chrome://flags`, ou o app foi aberto pelo Chrome em vez do ícone |
| Parou de conectar de repente | O IP do PC mudou: reserve um IP fixo no roteador |
| (Cabo) "Nenhum celular conectado" | Cabo só de carga, ou Depuração USB desligada |
| Ponto vermelho no canto do painel | Servidor desligado no PC: rode `INICIAR.bat` |
| Algum programa não abre | Veja `logs\server.log` |

## Como funciona

```
Celular (app PWA no Chrome)  ──WebSocket──►  Wi-Fi (ou cabo USB via adb reverse)  ──►  servidor Python no PC (porta 8765)  ──►  Windows abre o programa
```

- `server/server.py`: servidor HTTP + WebSocket (biblioteca padrão do Python). Faz o pareamento por PIN, executa os atalhos e, no modo cabo, monitora o celular via `adb track-devices`.
- `server/icon.ps1`: extrai o ícone do programa pela API de imagens do Shell do Windows.
- `server/apps.ps1`: lista os programas do Menu Iniciar, incluindo apps da Microsoft Store.
- `server/sistema.ps1`: controle de volume, microfone (Core Audio) e brilho (WMI), mantido aberto para responder em milissegundos.
- **YouTube:** o servidor controla uma janela do navegador pelo Chrome DevTools Protocol (porta local 9229) e envia cerca de 12 quadros por segundo do vídeo para o celular. Quando você "minimiza", a janela é movida para fora da tela, e assim o vídeo continua sendo desenhado.
- `web/`: telas do celular (`deck.*`) e do editor (`editor.*`), além do service worker que deixa o app abrir na hora.
- `config/`: seus botões e cores (`deck.json`) e os ícones extraídos. Essa pasta é criada na sua máquina e não vai para o repositório.

## Segurança

- **Pareamento por PIN:** sem o PIN, o celular só vê a tela de pareamento. Depois de 5 PINs errados, as tentativas ficam bloqueadas por 2 minutos. Ao parear, o celular recebe uma chave longa guardada em cookie `HttpOnly`. No editor, **"Gerar novo PIN"** desconecta todos os celulares.
- **Editor só no PC:** o editor e as configurações respondem apenas a `localhost`. O celular só consegue tocar nos botões.
- **Proteções extras:** o servidor confere os cabeçalhos `Host` e `Origin` (contra ataques de DNS rebinding e sites maliciosos) e só aceita endereços de rede privada.
- **Firewall:** a porta fica liberada apenas em redes **Privadas**. Em Wi-Fi público ela continua fechada.
- **Sem criptografia na rede local:** a conexão é HTTP. Use em redes de confiança, como a de casa.
- **Depuração USB (modo cabo):** com ela ativa, o PC autorizado tem acesso amplo ao celular. Autorize apenas computadores seus.

## Licença

[MIT](LICENSE). Use, modifique e compartilhe à vontade.

---

## English summary

**Streaming Deck** turns an old Android phone into a Stream Deck–style shortcut panel for Windows, wirelessly over your home Wi-Fi (USB cable optional).

- **Fast:** ~4 ms median from tap to PC, over Wi-Fi.
- **Secure pairing:** 6-digit PIN or QR code; the editor is PC-only.
- **Real icons:** extracted from Windows.
- **Visual editor:** runs in your PC browser.
- **Full-screen app:** installed on the phone as a PWA.
- **Lightweight:** no Python dependencies, ~25 MB RAM when idle.

**Setup:**
1. Install Python 3.10+ on Windows.
2. Run `INSTALAR.bat`, then `INICIAR.bat`.
3. Set your home network to Private and run `tools\liberar_wifi.bat` (firewall).
4. On the phone, add the PC address to `chrome://flags` → "Insecure origins treated as secure", open it, enter the PIN and install the app from Chrome's menu.

The editor runs at `http://localhost:8765/editor`.
