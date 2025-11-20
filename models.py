"""
Modèles de données pour l'application
Contient les modèles Pydantic pour la validation et les schémas de base de données
"""

from pydantic import BaseModel, EmailStr
from typing import Optional, Dict, Any
from datetime import datetime


# ============================================================================
# MODÈLES PYDANTIC - Validation des requêtes/réponses API
# ============================================================================

class UserBase(BaseModel):
    """Modèle de base pour un utilisateur"""
    email: EmailStr


class UserCreate(UserBase):
    """Modèle pour la création d'un utilisateur"""
    pass


class UserProfile(UserBase):
    """Modèle pour le profil complet d'un utilisateur"""
    id: str
    vector_store_id: Optional[str] = None
    username: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    
    # New settings fields
    language: str = 'fr'
    theme: str = 'light'
    notifications_email: bool = True
    notifications_push: bool = False
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """Modèle pour la mise à jour d'un utilisateur"""
    vector_store_id: Optional[str] = None

class UserProfileUpdate(BaseModel):
    """Modèle pour la mise à jour des paramètres et le profil d'un utilisateur"""
    username: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    language: Optional[str] = None
    theme: Optional[str] = None
    notifications_email: Optional[bool] = None
    notifications_push: Optional[bool] = None

class VectorStoreInfo(BaseModel):
    """Informations sur le vector store d'un utilisateur"""
    user_id: str
    email: str
    vector_store_id: Optional[str] = None
    created_at: datetime


class VectorStoreCreate(BaseModel):
    """Modèle pour créer un vector store"""
    name: Optional[str] = "Knowledge Base"
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "My Knowledge Base"
            }
        }


class VectorStoreResponse(BaseModel):
    """Réponse après création/récupération d'un vector store"""
    vector_store_id: str
    user_id: str
    email: str
    message: str


class FileUploadResponse(BaseModel):
    """Réponse après upload d'un fichier"""
    file_id: str
    filename: str
    vector_store_id: str
    status: str
    message: str
    bytes: Optional[int] = None


class VectorStoreFileInfo(BaseModel):
    """Informations sur un fichier dans le vector store"""
    id: str
    filename: str
    status: str
    created_at: int
    usage_bytes: Optional[int] = None


class VectorStoreFilesResponse(BaseModel):
    """Liste des fichiers d'un vector store"""
    vector_store_id: str
    files: list[VectorStoreFileInfo]
    total: int


# ============================================================================
# MODÈLES POUR LES AGENTS IA
# ============================================================================

class ChatMessage(BaseModel):
    """Message dans une conversation"""
    role: str  # 'user' ou 'assistant'
    content: str
    timestamp: Optional[datetime] = None


class AgentChatRequest(BaseModel):
    """Requête pour un chat avec un agent"""
    query: str
    agent_type: Optional[str] = "knowledge_assistant"  # knowledge_assistant, research_specialist, multi_agent
    session_id: Optional[str] = None
    max_results: Optional[int] = 5
    custom_instructions: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "Quelle est l'information principale dans mes documents ?",
                "agent_type": "knowledge_assistant",
                "session_id": "session_123",
                "max_results": 5
            }
        }


class AgentChatResponse(BaseModel):
    """Réponse d'un agent"""
    success: bool
    output: Optional[str] = None
    agent_name: str
    session_id: Optional[str] = None
    timestamp: str
    metadata: Optional[dict] = None
    error: Optional[str] = None


class AgentStreamResponse(BaseModel):
    """Chunk de réponse en streaming"""
    chunk: str
    is_final: bool = False
    agent_name: Optional[str] = None


class SessionInfo(BaseModel):
    """Informations sur une session de conversation"""
    session_id: str
    user_id: str
    created_at: datetime
    message_count: int
    last_activity: datetime


class CreateAgentRequest(BaseModel):
    """Requête pour créer un agent personnalisé"""
    agent_type: str
    instructions: Optional[str] = None
    model: Optional[str] = "gpt-4o-mini"
    max_results: Optional[int] = 5
    domain: Optional[str] = None  # Pour research_specialist
    
    class Config:
        json_schema_extra = {
            "example": {
                "agent_type": "research_specialist",
                "instructions": "Tu es un expert en analyse de données",
                "model": "gpt-4o",
                "domain": "data science"
            }
        }


