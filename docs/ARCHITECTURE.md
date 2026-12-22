# Arquitetura do piloto

Navegador na VPN → Caddy com TLS e identidade individual → FastAPI em loopback → fila SQLite em disco local → um trabalhador → subprocesso do IA Quarteto. Os ambientes separados preservam pandas 3.0.5 no Mello e 3.0.1 no Quarteto. O piloto usa o manifesto existente e core/external_runner.py. A superfície FastAPI dedicada evita publicar o histórico global e as rotas de administração do Streamlit e da API geral.

## Fronteiras de confiança

- O proxy substitui os cabeçalhos de identidade e chave, remove Authorization e só encaminha origens autorizadas. A API exige chave de serviço, usuário em minúsculas, Host e Origin nos POST. Cada leitura, confirmação e download consulta o proprietário no SQLite. Não há listagem de pastas.
- O armazenamento fica fora do checkout, em volume local protegido por ACL. Nomes dos uploads são fixos. UUID separa os trabalhos. Os dados e o banco permanecem sob a mesma conta de serviço. Um administrador do host está dentro da fronteira de confiança. O log não é imutável.
- Transações BEGIN IMMEDIATE serializam admissão e confirmação. O hash das fontes, parâmetros, versão declarada e mapeamento evita repetir uma submissão do mesmo usuário. Reenvio idêntico após sucesso volta ao mesmo ID de forma explícita pelo histórico de eventos. Uma nova tentativa após falha ganha outro ID.
- Estados persistidos registram recebimento, validação, confirmação, fila, processamento, conferência e conclusão. A interface consulta o estado a cada quatro segundos enquanto há trabalho. Não estima porcentagens. Há um limite de 30 minutos por chamada do motor.

## Publicação

A CLI valida sem publicar. Após confirmação, o executor chama main(argv) com uma raiz de saída nova e exclusiva. O contrato python_return_paths_v1 retorna os caminhos. O serviço verifica pasta, manifesto, fontes, parâmetros, mapeamento, hashes, ZIP e conjunto de abas. Exibe os Insights do Painel e verifica o hash dos bytes em cada download. Não há busca pela última pasta. O manifesto do motor inclui hashes de código, mas o serviço não atesta a revisão Git do host. Confira as versões na implantação.

A migração inicial é para um servidor Windows único com o mesmo launcher, backup consistente, proxy e caminhos externos. Não compartilhe SQLite em rede nem use vários workers. Para múltiplos hosts, migre a fila para banco transacional central, objetos privados e identidade corporativa mantendo o contrato do motor.
