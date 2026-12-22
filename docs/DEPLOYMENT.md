# Implantação Windows

## Instalação local

Use o pacote sem dados com as pastas irmãs Mello_bot e ia_quarteto-. No host aprovado com Python 3.12 e índice de pacotes permitido, abra PowerShell em Mello_bot. Não reduza a política de execução do Windows. Solicite assinatura do script à TI se necessário.

```powershell
.\scripts\pilot.ps1 Install
.\scripts\pilot.ps1 Demo
```

Para um Python fora do launcher py, use Install -Python seguido do caminho absoluto do executável. O instalador cria dois ambientes .venv. A demonstração guarda estado e amostras em %LOCALAPPDATA%\ValidaAI\demo, usa senha temporária e atende apenas em http://127.0.0.1:8765. Encerre com Ctrl+C antes de iniciar Serve. Nunca exponha a demo na rede.

## Solicitação à TI para o piloto

1. Aprovar host sempre disponível, conta de serviço sem privilégios administrativos, volume local protegido e criptografado, espaço monitorado, backup e prazo de retenção incluindo uploads temporários e logs. Reservar pasta privada TEMP/TMP para o serviço e subpasta de estado fora de pastas sincronizadas. Dar leitura apenas ao código e ao mapeamento contábil aprovado pelo negócio.
2. Fornecer nome DNS interno, porta HTTPS aprovada, certificado com SAN correspondente e cadeia confiável nos clientes. Permitir entrada apenas na interface e faixa VPN autorizadas por regra gerenciada pela TI. Manter 8765 e as interfaces administrativas inacessíveis pela rede. Não usar túnel ou exceção de certificado.
3. Aprovar Caddy com basic_auth ou integrar o provedor corporativo de identidade. Usar uma conta por pessoa e procedimento de revogação. Se Basic não for permitido, aguardar configuração da TI. Solicitar um segundo computador gerenciado e um operador autorizado para o roteiro remoto.
4. Aprovar origem dos pacotes, revisão de código, tratamento de dados e restauração em ambiente restrito. Os colaboradores precisam somente do navegador.

## Configuração pelo operador do host

Use .env.example como inventário. O script lê variáveis de processo, não interpreta um arquivo .env. Use o cofre da TI. Nunca coloque valores privados no repositório. Configure caminhos absolutos e proteja também os arquivos temporários.

| Variável | Valor esperado |
|---|---|
| MELLO_STATE | Diretório de estado do piloto em disco local |
| QUARTETO_MAPPING | CSV UTF-8 aprovado com cabeçalho Conta;Descrição Conta;Plataforma |
| MELLO_ORIGIN | URL HTTPS exata em minúsculas com porta se não padrão, sem barra final |
| MELLO_PROXY_KEY | Segredo aleatório exclusivo de 32 a 128 caracteres URL-safe, igual no proxy e API |
| MELLO_CERT e MELLO_TLS_KEY | Certificado e chave privada em PEM, só no proxy |
| MELLO_BIND e MELLO_VPN_CIDR | Endereço de escuta autorizado e rede de origem aprovada |
| MELLO_USERS | Caminho para arquivo privado com uma linha por conta, login e hash bcrypt separados por espaço |

Use nomes individuais de 3 a 64 caracteres minúsculos, começando por letra ou dígito. Gere hashes com `caddy hash-password` interativo. Valide o modelo com a versão de Caddy aprovada. Limite e monitore tentativas de login na borda. Restrinja o acesso ao ambiente e aos logs do proxy. Nenhum caminho de rede é aberto pelo instalador.

```powershell
caddy validate --config .\scripts\Caddyfile.example --adapter caddyfile
.\scripts\pilot.ps1 Serve
# Em outro terminal com as variáveis do proxy
caddy run --config .\scripts\Caddyfile.example --adapter caddyfile
```

Não inicie o proxy se Serve falhar ou se a porta estiver ocupada por outro processo. Não rode start_mello_bot_pilot.bat para esta versão. Mantenha somente um worker. O modelo HTTPS requer validação no ambiente alvo antes do uso. Não foi testado com certificado ou VPN corporativos.
