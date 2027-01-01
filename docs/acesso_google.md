# Acesso ao sistema com Google

## Para a equipe

O Streamlit confirma o acesso ao aplicativo privado. Em seguida, a FAEG verifica a conta Google. Se uma sessão já estiver ativa, uma das telas pode não aparecer. As duas verificações são independentes e não substituem a verificação em duas etapas da conta Google.

Escolha a conta liberada. Se aparecer **Conta sem acesso**, use **Voltar ao login** para selecionar outra conta. No menu **Etapas**, confira a conta conectada e salve o trabalho antes de sair. Em um aparelho compartilhado, encerre cada aba, a conta do Streamlit e a sessão do navegador. Confira os downloads que ficaram no aparelho.

## Para quem administra a implantação

1. No Streamlit Community Cloud, mantenha o aplicativo restrito a pessoas específicas. Confira os leitores e administradores. O painel e o sistema têm listas independentes.
2. Crie no Google Auth Platform um cliente do tipo aplicação web. Para incluir simultaneamente contas pessoais e corporativas, use uma audiência que aceite ambas e restrinja os usuários de teste durante a homologação. Revise a política da organização antes da ativação.
3. Cadastre o retorno exato do ambiente, incluindo `/oauth2callback`. Para desenvolvimento use um cliente separado e dados fictícios.
4. Instale as dependências do projeto. Configure pelo painel privado de segredos do Streamlit, preservando as demais configurações. Para desenvolvimento local, use `.streamlit/secrets.toml` fora do controle de versão. Nunca copie segredos ou e-mails reais para o Git, relatórios ou capturas de tela.
5. Valide primeiro o retorno do Google, a recusa de um usuário de teste sem permissão, a saída e a revogação. Confira as duas camadas de acesso após cada publicação.

Exemplo ilustrativo, sem permissões e sem chaves válidas.

```toml
[auth]
redirect_uri = "https://faegsolucoes.streamlit.app/oauth2callback"
cookie_secret = "<chave aleatória forte e exclusiva do ambiente>"

[auth.google]
client_id = "<cliente-web>.apps.googleusercontent.com"
client_secret = "<segredo do cliente web>"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
client_kwargs = {scope = "openid email", prompt = "select_account"}

[acesso_faeg]
autorizados = []

[acesso_faeg.contas]
# "identificador_estavel_sub" = "operador@example.invalid"
```

## Como funciona a autorização

Cada endereço precisa constar de forma exata em `autorizados`. Domínios inteiros e curingas não concedem acesso. O aplicativo exige identidade Google autenticada, cliente e emissor esperados, e-mail verificado, identificador `sub` e validade em dia. A identidade vem do provedor por meio do Streamlit.

Sem um vínculo explícito em `contas`, a entrada nominal exige Gmail ou o domínio gerenciado pelo Google Workspace correspondente ao e-mail. Um endereço corporativo reatribuído a outro funcionário pode mudar de titular. Para evitar esse risco, vincule o identificador Google estável ao e-mail assim que for verificado. Contas externas ao Gmail e ao Workspace precisam desse vínculo. O vínculo impede que um novo identificador use o mesmo e-mail para entrar. Em caso de recusa, o usuário autenticado pode consultar o próprio identificador em **Precisa de ajuda?** e informá-lo ao administrador por canal privado.

Quem já entrou pode consultar **Etapas → Identificador da minha conta** para a conferência privada. Para revogar uma conta, retire o endereço e eventual vínculo em uma única atualização. Revise a permissão externa do Streamlit e verifique o encerramento de sessões já abertas. A conferência ocorre quando o aplicativo executa a página. O alerta de vencimento depende de interação nos dez minutos finais. A saída em uma aba não encerra automaticamente as demais.

## Referências

O [guia do Streamlit](https://docs.streamlit.io/develop/tutorials/authentication/google) descreve o registro do cliente. Consulte os critérios de [validação de identidade do Google](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token), a [privacidade do aplicativo](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) e o [comportamento de saída](https://docs.streamlit.io/develop/api-reference/user/st.logout).

A ilustração vetorial em `assets/estrada.svg` foi criada para a interface da FAEG. Substitua o arquivo mantendo a proporção de 800 por 625 para preservar o enquadramento. A marca FAEG e o ícone oficial do [botão de entrada do Google](https://developers.google.com/identity/branding-guidelines) ficam em arquivos separados. A licença da fonte Google Sans fica em [licenses](../licenses/GoogleSans-OFL.txt).

## Operação e testes no aplicativo privado

As duas entradas compartilham as mesmas permissões do Streamlit e do Google. Mantenha o cliente local de desenvolvimento separado. No cliente web, autorize apenas o retorno do subdomínio vigente. Retire qualquer endereço que a organização deixar de controlar.

- A página inicial oferece **Operação oficial** e **Ambiente de testes**. O mesmo APK abre essa página. Antes de preencher, confira a base ativa no menu.
- O [link de testes](https://faegsolucoes.streamlit.app/?ambiente=teste) seleciona a homologação. Se a autenticação remover o parâmetro, selecione **Ambiente de testes** e confira a faixa amarela. Para mudar na mesma aba, salve a ficha antes de usar **Trocar ambiente** e confirme o destino. A aplicação limpa a ficha e revalida o acesso. Abas separadas permitem manter os dois ambientes abertos.
- A conexão oficial continua na configuração principal. A seção privada `ambiente_teste` exige `url` com o driver PostgreSQL psycopg, validação completa de TLS, canal autenticado e papel exclusivo de homologação. Ela possui os próprios campos `servidor`, `porta`, `banco`, `usuario`, `backup_sha256` e `liberada`. Use o resumo do backup conferido que originou a carga. Nunca publique credenciais nem arquivos da base.
- O histórico de teste é uma cópia independente. Antes de renovar a cópia, interrompa as sessões de teste, preserve um backup do destino e valide a restauração descartável. Confira registros, vínculos, esquema, acessos e próximas numerações. Atualize a referência da carga, encerre sessões antigas e reabra a homologação. Nunca sincronize lançamentos de teste de volta para produção.
- Serviços de CEP e mapas continuam externos nos dois ambientes. Consulte apenas os endereços necessários e revise os dados antes de enviar.
