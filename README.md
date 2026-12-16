# Gestão e automação de notas fiscais no Microsoft Fabric

Trabalho de Conclusão de Curso do Bacharelado em Sistemas de Informação do IFSP Câmpus São Paulo (2026).

**Autor:** Glauco Condo de Lucca
**Orientador:** Prof. Igor de Moraes Sampaio

## Problema

O controle de notas fiscais de serviços era feito numa planilha compartilhada. Nada impedia nota lançada duas vezes, não se sabia quem tinha alterado cada valor e as despesas fixas eram redigitadas todo mês.

**Pergunta de pesquisa:** como projetar um banco relacional que garanta a integridade das notas, automatize as recorrentes e permita alterá-las de forma controlada?

## Solução

| Camada | Item | O que faz |
|---|---|---|
| Banco | `NotasFiscais.SQLDatabase` | SQL database em esquema estrela. As regras de negócio são constraints (UNIQUE, CHECK, FK) e gatilhos; a auditoria grava valor anterior, valor novo, autor e momento de cada alteração |
| Escrita | `UDF_Geral`, `UDF_Adm` | Funções de dados do usuário em Python chamadas pelos botões do relatório, com lista de parâmetros permitidos, consultas parametrizadas e verificação de perfil |
| Relatório | `Gestao_Notas.Report`, `Gestao_Notas.SemanticModel` | Power BI com lançamento, edição, pagamento e cancelamento de notas direto no relatório (translytical task flows) e segurança em nível de linha |
| Automação | `PL_Recorrencia_Notas` | Pipeline diário que chama a procedure de recorrência, com trava contra execução simultânea e log de cada execução |
| Avisos | `PL_Envio_Email`, `NB_Envio_Email_Notas`, `NB_Alerta_Vencimentos` | Resumo diário e alerta de notas vencidas ou a vencer, um e-mail por responsável |

## Como usar

Os itens da pasta `fabric/` seguem o formato da integração Git do Microsoft Fabric e podem ser importados num workspace conectado a um repositório.

Os identificadores do ambiente original foram substituídos. Antes de usar, troque:

- `<seu-servidor>.database.fabric.microsoft.com` e `NotasFiscais-<id-do-banco>` pelo endereço e nome do seu SQL database (modelo semântico e notebooks);
- `seu.email@empresa.com` pelo e-mail de teste nos notebooks e no pipeline de e-mail;
- os identificadores zerados (`00000000-0000-0000-0000-000000000000`) pelas conexões e pelo workspace do seu ambiente.