# ============================================================================
# MODÈLES POUR L'API MICROSERVICES (Inter-services)
# ============================================================================

class UserInfoResponse(BaseModel):
    """Informations utilisateur pour les autres microservices"""
    user_id: str
    email: str
    vector_store_id: Optional[str] = None
    has_documents: bool
    document_count: int
    created_at: str


class MicroserviceQueryRequest(BaseModel):
    """Requête de query depuis un autre microservice"""
    user_id: str
    query: str
    agent_type: Optional[str] = "knowledge_assistant"
    max_results: Optional[int] = 5
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "abc123-def456",
                "query": "Quelles sont mes compétences en Python ?",
                "agent_type": "knowledge_assistant",
                "max_results": 5
            }
        }


class MicroserviceQueryResponse(BaseModel):
    """Réponse à une query depuis un autre microservice"""
    success: bool
    answer: str
    user_id: str
    timestamp: str
    error: Optional[str] = None


# ============================================================================
# MODÈLES POUR GITHUB OAUTH INTEGRATION
# ============================================================================

class GitHubAuthResponse(BaseModel):
    """Réponse avec l'URL d'autorisation GitHub"""
    authorization_url: str
    state: str


class GitHubCallbackResponse(BaseModel):
    """Réponse après callback GitHub OAuth"""
    success: bool
    message: str
    github_username: str
    github_user_id: int
    repos_count: Optional[int] = None


class GitHubIntegrationInfo(BaseModel):
    """Informations sur l'intégration GitHub d'un utilisateur"""
    user_id: str
    provider: str
    github_username: str
    github_user_id: str
    connected_at: str
    is_active: bool


class GitHubRepoInfo(BaseModel):
    """Informations sur un repository GitHub"""
    id: int
    name: str
    full_name: str
    owner: str
    description: Optional[str] = None
    private: bool
    language: Optional[str] = None
    stars: int
    forks: int
    updated_at: str
    url: str


class GitHubReposResponse(BaseModel):
    """Liste des repositories GitHub"""
    success: bool
    repos: list[GitHubRepoInfo]
    total: int


class IndexRepoRequest(BaseModel):
    """Requête pour indexer un repository dans le Vector Store"""
    repo_owner: str
    repo_name: str
    file_patterns: Optional[list[str]] = ["*.md", "*.py", "*.js", "*.ts", "*.txt"]
    max_file_size_kb: Optional[int] = 500
    
    class Config:
        json_schema_extra = {
            "example": {
                "repo_owner": "Momox007",
                "repo_name": "my-project",
                "file_patterns": ["*.md", "*.py", "*.js"],
                "max_file_size_kb": 500
            }
        }


class IndexRepoResponse(BaseModel):
    """Réponse après indexation d'un repository"""
    success: bool
    message: str
    repo_name: str
    files_indexed: int
    total_bytes: int
    indexed_repo_id: Optional[str] = None


class IndexedRepoStatus(BaseModel):
    """Statut d'un repository indexé"""
    id: str
    repo_owner: str
    repo_name: str
    repo_full_name: str
    status: str  # pending, indexing, completed, failed, removed
    files_indexed: int
    total_bytes: int
    error_message: Optional[str] = None
    indexed_at: Optional[str] = None
    last_updated: str
    created_at: str


class IndexedReposListResponse(BaseModel):
    """Liste des repositories indexés"""
    success: bool
    indexed_repos: list[IndexedRepoStatus]
    total: int


# ============================================================================
# MODÈLES POUR L'ENDPOINT CV DATA (Microservice CV Generator)
# ============================================================================

class JobOffer(BaseModel):
    """Modèle pour une offre d'emploi"""
    company: str
    title: str
    required_skills: list[str]
    missions: list[str]
    description: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "company": "VINCI",
                "title": "Architecte IA",
                "required_skills": ["Python", "Azure AI Studio", "Machine Learning"],
                "missions": ["Concevoir des solutions IA", "Piloter des projets"],
                "description": "Nous recherchons un architecte IA expérimenté..."
            }
        }


