# Diagrama de implantação — desenvolvimento e execução

```mermaid
flowchart TB
    subgraph DEV["Estação de desenvolvimento"]
        IDE["VSCode e ambiente Python"]
        GIT["Git local"]
    end
    subgraph CLOUD["Serviços externos"]
        GH["GitHub - repositório"]
        ST["Streamlit privado"]
        DB[("Neon · Oficial")]
        HT[("Neon · Testes")]
        GEO["Geoapify"]
        MAP["Google Maps e WhatsApp"]
        CEP["ViaCEP"]
        LOGIN["Google · identidade"]
    end
    AND["APK único"] --> USER["Navegador do operador"]
    IDE --> GIT
    GIT -->|"git push"| GH
    GH -->|"Publicação configurada"| ST
    USER <-->|"HTTPS"| ST
    ST <-->|"Sessão Oficial"| DB
    ST <-->|"Sessão Testes"| HT
    ST -->|"Localização e traçado"| GEO
    USER -->|"Abrir link por ação do operador"| MAP
    ST -->|"Consulta HTTPS por CEP"| CEP
    ST <-->|"Login individual"| LOGIN
```

- O GitHub armazena o código. A mesma implantação atende a web e o APK. O ambiente escolhido determina a conexão e o papel do aplicativo. Os dois bancos permanecem independentes.
- Confira as [migrações até V025](../guia_execucao.md) antes de implantar. O aplicativo valida esquema e permissões da V024 sem conceder privilégios.
- A hospedagem e os controles de infraestrutura são configurados no ambiente de execução. A instalação privada da FAEG exige acesso ao Streamlit e [login individual do Google](../acesso_google.md) com uma conta autorizada. O papel do aplicativo no banco é separado da identidade do operador.
