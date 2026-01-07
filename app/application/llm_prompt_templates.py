"""LLM prompt templates for NFR and test case generation."""

import json
from typing import Dict, Any, Optional


class PromptTemplates:
    """Collection of prompt templates for different generation tasks."""
    
    @staticmethod
    def nfr_generation_prompt(
        story_title: str,
        story_description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None,
        work_item_type: str = "User Story"
    ) -> str:
        """Generate prompt for Non-Functional Requirements generation."""
        
        # Clean and prepare content
        description = (story_description or "").strip()
        criteria = (acceptance_criteria or "").strip()
        
        prompt = f"""Você é um especialista em engenharia de software e análise de requisitos. Analise a seguinte {work_item_type} e gere requisitos não funcionais estruturados e específicos.

**{work_item_type}:** {story_title}

**Descrição:** {description if description else "Não fornecida"}

**Critérios de Aceitação:** {criteria if criteria else "Não fornecidos"}

**INSTRUÇÕES:**
Gere requisitos não funcionais relevantes e específicos para esta funcionalidade nas seguintes categorias:

1. **Performance** - Tempo de resposta, throughput, latência
2. **Segurança** - Autenticação, autorização, proteção de dados
3. **Usabilidade** - Interface, experiência do usuário, acessibilidade
4. **Confiabilidade** - Disponibilidade, recuperação de falhas, estabilidade
5. **Escalabilidade** - Capacidade de crescimento, carga de usuários
6. **Manutenibilidade** - Facilidade de manutenção, monitoramento, logs

**REGRAS:**
- Seja específico e quantificável quando possível
- Use métricas mensuráveis (ex: "< 2 segundos", "99.9% disponibilidade")
- Considere o contexto da funcionalidade descrita
- Priorize requisitos como Alta, Média ou Baixa
- Se não houver informações suficientes, sugira requisitos genéricos mas relevantes

**FORMATO DE RESPOSTA (JSON):**
```json
{{
  "requirements": [
    {{
      "category": "Performance",
      "requirement": "O sistema deve responder às consultas em menos de 2 segundos",
      "priority": "Alta",
      "metric": "Tempo de resposta < 2s"
    }},
    {{
      "category": "Segurança",
      "requirement": "Todas as transações devem ser registradas em logs de auditoria",
      "priority": "Alta",
      "metric": "100% das transações logadas"
    }}
  ]
}}
```

Responda APENAS com o JSON válido, sem texto adicional:"""
        
        return prompt
    
    @staticmethod
    def test_case_generation_prompt(
        story_title: str,
        story_description: Optional[str] = None,
        acceptance_criteria: Optional[str] = None,
        work_item_type: str = "User Story"
    ) -> str:
        """Generate prompt for Test Case generation."""
        
        # Clean and prepare content
        description = (story_description or "").strip()
        criteria = (acceptance_criteria or "").strip()
        
        prompt = f"""Você é um especialista em testes de software e QA. Analise a seguinte {work_item_type} e gere casos de teste estruturados e abrangentes.

**{work_item_type}:** {story_title}

**Descrição:** {description if description else "Não fornecida"}

**Critérios de Aceitação:** {criteria if criteria else "Não fornecidos"}

**INSTRUÇÕES:**
Gere casos de teste cobrindo os seguintes cenários:

1. **Cenários Positivos** - Fluxo principal, casos de sucesso
2. **Cenários Negativos** - Validações, tratamento de erros
3. **Casos de Borda** - Limites, valores extremos, situações especiais

**REGRAS:**
- Cada caso deve ter título claro e descritivo
- Passos devem ser específicos e executáveis
- Resultado esperado deve ser verificável
- Inclua pré-condições quando necessário
- Priorize como Alta, Média ou Baixa
- Considere diferentes tipos de usuários e cenários

**FORMATO DE RESPOSTA (JSON):**
```json
{{
  "test_cases": [
    {{
      "title": "Teste de login com credenciais válidas",
      "description": "Verificar se o usuário consegue fazer login com credenciais corretas",
      "preconditions": "Usuário cadastrado no sistema com credenciais válidas",
      "steps": [
        "Acessar a página de login",
        "Inserir nome de usuário válido",
        "Inserir senha válida",
        "Clicar no botão 'Entrar'"
      ],
      "expected_result": "Usuário é autenticado e redirecionado para o dashboard principal",
      "test_type": "Positivo",
      "priority": "Alta"
    }},
    {{
      "title": "Teste de login com senha inválida",
      "description": "Verificar tratamento de erro ao inserir senha incorreta",
      "preconditions": "Usuário cadastrado no sistema",
      "steps": [
        "Acessar a página de login",
        "Inserir nome de usuário válido",
        "Inserir senha inválida",
        "Clicar no botão 'Entrar'"
      ],
      "expected_result": "Sistema exibe mensagem de erro 'Credenciais inválidas' e mantém usuário na tela de login",
      "test_type": "Negativo",
      "priority": "Alta"
    }}
  ]
}}
```

Responda APENAS com o JSON válido, sem texto adicional:"""
        
        return prompt


