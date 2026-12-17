# Dark Forge

Estúdio local de pré-produção para criar storyboards editáveis e prompts em inglês para animação. O aplicativo usa Ollama com Qwen3 4B para transformar conceitos em planos. A aba de prompts de imagem é opcional.

## Windows

Baixe `DarkForge.exe` na seção Releases e abra o arquivo. Clique em Configurar IA local se necessário. O aplicativo reutiliza o Ollama e o Qwen3 4B existentes. Quando necessário, baixa o runtime oficial e o modelo, inicia o serviço e verifica a conexão. São cerca de 1,8 GB para o runtime e 2,5 GB para o modelo. Não é necessária conta para executar a IA local.

O aplicativo abre a interface no navegador. Escreva o conceito e avance para criar o storyboard. Revise os planos, ajuste a direção e exporte o prompt em TXT, JSON ou pelo diálogo de impressão em PDF.

O Dark Forge detecta o Ollama existente e inicia o serviço local quando necessário. Ao criar o storyboard, o modelo pode enriquecer o conceito em uma direção editável. O texto original permanece salvo. A direção numerada vincula cada plano a um trecho do roteiro e pode ser revisada antes de gerar os quadros. O botão de enriquecimento permite revisar antecipadamente. A opção pode ser desativada.

## Desenvolvimento

Use Windows x64, Python 3.13 e Node.js para os testes de interface.

```powershell
python -m pip install --target work/build-tools pyinstaller==6.22.3
python -m pip install --target work/signing-tools cryptography==51.0.1
python work/build-html.py
python work/build-release.py
```

O build gera o executável e o ZIP em `outputs`. O processo de assinatura exige a chave DPAPI do autor da versão. Para compilar sem essa chave, a etapa de assinatura ao final do build falhará, embora o executável já tenha sido criado.

## Atualizações

O aplicativo consulta a versão pública mais recente em GitHub ao abrir e baixa versões novas em segundo plano. A instalação pede confirmação para reiniciar. O manifesto deve ter assinatura válida da chave pública incluída no aplicativo, e o executável deve corresponder ao SHA-256 e tamanho assinados.

Para publicar uma versão, atualize a versão em `work/updater.py` e os caminhos em `work/build-release.py`. Gere e assine o build no Windows. A chave privada fica protegida por DPAPI no perfil Windows do responsável e nunca deve entrar no repositório.

O fluxo de publicação usa GitHub Actions. A partir da raiz, execute `python work/prepare-publish.py --assets work/release-assets-35 --target SHA_COMPLETO_DE_MAIN`. Envie somente `.release-payload` em uma branch chamada `release-payload-3.5.0`, com a mensagem de commit `Stage signed release 3.5.0`. O fluxo verifica a assinatura e o hash e publica a release no commit indicado. Use a versão e o diretório correspondentes ao novo build. Depois da publicação, remova a branch temporária.

## Testes

```powershell
python work/qa-runtime.py
python work/qa-setup.py
python work/qa-updater.py
python work/qa-story-quality.py
python work/qa-prompt-quality.py
node work/qa-shot-prompts.cjs
npm install --prefix work/qa-dom jsdom
node work/qa-studio.cjs
node work/qa-connections.cjs
```

O teste do atualizador usa a chave DPAPI local para criar uma versão de teste. O teste de interface simula downloads. A geração real exige Ollama e o modelo instalado.
Com o serviço disponível, `python work/qa-live-story.py` verifica uma sequência real. Após compilar, `python work/qa-e2e.py` verifica o fluxo pelo executável.

## Privacidade

O texto enviado ao Ollama é processado localmente. A consulta de personagens usa AniList. A tradução alternativa sem Ollama usa MyMemory somente quando autorizada em Modelos e conexões. Downloads e verificações de atualização acessam os serviços correspondentes.

## Prompt por plano

Na etapa de entrega, copie um plano individual com sua direção visual. O conceito e o roteiro completos entram apenas quando a opção correspondente está marcada. Os nomes dos personagens são preservados durante a tradução. Anexe as referências no serviço de geração e revise os avisos de repetição e tempo. A aceitação depende das regras do serviço.
