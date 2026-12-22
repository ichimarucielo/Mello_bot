# ValidaAI · Auto Faturamento

Candidata v0.1.0-rc.1 para ensaios internos. O portal entrega Check, Report e Painel Geral pela integração independente com IA Quarteto. A autorização para uso operacional segue pendente.

Extraia o pacote limpo no Windows. Em PowerShell, a partir de Mello_bot, execute uma vez `.\scripts\pilot.ps1 Install` com Python 3.12 e depois `.\scripts\pilot.ps1 Demo`. O console informa a senha temporária e a pasta dos arquivos fictícios. Abra http://127.0.0.1:8765 e use demo, junho de 2026 e competência. Encerre com Ctrl+C. A demo é local e exclusiva para dados sintéticos.

| Tarefa | Instruções |
| --- | --- |
| Preparar Windows e acesso via VPN | [Implantação](docs/DEPLOYMENT.md) |
| Operar o faturamento | [Guia](docs/USER_GUIDE.md) |
| Entender fronteiras e contrato | [Arquitetura](docs/ARCHITECTURE.md) |
| Reproduzir e avaliar testes | [Homologação](docs/HOMOLOGATION.md) |
| Parar, reverter e recuperar | [Operação](docs/RUNBOOK.md) |
| Priorizar pendências | [Próximas etapas](docs/ROADMAP.md) |

O arquivo legado `readme` no repositório descreve outras funções e a interface administrativa. Para esta candidata use apenas o launcher pilot.ps1. Não publique o catálogo administrativo, os diretórios dos projetos ou o histórico do Git.
