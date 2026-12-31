# Diagrama de implantação — desenvolvimento e execução

```mermaid
flowchart TB
    subgraph DEV["Estação de desenvolvimento"]
        IDE["VSCode e ambiente Python"]
        GIT["Git local"]
    end
    subgraph CLOUD["Serviços externos"]
        GH["GitHub - repositório"]
        ST["Hospedagem Streamlit"]
        DB[("Neon - PostgreSQL")]
        CEP["ViaCEP"]
        LOGIN["Google · identidade"]
    end
    USER["Navegador do operador"]
    IDE --> GIT
    GIT -->|"git push"| GH
    GH -->|"Publicação configurada"| ST
    USER <-->|"HTTPS"| ST
    ST <-->|"Conexão SQLAlchemy"| DB
    ST -->|"Consulta HTTPS por CEP"| CEP
    ST <-->|"Login individual"| LOGIN
```

- O GitHub armazena o código. O provedor Streamlit executa a aplicação e utiliza a `DATABASE_URL` configurada fora do repositório.
- A migração manual antecede a publicação. Na v1.3.8 isolada, o aplicativo verifica a estrutura e as permissões da V024 no PostgreSQL a partir do catálogo, sem conceder acessos.
- A hospedagem e os controles de infraestrutura são configurados no ambiente de execução. A instalação privada da FAEG exige acesso ao Streamlit e [login individual do Google](../acesso_google.md) com uma conta autorizada. O papel do aplicativo no banco é separado da identidade do operador.
