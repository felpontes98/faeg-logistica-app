# FAEG Logística para Android

O APK instala um ícone para abrir o [sistema restrito da FAEG](https://faegsolucoes.streamlit.app/) em uma aba personalizada do navegador compatível. Outros navegadores podem exibir uma aba comum. Use Android 8 ou superior, conexão à internet e a conta autorizada. Instale apenas a cópia assinada fornecida pela FAEG e confira o SHA-256 recebido por um canal confiável.

A versão web, no diretório principal, atende às 11 etapas no computador e no celular. O APK não mantém outra base nem armazena senhas. O navegador cuida da sessão e dos arquivos baixados. Ao sair em aparelho compartilhado, encerre a sessão e remova os arquivos locais. Uma ficha em edição pode ser perdida ao fechar o navegador.

## Versão instalada e versão em uso

O instalador único **v1.3.8 (10308)** abre a mesma entrada para Oficial e Testes. O ícone instalado mostra o F laranja sobre azul-marinho. O gerenciador de arquivos pode usar um ícone genérico para o APK. A versão da ficha aparece na barra lateral e acompanha as publicações da web. Para esta entrega, confira **v1.3.12 · 548c7681f3ac**. Quem já usa o instalador 10308 pode reabrir o aplicativo sem reinstalar.

A distribuição do APK assinado é interna. Os arquivos de código-fonte oferecidos nas releases do GitHub servem para desenvolvimento.

## Compilação assinada

1. Utilize Python 3.11, JDK 17, Android SDK Platform 36 e Build Tools 36.0.0 com a [licença do SDK](https://developer.android.com/studio/terms) aceita. Defina `JAVA_HOME` e `ANDROID_HOME`. Para instalações alternativas, informe as pastas das ferramentas e da plataforma em `FAEG_ANDROID_TOOLS` e `FAEG_ANDROID_PLATFORM`.
2. Aponte `FAEG_KEYSTORE` para um arquivo PKCS12 externo ao projeto com o alias `faeg`. Forneça a senha por `FAEG_KEYSTORE_PASSWORD` apenas durante a compilação, com um gerenciador de segredos. A chave e o arquivo devem usar a mesma senha. Para ensaios, use chave própria em emulador descartável.
3. Na raiz, execute `python android/build.py`. A ferramenta gera `android/build/FAEG-Logistica.apk`, confere o alinhamento e verifica a assinatura com [apksigner](https://developer.android.com/tools/apksigner). Remova a senha do ambiente ao terminar.
4. Antes de distribuir, confira o certificado esperado, o SHA-256 do APK e a versão instalada. Guarde uma cópia protegida da chave e das informações de recuperação fora do repositório.

Atualizações da ficha web chegam pelo mesmo endereço. Gere outro APK se mudar o endereço, o ícone ou o funcionamento do aplicativo Android. Para atualizar uma instalação, mantenha o identificador do pacote e a chave originais e aumente o `versionCode`.

## Aceite em aparelho

- Confira a entrada com conta autorizada, o retorno do login e a identificação da versão web na barra lateral.
- Percorra as 11 etapas em ambiente de teste com dados fictícios. Confira o teclado, a rotação, a perda de conexão e a retomada de um rascunho.
- Confira a abertura de PDF e Excel de teste e o retorno à ficha. Evite usar dados de produção para homologação.

### Conferência de Consultas e Relatórios

1. Entre em **Ambiente de testes** e confirme a faixa amarela e a versão no menu.
2. Na etapa 9, abra **Viagem ativa**. Alterne pelo rodapé entre a etapa 10 e a 9 três vezes. Conte o tempo até aparecer **Usar como modelo** em uma consulta com fretes e **Exportação separada · base completa** em Relatórios.
3. No **Painel Geral**, filtre por **Ciclo**, abra **Caixa** e volte. Confira o filtro, restaure **Todos** e registre a versão, a rede, os tempos e eventuais travamentos. Preserve a separação entre medições em aparelho e simulações no navegador.

## Instalador único

O pacote assinado 10308 abre https://faegsolucoes.streamlit.app/ no navegador Android. A versão do pacote é independente da versão da web. Se já usa este pacote, basta reabrir o aplicativo.

Escolha Oficial ou Testes após entrar. Use **Trocar ambiente** no menu lateral para mudar sem sair da conta. Guarde o rascunho antes da troca e confira a faixa amarela de testes. O APK amarelo separado é legado e não é necessário.