class ResponseParser:
    """Parser for LLM responses."""
    
    @staticmethod
    def parse_nfr_response(response_text: str) -> Dict[str, Any]:
        """Parse NFR generation response from LLM."""
        try:
            # Clean the response text
            cleaned_text = response_text.strip()
            
            # Remove markdown code blocks if present
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.startswith("```"):
                cleaned_text = cleaned_text[3:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]
            
            cleaned_text = cleaned_text.strip()
            
            # Parse JSON
            parsed_data = json.loads(cleaned_text)
            
            # Validate structure
            if "requirements" not in parsed_data:
                raise ValueError("Missing 'requirements' key in response")
            
            requirements = parsed_data["requirements"]
            if not isinstance(requirements, list):
                raise ValueError("'requirements' must be a list")
            
            # Validate each requirement
            for req in requirements:
                required_fields = ["category", "requirement"]
                for field in required_fields:
                    if field not in req:
                        raise ValueError(f"Missing required field '{field}' in requirement")
            
            return parsed_data
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON response: {e}")
        except Exception as e:
            raise ValueError(f"Error parsing NFR response: {e}")
    
    @staticmethod
    def parse_test_case_response(response_text: str) -> Dict[str, Any]:
        """Parse test case generation response from LLM."""
        try:
            # Clean the response text
            cleaned_text = response_text.strip()
            
            # Remove markdown code blocks if present
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.startswith("```"):
                cleaned_text = cleaned_text[3:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]
            
            cleaned_text = cleaned_text.strip()
            
            # Parse JSON
            parsed_data = json.loads(cleaned_text)
            
            # Validate structure
            if "test_cases" not in parsed_data:
                raise ValueError("Missing 'test_cases' key in response")
            
            test_cases = parsed_data["test_cases"]
            if not isinstance(test_cases, list):
                raise ValueError("'test_cases' must be a list")
            
            # Validate each test case
            for test_case in test_cases:
                required_fields = ["title", "steps", "expected_result", "test_type"]
                for field in required_fields:
                    if field not in test_case:
                        raise ValueError(f"Missing required field '{field}' in test case")
                
                # Validate steps is a list
                if not isinstance(test_case["steps"], list):
                    raise ValueError("'steps' must be a list")
            
            return parsed_data
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON response: {e}")
        except Exception as e:
            raise ValueError(f"Error parsing test case response: {e}")
    
    @staticmethod
    def create_fallback_nfr(story_title: str, work_item_type: str = "User Story") -> Dict[str, Any]:
        """Create fallback NFRs when LLM fails."""
        return {
            "requirements": [
                {
                    "category": "Performance",
                    "requirement": "O sistema deve responder às operações em tempo hábil",
                    "priority": "Média",
                    "metric": "Tempo de resposta aceitável"
                },
                {
                    "category": "Segurança",
                    "requirement": "Os dados devem ser protegidos conforme políticas de segurança",
                    "priority": "Alta",
                    "metric": "Conformidade com políticas de segurança"
                },
                {
                    "category": "Usabilidade",
                    "requirement": "A interface deve ser intuitiva e fácil de usar",
                    "priority": "Média",
                    "metric": "Facilidade de uso"
                }
            ]
        }
    
    @staticmethod
    def create_fallback_test_cases(story_title: str, work_item_type: str = "User Story") -> Dict[str, Any]:
        """Create fallback test cases when LLM fails."""
        return {
            "test_cases": [
                {
                    "title": f"Teste básico - {story_title}",
                    "description": "Teste do fluxo principal da funcionalidade",
                    "preconditions": "Sistema disponível e usuário autenticado",
                    "steps": [
                        "Acessar a funcionalidade",
                        "Executar a ação principal",
                        "Verificar o resultado"
                    ],
                    "expected_result": "Funcionalidade executa conforme esperado",
                    "test_type": "Positivo",
                    "priority": "Alta"
                },
                {
                    "title": f"Teste de validação - {story_title}",
                    "description": "Teste de validação de entrada inválida",
                    "preconditions": "Sistema disponível",
                    "steps": [
                        "Acessar a funcionalidade",
                        "Inserir dados inválidos",
                        "Tentar executar a ação"
                    ],
                    "expected_result": "Sistema exibe mensagem de erro apropriada",
                    "test_type": "Negativo",
                    "priority": "Média"
                }
            ]
        }