class MatchedSkill(BaseModel):
    """Compétence matchée avec l'offre"""
    skill: str
    level: Optional[str] = None
    years: Optional[int] = None
    match_score: Optional[float] = None
    evidence: Optional[str] = None  # Preuve/contexte de la compétence


class RelevantExperience(BaseModel):
    """Expérience pertinente pour l'offre"""
    company: str
    role: str
    duration: str
    highlights: list[str]
    relevance_score: Optional[float] = None


class RelevantProject(BaseModel):
    """Projet pertinent pour l'offre"""
    name: str
    description: Optional[str] = None
    technologies: list[str]
    impact: Optional[str] = None
    relevance_score: Optional[float] = None


class CVDataRequest(BaseModel):
    """Requête pour obtenir les données CV d'un utilisateur"""
    user_id: str
    job_offer: JobOffer
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "abc-123-def-456",
                "job_offer": {
                    "company": "VINCI",
                    "title": "Architecte IA",
                    "required_skills": ["Python", "Azure AI Studio", "Machine Learning"],
                    "missions": ["Concevoir des solutions IA", "Piloter des projets"],
                    "description": "Nous recherchons un architecte IA expérimenté..."
                }
            }
        }


class CVDataResponse(BaseModel):
    """Réponse avec les données CV structurées pour génération"""
    success: bool
    profile: dict  # Informations de base (nom, email, résumé)
    matched_skills: list[MatchedSkill]
    relevant_experiences: list[RelevantExperience]
    relevant_projects: list[RelevantProject]
    education: list[dict]
    certifications: list[dict]
    recommendations: Optional[str] = None  # Synthèse de l'IA sur le match
    timestamp: str
    error: Optional[str] = None


# ============================================================================
# MODÈLES POUR LE SYSTÈME DE MÉMOIRE UTILISATEUR
# ============================================================================

class MemoryBase(BaseModel):
    """Modèle de base pour une mémoire utilisateur"""
    content: str
    category_primary: str  # career_aspiration, work_preference, salary_expectation, etc.
    is_career_aspiration: bool = False
    is_work_preference: bool = False
    importance_score: int = 5  # 1-10
    confidence_score: float = 0.80  # 0.00-1.00
    source: str = "chat"  # chat, profile, cv, manual
    tags: Optional[list[str]] = None


class MemoryCreate(MemoryBase):
    """Modèle pour créer une nouvelle mémoire"""
    user_id: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "abc-123-def-456",
                "content": "Je souhaite devenir architecte cloud spécialisé Azure",
                "category_primary": "career_aspiration",
                "is_career_aspiration": True,
                "importance_score": 9,
                "confidence_score": 0.95,
                "source": "chat",
                "tags": ["azure", "cloud", "architecture"]
            }
        }


class MemoryUpdate(BaseModel):
    """Modèle pour mettre à jour une mémoire existante"""
    content: Optional[str] = None
    category_primary: Optional[str] = None
    is_career_aspiration: Optional[bool] = None
    is_work_preference: Optional[bool] = None
    importance_score: Optional[int] = None
    confidence_score: Optional[float] = None
    tags: Optional[list[str]] = None


class MemoryResponse(BaseModel):
    """Réponse avec une mémoire utilisateur"""
    memory_id: str
    user_id: str
    content: str
    category_primary: str
    is_career_aspiration: bool
    is_work_preference: bool
    importance_score: int
    confidence_score: float
    source: str
    tags: Optional[list[str]] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class MemorySearchRequest(BaseModel):
    """Requête pour rechercher des mémoires"""
    user_id: str
    query: Optional[str] = None  # Recherche textuelle
    category: Optional[str] = None
    min_importance: Optional[int] = None
    tags: Optional[list[str]] = None
    limit: int = 10
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "abc-123-def-456",
                "query": "azure cloud",
                "category": "career_aspiration",
                "min_importance": 7,
                "limit": 10
            }
        }


