"""
Client Python pour l'API Microservices - Base de Connaissances

Ce module fournit une interface simple pour interagir avec le microservice
de base de connaissances depuis d'autres microservices.

Usage:
    from knowledge_base_client import KnowledgeBaseClient
    
    client = KnowledgeBaseClient("http://localhost:8000")
    
    # Récupérer les infos utilisateur
    user_info = client.get_user_info("user_id_123")
    
    # Interroger la base de connaissances
    answer = client.query("user_id_123", "Quelles sont mes compétences ?")
"""

import requests
from typing import Optional, Dict, Any
from dataclasses import dataclass
import logging

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class UserInfo:
    """Informations utilisateur"""
    user_id: str
    email: str
    vector_store_id: Optional[str]
    has_documents: bool
    document_count: int
    created_at: str


@dataclass
class QueryResult:
    """Résultat d'une query"""
    success: bool
    answer: str
    user_id: str
    timestamp: str
    error: Optional[str] = None


class KnowledgeBaseClient:
    """
    Client pour interagir avec le microservice de base de connaissances
    
    Example:
        >>> client = KnowledgeBaseClient("http://knowledge-base:8000")
        >>> user_info = client.get_user_info("user_123")
        >>> print(user_info.email)
        >>> 
        >>> result = client.query("user_123", "Quelles sont mes compétences ?")
        >>> print(result.answer)
    """
    
    def __init__(self, base_url: str = "http://localhost:8000", timeout: int = 30):
        """
        Initialise le client
        
        Args:
            base_url: URL de base du microservice (sans trailing slash)
            timeout: Timeout des requêtes en secondes
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        logger.info(f"KnowledgeBaseClient initialisé avec base_url={base_url}")
    
    
    def get_user_info(self, user_id: str) -> Optional[UserInfo]:
        """
        Récupère les informations d'un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            UserInfo si trouvé, None sinon
            
        Example:
            >>> user_info = client.get_user_info("abc123")
            >>> if user_info:
            >>>     print(f"Email: {user_info.email}")
            >>>     print(f"Documents: {user_info.document_count}")
        """
        try:
            url = f"{self.base_url}/api/v1/users/{user_id}/info"
            logger.info(f"Récupération des infos pour user_id={user_id}")
            
            response = requests.get(url, timeout=self.timeout)
            
            if response.status_code == 200:
                data = response.json()
                user_info = UserInfo(
                    user_id=data["user_id"],
                    email=data["email"],
                    vector_store_id=data.get("vector_store_id"),
                    has_documents=data["has_documents"],
                    document_count=data["document_count"],
                    created_at=data["created_at"]
                )
                logger.info(f"✅ Infos récupérées pour {user_info.email}")
                return user_info
            
            elif response.status_code == 404:
                logger.warning(f"Utilisateur {user_id} non trouvé")
                return None
            
            else:
                logger.error(f"Erreur HTTP {response.status_code}: {response.text}")
                return None
                
        except requests.exceptions.Timeout:
            logger.error(f"Timeout lors de la récupération des infos pour {user_id}")
            return None
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des infos: {str(e)}")
            return None
    
    
    def query(
        self,
        user_id: str,
        query: str,
        agent_type: str = "knowledge_assistant",
        max_results: int = 5
    ) -> QueryResult:
        """
        Interroge la base de connaissances d'un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            query: Question à poser
            agent_type: Type d'agent ("knowledge_assistant" ou "research_specialist")
            max_results: Nombre max de documents à consulter
            
        Returns:
            QueryResult avec la réponse ou l'erreur
            
        Example:
            >>> result = client.query(
            >>>     "abc123",
            >>>     "Quelles sont mes compétences en Python ?"
            >>> )
            >>> if result.success:
            >>>     print(result.answer)
            >>> else:
            >>>     print(f"Erreur: {result.error}")
        """
        try:
            url = f"{self.base_url}/api/v1/query"
            logger.info(f"Query pour user_id={user_id}: {query[:50]}...")
            
            payload = {
                "user_id": user_id,
                "query": query,
                "agent_type": agent_type,
                "max_results": max_results
            }
            
            response = requests.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                result = QueryResult(
                    success=data["success"],
                    answer=data.get("answer", ""),
                    user_id=data["user_id"],
                    timestamp=data["timestamp"],
                    error=data.get("error")
                )
                
                if result.success:
                    logger.info(f"✅ Query réussie pour {user_id}")
                else:
                    logger.warning(f"⚠️ Query échouée: {result.error}")
                
                return result
            
            else:
                logger.error(f"Erreur HTTP {response.status_code}: {response.text}")
                return QueryResult(
                    success=False,
                    answer="",
                    user_id=user_id,
                    timestamp="",
                    error=f"Erreur HTTP {response.status_code}"
                )
                
        except requests.exceptions.Timeout:
            logger.error(f"Timeout lors de la query pour {user_id}")
            return QueryResult(
                success=False,
                answer="",
                user_id=user_id,
                timestamp="",
                error="Timeout de la requête"
            )
        except Exception as e:
            logger.error(f"Erreur lors de la query: {str(e)}")
            return QueryResult(
                success=False,
                answer="",
                user_id=user_id,
                timestamp="",
                error=str(e)
            )
    
    
    def query_simple(self, user_id: str, query: str) -> Optional[str]:
        """
        Version simplifiée de query() qui retourne directement la réponse
        
        Args:
            user_id: ID de l'utilisateur
            query: Question à poser
            
        Returns:
            La réponse textuelle ou None en cas d'erreur
            
        Example:
            >>> answer = client.query_simple("abc123", "Mes compétences ?")
            >>> if answer:
            >>>     print(answer)
        """
        result = self.query(user_id, query)
        return result.answer if result.success else None
    
    
    def has_documents(self, user_id: str) -> bool:
        """
        Vérifie si un utilisateur a des documents dans sa base de connaissances
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            True si l'utilisateur a des documents, False sinon
            
        Example:
            >>> if client.has_documents("abc123"):
            >>>     print("L'utilisateur a des documents")
        """
        user_info = self.get_user_info(user_id)
        return user_info.has_documents if user_info else False
    
    
    def health_check(self) -> bool:
        """
        Vérifie que le microservice est accessible
        
        Returns:
            True si le service répond, False sinon
            
        Example:
            >>> if client.health_check():
            >>>     print("Service OK")
        """
        try:
            url = f"{self.base_url}/health"
            response = requests.get(url, timeout=5)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Health check échoué: {str(e)}")
            return False


# ============================================================================
# EXEMPLE D'UTILISATION
# ============================================================================

def example_usage():
    """
    Exemple d'utilisation du client
    """
    print("\n" + "="*60)
    print("Exemple d'utilisation du KnowledgeBaseClient")
    print("="*60 + "\n")
    
    # Initialiser le client
    client = KnowledgeBaseClient("http://localhost:8000")
    
    # Vérifier que le service est disponible
    if not client.health_check():
        print("❌ Le service n'est pas accessible!")
        return
    
    print("✅ Service accessible\n")
    
    # ID utilisateur à tester (à remplacer par un vrai ID)
    user_id = input("Entrez un User ID à tester: ").strip()
    
    if not user_id:
        print("❌ User ID requis!")
        return
    
    # 1. Récupérer les infos utilisateur
    print("\n1️⃣ Récupération des infos utilisateur...")
    user_info = client.get_user_info(user_id)
    
    if not user_info:
        print("❌ Utilisateur non trouvé")
        return
    
    print(f"✅ Utilisateur: {user_info.email}")
    print(f"   - Documents: {user_info.document_count}")
    print(f"   - Has documents: {user_info.has_documents}")
    
    # 2. Vérifier s'il a des documents
    if not client.has_documents(user_id):
        print("\n⚠️  L'utilisateur n'a pas de documents")
        return
    
    # 3. Faire une query
    print("\n2️⃣ Interrogation de la base de connaissances...")
    query = "Résume les informations principales disponibles"
    
    result = client.query(user_id, query)
    
    if result.success:
        print(f"\n✅ Réponse de l'agent:")
        print("─" * 60)
        print(result.answer)
        print("─" * 60)
    else:
        print(f"\n❌ Erreur: {result.error}")
    
    # 4. Version simplifiée
    print("\n3️⃣ Version simplifiée...")
    answer = client.query_simple(user_id, "Quels documents sont disponibles ?")
    
    if answer:
        print(f"✅ {answer}")
    else:
        print("❌ Pas de réponse")
    
    print("\n" + "="*60)
    print("Exemple terminé!")
    print("="*60 + "\n")


if __name__ == "__main__":
    example_usage()
