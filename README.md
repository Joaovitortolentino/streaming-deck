# Streaming Deck

**Transforme um celular Android antigo em um painel de atalhos (estilo Stream Deck) para o seu PC com Windows, conectado por cabo USB.**

Toque num botão no celular e o programa abre no notebook, com menos de 10 ms entre o toque e o PC. Não precisa de Wi-Fi, conta, app da loja ou internet depois de instalado.

![Painel no celular](docs/painel.jpg)

> 🇺🇸 *English summary at the end.*

---

## Recursos

- **Ícones reais dos programas**, extraídos do Windows em alta resolução.
- **Editor visual no PC**: adicione programas instalados, arquivos, pastas ou sites com poucos cliques, arraste para reorganizar e mude cores e temas. O celular atualiza sozinho.
- **Várias páginas** com troca por deslize e grade configurável (colunas × linhas).
- **App em tela cheia no celular**: instalado como aplicativo (PWA), na horizontal e sem barra do navegador.
- **Abre sozinho ao plugar o cabo**: o servidor detecta o celular na hora, liga a tela e abre o painel.
- **Resposta rápida**: conexão permanente (WebSocket) através do próprio cabo USB (`adb reverse`).
- **Se o programa já estiver aberto**, o botão só traz a janela para a frente, em vez de abrir outra cópia.
- **Página "Controles" pronta**: anterior, play/pausar, próximo, volume −/+, brilho −/+ e microfone (liga/muta). Cada botão mostra o nível atual (volume %, brilho %, microfone ligado ou mudo), e o PC exibe o indicador na tela: o nativo do Windows para volume e um no estilo Windows 11 para brilho e microfone. Os botões de mídia funcionam com YouTube, Spotify e outros players.
- **YouTube com mini player no deck**: o botão abre o YouTube numa janela própria no PC e o vídeo aparece numa telinha no celular, com anterior, play/pausar, próximo, volume, barra de progresso e toque duplo para voltar ou avançar 10 s. Para continuar assistindo só no deck, minimize a janela no PC ou toque em "Esconder no PC"; o áudio continua no PC. Requer Brave, Chrome ou Edge instalado.
- **Privado por padrão**: o servidor só escuta em `127.0.0.1`. Nada fica exposto na rede.
- **Sem dependências Python**: usa apenas a biblioteca padrão.

![Editor no PC](docs/editor.jpg)

## Desempenho medido

Medições num Samsung Galaxy A03s (Android 13, aparelho de entrada):

| Medida | Resultado |
|---|---|
| Toque no celular → comando chega ao PC (mediana) | **3,7 ms** |
| Toque no celular → comando chega ao PC (95% dos toques) | 8,8 ms |
| Plugar o cabo → painel aberto no celular | ~1,1 s |
| Painel desenhado, com o app já em segundo plano | ~0,2 s |

O tempo para o programa abrir no PC depende do próprio programa. Um Photoshop, por exemplo, leva os segundos dele para iniciar.

## Requisitos

- **PC:** Windows 10 ou 11, com [Python 3.10+](https://www.python.org/downloads/). Na instalação do Python, marque **"Add Python to PATH"**.
- **Celular:** Android 7 ou mais novo, com o Google Chrome.
- **Cabo USB de dados.** Cabo só de carga não funciona.

## Instalação

### 1. No PC

1. Baixe este repositório: botão verde **Code → Download ZIP**. Extraia onde quiser, por exemplo em `Documentos\STREAMING DECK`.
2. Rode **`INSTALAR.bat`**. Ele baixa o ADB oficial do Google e cria um atalho na Área de Trabalho.
3. Rode **`INICIAR.bat`**. O editor abre em `http://localhost:8765/editor`.

Na primeira execução, a página 1 é preenchida com programas que você já tem instalados (navegador, Adobe, DaVinci, VS Code etc.).

### 2. No celular

1. **Configurações → Sobre o telefone → Informações do software.** Toque **7 vezes** em **Número de compilação** para liberar as Opções do desenvolvedor. Em alguns aparelhos o item fica direto em "Sobre o telefone".
2. **Configurações → Opções do desenvolvedor →** ative **Depuração USB**.
3. Conecte o cabo. No aviso **"Permitir depuração USB?"**, marque **"Sempre permitir deste computador"** e toque em **Permitir**.
4. O painel abre sozinho no Chrome. Toque em **⋮ → Instalar app** (ou "Adicionar à tela inicial") e confirme em **Instalar**.

Pronto. Daqui em diante, é só plugar o cabo que o app **Streaming Deck** abre em tela cheia.

### 3. (Opcional) Iniciar junto com o Windows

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
| Editor mostra "Nenhum celular conectado" | Cabo só de carga, ou Depuração USB desligada |
| Editor mostra "Autorize a depuração USB" | Falta aceitar o aviso na tela do celular |
| Painel não abre sozinho | Celular bloqueado: desbloqueie a tela |
| Ponto vermelho no canto do painel | Servidor desligado no PC: rode `INICIAR.bat` |
| Algum programa não abre | Veja `logs\server.log` |

## Como funciona

```
Celular (app PWA no Chrome)  ──WebSocket──►  cabo USB (adb reverse tcp:8765)  ──►  servidor Python no PC  ──►  Windows abre o programa
```

- `server/server.py`: servidor HTTP + WebSocket (biblioteca padrão do Python). Também monitora o celular via `adb track-devices` e executa os atalhos.
- `server/icon.ps1`: extrai o ícone do programa pela API de imagens do Shell do Windows.
- `server/apps.ps1`: lista os programas do Menu Iniciar, incluindo apps da Microsoft Store.
- `server/sistema.ps1`: controle de volume, microfone (Core Audio) e brilho (WMI), mantido aberto para responder em milissegundos.
- **YouTube:** o servidor controla uma janela do navegador pelo Chrome DevTools Protocol (porta local 9229) e envia cerca de 12 quadros por segundo do vídeo para o celular. Quando você "minimiza", a janela é movida para fora da tela, e assim o vídeo continua sendo desenhado.
- `web/`: telas do celular (`deck.*`) e do editor (`editor.*`), além do service worker que deixa o app abrir na hora.
- `config/`: seus botões e cores (`deck.json`) e os ícones extraídos. Essa pasta é criada na sua máquina e não vai para o repositório.

## Segurança

- **Acesso local apenas:** o servidor aceita conexões só de `127.0.0.1`/`localhost` e confere o cabeçalho `Host`.
- **Acesso do celular:** o celular só alcança o PC pelo túnel do cabo USB.
- **Depuração USB:** com ela ativa, o PC autorizado tem acesso amplo ao celular. Autorize apenas computadores seus.

## Licença

[MIT](LICENSE). Use, modifique e compartilhe à vontade.

---

## English summary

**Streaming Deck** turns an old Android phone into a Stream Deck–style shortcut panel for Windows, over a USB cable.

- **Fast:** under 10 ms from tap to PC.
- **Real icons:** extracted from Windows.
- **Visual editor:** runs in your PC browser.
- **Full-screen app:** installed on the phone as a PWA.
- **Auto-open on plug-in:** connect the cable and the panel opens.
- **Lightweight:** no Python dependencies.

**Setup:**
1. Install Python 3.10+ on Windows.
2. Run `INSTALAR.bat`, then `INICIAR.bat`.
3. On the phone, enable USB debugging and accept the prompt.
4. Install the page as an app from Chrome's menu.

The editor runs at `http://localhost:8765/editor`.
