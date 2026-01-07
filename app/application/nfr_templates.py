"""Additional NFR templates for different domains and contexts."""

from typing import Dict, List, Any
from enum import Enum


class DomainType(Enum):
    """Different domain types for specialized NFR templates."""
    WEB_APPLICATION = "web_application"
    MOBILE_APP = "mobile_app"
    API_SERVICE = "api_service"
    DATA_PROCESSING = "data_processing"
    E_COMMERCE = "e_commerce"
    FINANCIAL = "financial"
    HEALTHCARE = "healthcare"
    IOT = "iot"
    GAMING = "gaming"
    ENTERPRISE = "enterprise"


class NFRTemplateManager:
    """Manager for NFR templates based on different domains and contexts."""
    
    def __init__(self):
        self.templates = self._initialize_templates()
    
    def _initialize_templates(self) -> Dict[DomainType, Dict[str, List[Dict[str, Any]]]]:
        """Initialize NFR templates for different domains."""
        return {
            DomainType.WEB_APPLICATION: {
                "Performance": [
                    {
                        "requirement": "A página deve carregar completamente em menos de 3 segundos",
                        "priority": "Alta",
                        "metric": "Tempo de carregamento < 3s",
                        "category": "Performance"
                    },
                    {
                        "requirement": "O sistema deve suportar pelo menos 1000 usuários simultâneos",
                        "priority": "Média",
                        "metric": "Concurrent users >= 1000",
                        "category": "Performance"
                    },
                    {
                        "requirement": "O tempo de resposta da API deve ser inferior a 500ms",
                        "priority": "Alta",
                        "metric": "API response time < 500ms",
                        "category": "Performance"
                    }
                ],
                "Security": [
                    {
                        "requirement": "Todas as comunicações devem usar HTTPS/TLS 1.3",
                        "priority": "Alta",
                        "metric": "100% HTTPS coverage",
                        "category": "Security"
                    },
                    {
                        "requirement": "Implementar autenticação multifator (MFA)",
                        "priority": "Alta",
                        "metric": "MFA enabled for all users",
                        "category": "Security"
                    },
                    {
                        "requirement": "Dados sensíveis devem ser criptografados em repouso",
                        "priority": "Alta",
                        "metric": "AES-256 encryption",
                        "category": "Security"
                    }
                ],
                "Usability": [
                    {
                        "requirement": "A interface deve ser responsiva em dispositivos móveis",
                        "priority": "Alta",
                        "metric": "Mobile-first design",
                        "category": "Usability"
                    },
                    {
                        "requirement": "Deve seguir diretrizes de acessibilidade WCAG 2.1 AA",
                        "priority": "Média",
                        "metric": "WCAG 2.1 AA compliance",
                        "category": "Usability"
                    }
                ]
            },
            
            DomainType.API_SERVICE: {
                "Performance": [
                    {
                        "requirement": "A API deve processar pelo menos 10.000 requisições por minuto",
                        "priority": "Alta",
                        "metric": "Throughput >= 10k req/min",
                        "category": "Performance"
                    },
                    {
                        "requirement": "Latência P95 deve ser inferior a 200ms",
                        "priority": "Alta",
                        "metric": "P95 latency < 200ms",
                        "category": "Performance"
                    }
                ],
                "Reliability": [
                    {
                        "requirement": "Disponibilidade de 99.9% (SLA)",
                        "priority": "Alta",
                        "metric": "Uptime >= 99.9%",
                        "category": "Reliability"
                    },
                    {
                        "requirement": "Implementar circuit breaker para falhas em cascata",
                        "priority": "Média",
                        "metric": "Circuit breaker configured",
                        "category": "Reliability"
                    }
                ],
                "Scalability": [
                    {
                        "requirement": "Auto-scaling baseado em CPU e memória",
                        "priority": "Média",
                        "metric": "Auto-scaling enabled",
                        "category": "Scalability"
                    }
                ]
            },
            
            DomainType.FINANCIAL: {
                "Security": [
                    {
                        "requirement": "Conformidade com PCI DSS para dados de cartão",
                        "priority": "Alta",
                        "metric": "PCI DSS Level 1 compliance",
                        "category": "Security"
                    },
                    {
                        "requirement": "Auditoria completa de todas as transações",
                        "priority": "Alta",
                        "metric": "100% transaction logging",
                        "category": "Security"
                    },
                    {
                        "requirement": "Detecção de fraude em tempo real",
                        "priority": "Alta",
                        "metric": "Fraud detection < 100ms",
                        "category": "Security"
                    }
                ],
                "Reliability": [
                    {
                        "requirement": "Zero perda de dados em transações financeiras",
                        "priority": "Alta",
                        "metric": "Data loss = 0%",
                        "category": "Reliability"
                    },
                    {
                        "requirement": "Backup automático a cada 15 minutos",
                        "priority": "Alta",
                        "metric": "Backup interval = 15min",
                        "category": "Reliability"
                    }
                ],
                "Performance": [
                    {
                        "requirement": "Processamento de transações em menos de 1 segundo",
                        "priority": "Alta",
                        "metric": "Transaction time < 1s",
                        "category": "Performance"
                    }
                ]
            },
            
            DomainType.HEALTHCARE: {
                "Security": [
                    {
                        "requirement": "Conformidade com HIPAA para dados de saúde",
                        "priority": "Alta",
                        "metric": "HIPAA compliance certified",
                        "category": "Security"
                    },
                    {
                        "requirement": "Criptografia end-to-end para dados médicos",
                        "priority": "Alta",
                        "metric": "E2E encryption enabled",
                        "category": "Security"
                    }
                ],
                "Reliability": [
                    {
                        "requirement": "Sistema deve estar disponível 24/7 para emergências",
                        "priority": "Alta",
                        "metric": "Uptime = 99.99%",
                        "category": "Reliability"
                    }
                ],
                "Usability": [
                    {
                        "requirement": "Interface intuitiva para profissionais de saúde",
                        "priority": "Alta",
                        "metric": "User satisfaction > 90%",
                        "category": "Usability"
                    }
                ]
            },
            
            DomainType.E_COMMERCE: {
                "Performance": [
                    {
                        "requirement": "Checkout deve completar em menos de 30 segundos",
                        "priority": "Alta",
                        "metric": "Checkout time < 30s",
                        "category": "Performance"
                    },
                    {
                        "requirement": "Busca de produtos deve retornar resultados em < 1s",
                        "priority": "Média",
                        "metric": "Search response < 1s",
                        "category": "Performance"
                    }
                ],
                "Scalability": [
                    {
                        "requirement": "Suportar picos de tráfego durante promoções (10x normal)",
                        "priority": "Alta",
                        "metric": "Peak load = 10x baseline",
                        "category": "Scalability"
                    }
                ],
                "Usability": [
                    {
                        "requirement": "Carrinho de compras deve persistir entre sessões",
                        "priority": "Média",
                        "metric": "Cart persistence = 30 days",
                        "category": "Usability"
                    }
                ]
            },
            
            DomainType.MOBILE_APP: {
                "Performance": [
                    {
                        "requirement": "App deve inicializar em menos de 2 segundos",
                        "priority": "Alta",
                        "metric": "App startup < 2s",
                        "category": "Performance"
                    },
                    {
                        "requirement": "Consumo de bateria otimizado (< 5% por hora de uso)",
                        "priority": "Média",
                        "metric": "Battery usage < 5%/hour",
                        "category": "Performance"
                    }
                ],
                "Usability": [
                    {
                        "requirement": "Funcionar offline para funcionalidades básicas",
                        "priority": "Média",
                        "metric": "Offline mode available",
                        "category": "Usability"
                    },
                    {
                        "requirement": "Suporte a gestos nativos da plataforma",
                        "priority": "Média",
                        "metric": "Native gestures supported",
                        "category": "Usability"
                    }
                ]
            }
        }
    
    def get_template_nfrs(self, domain: DomainType, categories: List[str] = None) -> List[Dict[str, Any]]:
        """Get NFR templates for a specific domain and categories."""
        if domain not in self.templates:
            return []
        
        domain_templates = self.templates[domain]
        nfrs = []
        
        for category, requirements in domain_templates.items():
            if categories is None or category in categories:
                nfrs.extend(requirements)
        
        return nfrs
    
    def detect_domain_from_story(self, story_title: str, story_description: str = "") -> DomainType:
        """Detect the most likely domain based on story content."""
        content = f"{story_title} {story_description}".lower()
        
        # Domain detection keywords
        domain_keywords = {
            DomainType.WEB_APPLICATION: [
                "website", "web", "browser", "html", "css", "javascript", "frontend",
                "página", "site", "navegador", "interface web"
            ],
            DomainType.MOBILE_APP: [
                "mobile", "app", "android", "ios", "smartphone", "tablet",
                "aplicativo", "celular", "móvel"
            ],
            DomainType.API_SERVICE: [
                "api", "rest", "graphql", "endpoint", "service", "microservice",
                "serviço", "integração"
            ],
            DomainType.E_COMMERCE: [
                "ecommerce", "e-commerce", "shop", "store", "cart", "checkout", "payment",
                "loja", "carrinho", "compra", "venda", "produto"
            ],
            DomainType.FINANCIAL: [
                "bank", "financial", "payment", "transaction", "money", "credit", "debit",
                "banco", "financeiro", "pagamento", "transação", "dinheiro"
            ],
            DomainType.HEALTHCARE: [
                "health", "medical", "patient", "doctor", "hospital", "clinic",
                "saúde", "médico", "paciente", "hospital", "clínica"
            ],
            DomainType.DATA_PROCESSING: [
                "data", "analytics", "etl", "pipeline", "batch", "processing",
                "dados", "análise", "processamento"
            ],
            DomainType.IOT: [
                "iot", "sensor", "device", "embedded", "hardware",
                "dispositivo", "sensor", "embarcado"
            ],
            DomainType.GAMING: [
                "game", "gaming", "player", "score", "level",
                "jogo", "jogador", "pontuação", "nível"
            ]
        }
        
        # Score each domain based on keyword matches
        domain_scores = {}
        for domain, keywords in domain_keywords.items():
            score = sum(1 for keyword in keywords if keyword in content)
            if score > 0:
                domain_scores[domain] = score
        
        # Return the domain with the highest score, or default to WEB_APPLICATION
        if domain_scores:
            return max(domain_scores, key=domain_scores.get)
        
        return DomainType.WEB_APPLICATION  # Default
    
    def get_contextual_nfrs(
        self, 
        story_title: str, 
        story_description: str = "", 
        categories: List[str] = None,
        domain: DomainType = None
    ) -> List[Dict[str, Any]]:
        """Get contextual NFRs based on story content and domain."""
        
        # Auto-detect domain if not provided
        if domain is None:
            domain = self.detect_domain_from_story(story_title, story_description)
        
        # Get template NFRs for the detected domain
        template_nfrs = self.get_template_nfrs(domain, categories)
        
        # Customize NFRs based on story content
        customized_nfrs = []
        for nfr in template_nfrs:
            customized_nfr = nfr.copy()
            
            # Add context from story
            customized_nfr["context"] = f"Baseado na story: {story_title}"
            customized_nfr["domain"] = domain.value
            
            customized_nfrs.append(customized_nfr)
        
        return customized_nfrs
    
    def get_available_domains(self) -> List[str]:
        """Get list of available domain types."""
        return [domain.value for domain in DomainType]
    
    def get_domain_categories(self, domain: DomainType) -> List[str]:
        """Get available categories for a specific domain."""
        if domain not in self.templates:
            return []
        
        return list(self.templates[domain].keys())


# Global instance
nfr_template_manager = NFRTemplateManager()


def get_nfr_template_manager() -> NFRTemplateManager:
    """Get the global NFR template manager instance."""
    return nfr_template_manager