class MemorySearchResponse(BaseModel):
    """Réponse avec résultats de recherche de mémoires"""
    success: bool
    memories: list[MemoryResponse]
    total: int
    timestamp: str


class UserContextResponse(BaseModel):
    """Réponse avec le contexte utilisateur complet pour microservices"""
    user_id: str
    email: str
    career_aspirations: list[MemoryResponse]
    work_preferences: list[MemoryResponse]
    salary_expectations: list[MemoryResponse]
    skills: list[MemoryResponse]
    location_preferences: list[MemoryResponse]
    all_memories_count: int
    last_updated: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "abc-123-def-456",
                "email": "user@example.com",
                "career_aspirations": [
                    {
                        "memory_id": "mem-001",
                        "user_id": "abc-123",
                        "content": "Devenir architecte cloud Azure",
                        "category_primary": "career_aspiration",
                        "importance_score": 9,
                        "confidence_score": 0.95,
                        "source": "chat",
                        "tags": ["azure", "cloud"],
                        "created_at": "2025-11-16T10:00:00Z",
                        "updated_at": "2025-11-16T10:00:00Z"
                    }
                ],
                "work_preferences": [],
                "salary_expectations": [],
                "skills": [],
                "location_preferences": [],
                "all_memories_count": 15,
                "last_updated": "2025-11-16T10:00:00Z"
            }
        }


# ============================================================================
# MODÈLE POUR L'ENDPOINT UNIFIÉ MICROSERVICES
# ============================================================================

class UnifiedUserDataRequest(BaseModel):
    """
    Requête pour récupérer TOUTES les données utilisateur en une seule fois
    Combine CV data + mémoires (aspirations, préférences, etc.)
    """
    user_id: str
    job_offer: Optional[JobOffer] = None  # Optionnel pour matcher avec une offre
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "abc-123-def-456",
                "job_offer": {
                    "company": "VINCI",
                    "title": "Architecte IA",
                    "required_skills": ["Python", "Azure AI", "ML"],
                    "missions": ["Concevoir des solutions IA"],
                    "description": "Nous recherchons un architecte IA..."
                }
            }
        }


class UnifiedUserDataResponse(BaseModel):
    """
    Réponse unifiée avec TOUTES les données utilisateur pour microservices
    Endpoint unique pour simplifier l'intégration
    """
    success: bool
    user_id: str
    email: str
    
    # Données CV (si job_offer fourni et CV uploadé)
    cv_data: Optional[Dict[str, Any]] = None  # Profile, skills, experiences, projects...
    
    # Mémoires utilisateur (toujours présentes si elles existent)
    career_aspirations: list[MemoryResponse]
    work_preferences: list[MemoryResponse]
    salary_expectations: list[MemoryResponse]
    location_preferences: list[MemoryResponse]
    other_memories: list[MemoryResponse]
    
    # Statistiques
    total_memories: int
    has_cv: bool
    has_github: bool
    vector_store_id: Optional[str] = None
    
    # Métadonnées
    timestamp: str
    error: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "user_id": "abc-123-def-456",
                "email": "user@example.com",
                "cv_data": {
                    "profile": {"name": "John Doe", "title": "Architecte Cloud"},
                    "matched_skills": [{"skill": "Python", "match": True, "level": "Expert"}],
                    "relevant_experiences": [],
                    "relevant_projects": [],
                    "education": [],
                    "certifications": []
                },
                "career_aspirations": [
                    {
                        "memory_id": "mem-001",
                        "content": "Devenir architecte cloud Azure",
                        "importance_score": 9
                    }
                ],
                "work_preferences": [
                    {
                        "memory_id": "mem-002",
                        "content": "Télétravail 4 jours/semaine",
                        "importance_score": 8
                    }
                ],
                "salary_expectations": [],
                "location_preferences": [],
                "other_memories": [],
                "total_memories": 15,
                "has_cv": True,
                "has_github": False,
                "vector_store_id": "vs_abc123",
                "timestamp": "2025-11-17T15:30:00Z"
            }
        }
