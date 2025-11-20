"""
Backend d'authentification utilisant FastAPI et Supabase
Ce module fournit des endpoints pour l'inscription, la connexion et la gestion des utilisateurs
"""

from fastapi import FastAPI, HTTPException, status, Depends, Header, UploadFile, File, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr
from supabase import create_client, Client
from typing import Optional, Annotated, List
from datetime import datetime
from loguru import logger
import os
import tempfile
import shutil
import httpx
import json
import uuid
from dotenv import load_dotenv
from openai import OpenAI
from openai.types.responses import ResponseTextDeltaEvent

# Importer nos modèles et services
from models import (
    UserProfile, 
    VectorStoreInfo, 
    VectorStoreCreate, 
    VectorStoreResponse,
    FileUploadResponse,
    VectorStoreFilesResponse,
    VectorStoreFileInfo,
    AgentChatRequest,
    AgentChatResponse,
    SessionInfo,
    UserInfoResponse,
    MicroserviceQueryRequest,
    MicroserviceQueryResponse,
    GitHubAuthResponse,
    GitHubCallbackResponse,
    GitHubIntegrationInfo,
    GitHubReposResponse,
    GitHubRepoInfo,
    IndexRepoRequest,
    IndexRepoResponse,
    IndexedRepoStatus,
    IndexedReposListResponse,
    CVDataRequest,
    CVDataResponse,
    JobOffer,
    MatchedSkill,
    RelevantExperience,
    RelevantProject,
    MemoryCreate,
    MemoryUpdate,
    MemoryResponse,
    MemorySearchRequest,
    MemorySearchResponse,
    UserContextResponse,
    UnifiedUserDataRequest,
    UnifiedUserDataResponse,
    UserProfileUpdate
)
from database import DatabaseService
from vector_store_service import VectorStoreService
from agent_service import AgentService, UserContext, create_memory_manager_agent
from github_service import GitHubService
from memory_service import MemoryService
from repo_indexing_service import RepoIndexingService

# Charger les variables d'environnement
load_dotenv()

# Configuration de l'application FastAPI
app = FastAPI(
    title="API d'Authentification",
    description="API pour l'inscription et la connexion des utilisateurs avec Supabase",
    version="1.0.0"
)

# Configuration CORS pour permettre les requêtes depuis le frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],  # En production, spécifier les origines exactes
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialisation du client Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Les variables d'environnement SUPABASE_URL et SUPABASE_ANON_KEY doivent être définies")

if not OPENAI_API_KEY:
    raise ValueError("La variable d'environnement OPENAI_API_KEY doit être définie")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
supabase_admin: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY) if SUPABASE_SERVICE_KEY else None
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# Initialiser le service de base de données avec le client admin pour éviter les problèmes RLS
db_service = DatabaseService(supabase_admin if SUPABASE_SERVICE_KEY else supabase)

# Initialiser le service de vector stores
vector_store_service = VectorStoreService(openai_client)

# Initialiser le service d'agents IA
agent_service = AgentService()

# Initialiser le service GitHub
github_service = GitHubService(supabase_admin if SUPABASE_SERVICE_KEY else supabase)

# Initialiser le service de mémoires utilisateur
memory_service = MemoryService(supabase_admin if SUPABASE_SERVICE_KEY else supabase)

# Initialiser le service d'indexation de repositories
repo_indexing_service = RepoIndexingService(supabase_admin if SUPABASE_SERVICE_KEY else supabase)


# Modèles Pydantic pour la validation des données
class SignupRequest(BaseModel):
    """Modèle pour la requête d'inscription"""
    email: EmailStr
    password: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "motdepasse123"
            }
        }


class LoginRequest(BaseModel):
    """Modèle pour la requête de connexion"""
    email: EmailStr
    password: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "motdepasse123"
            }
        }


class AuthResponse(BaseModel):
    """Modèle pour la réponse d'authentification"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict


# Endpoints de l'API

@app.get("/")
async def root():
    """
    Endpoint racine pour vérifier que l'API fonctionne
    """
    return {
        "message": "API d'Authentification",
        "status": "running",
        "endpoints": {
            "signup": "/auth/signup",
            "login": "/auth/login",
            "health": "/health"
        }
    }


@app.get("/health")
async def health_check():
    """
    Endpoint de santé pour vérifier l'état de l'API et de la connexion Supabase
    """
    try:
        # Tester la connexion à Supabase
        # Note: Cette opération est rapide et ne nécessite pas d'authentification
        supabase.auth.get_session()
        return {
            "status": "healthy",
            "supabase": "connected"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "supabase": "disconnected",
            "error": str(e)
        }


@app.post("/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(request: SignupRequest):
    """
    Inscription d'un nouvel utilisateur
    
    Args:
        request: Objet contenant l'email et le mot de passe
        
    Returns:
        AuthResponse: Token d'accès et informations utilisateur
        
    Raises:
        HTTPException: Si l'inscription échoue
    """
    try:
        # Validation du mot de passe
        if len(request.password) < 6:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le mot de passe doit contenir au moins 6 caractères"
            )
        
        # Créer un nouvel utilisateur avec Supabase
        response = supabase.auth.sign_up({
            "email": request.email,
            "password": request.password
        })
        
        # Vérifier si l'utilisateur a été créé
        if not response.user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Impossible de créer l'utilisateur. L'email existe peut-être déjà."
            )
        
        return AuthResponse(
            access_token=response.session.access_token if response.session else "",
            user={
                "id": response.user.id,
                "email": response.user.email,
                "created_at": str(response.user.created_at)
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'inscription: {str(e)}"
        )


@app.post("/auth/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """
    Connexion d'un utilisateur existant avec création lazy du vector store
    
    Args:
        request: Objet contenant l'email et le mot de passe
        
    Returns:
        AuthResponse: Token d'accès et informations utilisateur
        
    Raises:
        HTTPException: Si la connexion échoue
    """
    try:
        # Authentifier l'utilisateur avec Supabase
        response = supabase.auth.sign_in_with_password({
            "email": request.email,
            "password": request.password
        })
        
        # Vérifier si la connexion a réussi
        if not response.user or not response.session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email ou mot de passe incorrect"
            )
        
        # Vérifier si l'utilisateur a déjà un vector store (création lazy)
        user_id = response.user.id
        user_email = response.user.email
        
        existing_vs_id = await db_service.get_vector_store_id(user_id)
        
        # Si pas de vector store, le créer automatiquement
        if not existing_vs_id:
            try:
                # Créer le vector store via le service
                vector_store_info = await vector_store_service.create_vector_store(
                    user_id=user_id,
                    user_email=user_email
                )
                
                if vector_store_info:
                    # Sauvegarder le vector_store_id dans la base de données
                    await db_service.update_vector_store_id(
                        user_id,
                        vector_store_info["id"]
                    )
                    print(f"✅ Vector store créé pour {user_email}: {vector_store_info['id']}")
                else:
                    # Log l'erreur mais ne bloque pas la connexion
                    print(f"⚠️ Impossible de créer le vector store pour {user_email}, création différée")
            
            except Exception as vs_error:
                # Ne pas bloquer la connexion si la création du vector store échoue
                print(f"⚠️ Erreur lors de la création du vector store: {str(vs_error)}")
        
        return AuthResponse(
            access_token=response.session.access_token,
            refresh_token=response.session.refresh_token,
            user={
                "id": response.user.id,
                "email": response.user.email,
                "created_at": str(response.user.created_at),
                "has_vector_store": existing_vs_id is not None or vector_store_info is not None
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la connexion: {str(e)}"
        )


@app.post("/auth/logout")
async def logout():
    """
    Déconnexion de l'utilisateur
    Note: La déconnexion côté client se fait en supprimant le token
    """
    try:
        # Déconnexion côté Supabase
        supabase.auth.sign_out()
        return {"message": "Déconnexion réussie"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la déconnexion: {str(e)}"
        )


class RefreshTokenRequest(BaseModel):
    """Modèle pour la requête de rafraîchissement du token"""
    refresh_token: str


@app.post("/auth/refresh", response_model=AuthResponse)
async def refresh_token(request: RefreshTokenRequest):
    """
    Rafraîchit le token d'accès en utilisant le refresh token
    
    Args:
        request: Objet contenant le refresh_token
        
    Returns:
        AuthResponse: Nouveaux access_token et refresh_token
        
    Raises:
        HTTPException: Si le refresh échoue
    """
    try:
        # Rafraîchir la session avec Supabase
        response = supabase.auth.refresh_session(request.refresh_token)
        
        if not response.user or not response.session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token invalide ou expiré"
            )
        
        # Récupérer le vector_store_id de l'utilisateur
        existing_vs_id = await db_service.get_vector_store_id(response.user.id)
        
        return AuthResponse(
            access_token=response.session.access_token,
            refresh_token=response.session.refresh_token,
            user={
                "id": response.user.id,
                "email": response.user.email,
                "created_at": str(response.user.created_at),
                "has_vector_store": existing_vs_id is not None
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Erreur lors du rafraîchissement du token: {str(e)}"
        )


# ============================================================================
# FONCTIONS UTILITAIRES - Authentification
# ============================================================================

async def get_current_user(authorization: Annotated[str | None, Header()] = None) -> dict:
    """
    Récupère l'utilisateur actuel à partir du token JWT
    
    Args:
        authorization: Header Authorization avec le token Bearer
        
    Returns:
        Dict contenant les infos de l'utilisateur
        
    Raises:
        HTTPException: Si le token est invalide ou manquant
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token d'authentification manquant"
        )
    
    try:
        # Extraire le token du header "Bearer <token>"
        token = authorization.replace("Bearer ", "")
        
        # Vérifier le token avec Supabase
        user = supabase.auth.get_user(token)
        
        if not user or not user.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalide ou expiré"
            )
        
        return {
            "id": user.user.id,
            "email": user.user.email
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Erreur d'authentification: {str(e)}"
        )


# ============================================================================
# ENDPOINTS - Gestion des Vector Stores
# ============================================================================

@app.get("/user/profile", response_model=UserProfile)
async def get_user_profile(current_user: dict = Depends(get_current_user)):
    """
    Récupère le profil de l'utilisateur connecté
    
    Returns:
        UserProfile: Profil complet de l'utilisateur avec son vector_store_id
    """
    try:
        profile = await db_service.get_user_profile(current_user["id"])
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Profil utilisateur non trouvé"
            )
        
        return profile
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération du profil: {str(e)}"
        )

@app.patch("/user/profile", response_model=UserProfile)
async def update_current_user_profile(
    profile_update: UserProfileUpdate = Body(...),
    current_user: dict = Depends(get_current_user),
):
    updated_profile = await db_service.update_user_profile(current_user["id"], profile_update)
    if not updated_profile:
        raise HTTPException(status_code=404, detail="User not found")
    return updated_profile

@app.put("/user/profile", response_model=UserProfile)
async def update_user_profile(
    profile_data: UserProfileUpdate, # Pydantic model for validation
    current_user: dict = Depends(get_current_user)
):
    """
    Met à jour le profil (y compris les paramètres) de l'utilisateur connecté.
    """
    try:
        user_id = current_user["id"]
        
        # Use the existing database service to perform the update
        updated_profile = await db_service.update_user_profile(user_id, profile_data)
        
        if not updated_profile:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="La mise à jour du profil a échoué."
            )
        
        logger.info(f"User profile updated for user_id: {user_id}")
        return updated_profile
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating profile for user {current_user['id']}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur interne lors de la mise à jour du profil: {str(e)}"
        )

@app.delete("/user", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_account(current_user: dict = Depends(get_current_user)):
    """
    Supprime de manière permanente le compte de l'utilisateur connecté.
    Cette action est irréversible.
    """
    user_id = current_user["id"]
    
    if not supabase_admin:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="La suppression de compte n'est pas configurée sur le serveur."
        )
        
    try:
        supabase_admin.auth.admin.delete_user(user_id)
        
        logger.info(f"User account deleted successfully for user_id: {user_id}")
        return
        
    except Exception as e:
        logger.error(f"Failed to delete account for user {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la suppression du compte: {str(e)}"
        )

@app.get("/vectorstore/info", response_model=VectorStoreInfo)
async def get_vector_store_info(current_user: dict = Depends(get_current_user)):
    """
    Récupère les informations du vector store de l'utilisateur
    
    Returns:
        VectorStoreInfo: Informations sur le vector store
    """
    try:
        info = await db_service.get_vector_store_info(current_user["id"])
        
        if not info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Informations utilisateur non trouvées"
            )
        
        return info
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération des informations: {str(e)}"
        )


@app.get("/vectorstore/status")
async def get_vector_store_status(current_user: dict = Depends(get_current_user)):
    """
    Vérifie le statut du vector store de l'utilisateur
    Crée le vector store s'il n'existe pas encore (création lazy)
    
    Returns:
        Dict avec le statut et les informations du vector store
    """
    try:
        # Vérifier si l'utilisateur a un vector_store_id
        vs_id = await db_service.get_vector_store_id(current_user["id"])
        
        if not vs_id:
            # Créer le vector store automatiquement
            vector_store_info = await vector_store_service.create_vector_store(
                user_id=current_user["id"],
                user_email=current_user["email"]
            )
            
            if not vector_store_info:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Impossible de créer le vector store"
                )
            
            # Sauvegarder le vector_store_id
            await db_service.update_vector_store_id(
                current_user["id"],
                vector_store_info["id"]
            )
            
            return {
                "exists": True,
                "vector_store_id": vector_store_info["id"],
                "status": vector_store_info["status"],
                "created": True,
                "message": "Vector store créé avec succès"
            }
        
        # Récupérer les infos du vector store existant
        vs_details = await vector_store_service.get_vector_store(vs_id)
        
        if not vs_details:
            return {
                "exists": False,
                "vector_store_id": vs_id,
                "status": "unknown",
                "message": "Vector store introuvable sur OpenAI"
            }
        
        return {
            "exists": True,
            "vector_store_id": vs_id,
            "status": vs_details["status"],
            "file_count": vs_details["file_counts"].get("total", 0),
            "usage_bytes": vs_details.get("usage_bytes", 0),
            "created": False,
            "message": "Vector store existant"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la vérification du statut: {str(e)}"
        )


@app.post("/vectorstore/create", response_model=VectorStoreResponse)
async def create_or_get_vector_store(
    request: VectorStoreCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Crée un vector store OpenAI pour l'utilisateur ou retourne celui existant
    
    Args:
        request: Paramètres de création (nom du vector store)
        current_user: Utilisateur actuel (injecté par Depends)
        
    Returns:
        VectorStoreResponse: Informations sur le vector store créé/récupéré
    """
    try:
        # Vérifier si l'utilisateur a déjà un vector store
        existing_vs_id = await db_service.get_vector_store_id(current_user["id"])
        
        if existing_vs_id:
            return VectorStoreResponse(
                vector_store_id=existing_vs_id,
                user_id=current_user["id"],
                email=current_user["email"],
                message="Vector store existant récupéré"
            )
        
        # Créer un nouveau vector store via le service
        vector_store_info = await vector_store_service.create_vector_store(
            user_id=current_user["id"],
            user_email=current_user["email"],
            name=request.name
        )
        
        if not vector_store_info:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Impossible de créer le vector store sur OpenAI"
            )
        
        # Sauvegarder le vector_store_id dans la base de données
        updated_user = await db_service.update_vector_store_id(
            current_user["id"],
            vector_store_info["id"]
        )
        
        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Impossible de sauvegarder le vector_store_id"
            )
        
        return VectorStoreResponse(
            vector_store_id=vector_store_info["id"],
            user_id=current_user["id"],
            email=current_user["email"],
            message="Nouveau vector store créé avec succès"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la création du vector store: {str(e)}"
        )


@app.get("/vectorstore/id")
async def get_vector_store_id(current_user: dict = Depends(get_current_user)):
    """
    Récupère uniquement le vector_store_id de l'utilisateur
    
    Returns:
        Dict avec le vector_store_id
    """
    try:
        vs_id = await db_service.get_vector_store_id(current_user["id"])
        
        if not vs_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucun vector store trouvé. Créez-en un avec POST /vectorstore/create"
            )
        
        return {
            "vector_store_id": vs_id,
            "user_id": current_user["id"]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération du vector_store_id: {str(e)}"
        )


# ============================================================================
# ENDPOINTS - Gestion des fichiers dans le Vector Store
# ============================================================================

@app.post("/vectorstore/upload", response_model=FileUploadResponse)
async def upload_file_to_vector_store(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload un fichier vers le vector store de l'utilisateur
    
    Le fichier sera :
    1. Sauvegardé dans Supabase Storage (bucket 'knowledge')
    2. Uploadé vers OpenAI
    3. Ajouté au vector store de l'utilisateur
    
    Args:
        file: Fichier à uploader
        current_user: Utilisateur authentifié
        
    Returns:
        FileUploadResponse: Informations sur le fichier uploadé
    """
    try:
        # 1. Vérifier que l'utilisateur a un vector store
        vector_store_id = await db_service.get_vector_store_id(current_user["id"])
        
        if not vector_store_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucun vector store trouvé. Connectez-vous d'abord pour en créer un."
            )
        
        # 2. Valider le type de fichier
        allowed_extensions = {".pdf", ".txt", ".md", ".doc", ".docx", ".csv", ".json"}
        file_extension = os.path.splitext(file.filename)[1].lower()
        
        if file_extension not in allowed_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Type de fichier non supporté. Extensions autorisées: {', '.join(allowed_extensions)}"
            )
        
        # 3. Valider la taille du fichier (max 10MB)
        max_size = 10 * 1024 * 1024  # 10MB
        file_content = await file.read()
        
        if len(file_content) > max_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Fichier trop volumineux. Taille maximale: 10MB"
            )
        
        # 4. Créer un fichier temporaire pour OpenAI
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
            temp_file.write(file_content)
            temp_file_path = temp_file.name
        
        try:
            # 5. Upload directement vers OpenAI et ajout au vector store
            file_info = await vector_store_service.upload_file_to_vector_store(
                file_path=temp_file_path,
                vector_store_id=vector_store_id,
                filename=file.filename
            )
            
            if not file_info:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Erreur lors de l'ajout du fichier au vector store"
                )
            
            return FileUploadResponse(
                file_id=file_info["file_id"],
                filename=file.filename,
                vector_store_id=vector_store_id,
                status=file_info["status"],
                message="Fichier uploadé et ajouté au vector store avec succès",
                bytes=len(file_content)
            )
            
        finally:
            # 6. Nettoyer le fichier temporaire
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'upload du fichier: {str(e)}"
        )


@app.get("/vectorstore/files", response_model=VectorStoreFilesResponse)
async def list_vector_store_files(current_user: dict = Depends(get_current_user)):
    """
    Liste tous les fichiers dans le vector store de l'utilisateur
    
    Returns:
        VectorStoreFilesResponse: Liste des fichiers
    """
    try:
        # Récupérer le vector_store_id
        vector_store_id = await db_service.get_vector_store_id(current_user["id"])
        
        if not vector_store_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucun vector store trouvé"
            )
        
        # Lister les fichiers
        files_info = await vector_store_service.list_vector_store_files(
            vector_store_id=vector_store_id,
            limit=100
        )
        
        if not files_info:
            return VectorStoreFilesResponse(
                vector_store_id=vector_store_id,
                files=[],
                total=0
            )
        
        # Convertir en modèles Pydantic
        files = [
            VectorStoreFileInfo(
                id=f["id"],
                filename=f.get("filename", "Unknown"),
                status=f["status"],
                created_at=f["created_at"],
                usage_bytes=None
            )
            for f in files_info["files"]
        ]
        
        return VectorStoreFilesResponse(
            vector_store_id=vector_store_id,
            files=files,
            total=files_info["total"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération des fichiers: {str(e)}"
        )


@app.get("/vectorstore/files/{file_id}/content")
async def get_file_content(
    file_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Récupère le contenu d'un fichier du vector store
    
    Args:
        file_id: ID du fichier OpenAI
        current_user: Utilisateur authentifié
        
    Returns:
        Contenu du fichier en texte brut
    """
    try:
        # Télécharger le fichier depuis OpenAI
        file_content = openai_client.files.content(file_id)
        content_text = file_content.read().decode('utf-8')
        
        return {
            "file_id": file_id,
            "content": content_text
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération du contenu: {str(e)}"
        )


@app.delete("/vectorstore/files/{file_id}")
async def delete_file_from_vector_store(
    file_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Supprime un fichier du vector store
    
    Args:
        file_id: ID du fichier à supprimer
        current_user: Utilisateur authentifié
        
    Returns:
        Message de confirmation
    """
    try:
        # Récupérer le vector_store_id
        vector_store_id = await db_service.get_vector_store_id(current_user["id"])
        
        if not vector_store_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucun vector store trouvé"
            )
        
        # Supprimer le fichier du vector store
        success = await vector_store_service.delete_vector_store_file(
            vector_store_id=vector_store_id,
            file_id=file_id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erreur lors de la suppression du fichier"
            )
        
        return {
            "message": "Fichier supprimé avec succès",
            "file_id": file_id,
            "vector_store_id": vector_store_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la suppression du fichier: {str(e)}"
        )


# ============================================================================
# ENDPOINTS POUR LES AGENTS IA
# ============================================================================

@app.post("/agents/chat", response_model=AgentChatResponse)
async def chat_with_agent(
    request: AgentChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Chat avec un agent IA qui utilise le vector store comme base de connaissances
    
    Args:
        request: Requête contenant la question et les paramètres de l'agent
        current_user: Utilisateur authentifié
        
    Returns:
        Réponse de l'agent
    """
    try:
        # Récupérer le vector_store_id de l'utilisateur
        vector_store_id = await db_service.get_vector_store_id(current_user["id"])
        
        if not vector_store_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucun vector store trouvé. Veuillez d'abord uploader des documents."
            )
        
        # Créer le contexte utilisateur
        context = UserContext(
            user_id=current_user["id"],
            email=current_user.get("email", ""),
            vector_store_id=vector_store_id,
            session_id=request.session_id
        )
        
        # Créer l'agent approprié selon le type demandé
        if request.agent_type == "knowledge_assistant":
            agent = agent_service.create_knowledge_assistant(
                vector_store_id=vector_store_id,
                instructions=request.custom_instructions,
                max_results=request.max_results or 5
            )
        elif request.agent_type == "research_specialist":
            agent = agent_service.create_research_specialist(
                vector_store_id=vector_store_id
            )
        elif request.agent_type == "multi_agent":
            agent = agent_service.create_multi_agent_system(
                vector_store_id=vector_store_id
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Type d'agent inconnu: {request.agent_type}"
            )
        
        # Exécuter l'agent
        result = await agent_service.run_agent(
            agent=agent,
            query=request.query,
            context=context,
            session_id=request.session_id
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Erreur lors de l'exécution de l'agent")
            )
        
        return AgentChatResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors du chat avec l'agent: {str(e)}"
        )


@app.post("/agents/stream")
async def stream_chat_with_agent(
    request: AgentChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Chat en streaming avec un agent IA
    
    Args:
        request: Requête contenant la question et les paramètres de l'agent
        current_user: Utilisateur authentifié
        
    Returns:
        Stream de réponses de l'agent
    """
    from fastapi.responses import StreamingResponse
    import json
    
    try:
        # Récupérer le vector_store_id de l'utilisateur
        vector_store_id = await db_service.get_vector_store_id(current_user["id"])
        
        if not vector_store_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucun vector store trouvé. Veuillez d'abord uploader des documents."
            )
        
        # Créer le contexte utilisateur
        context = UserContext(
            user_id=current_user["id"],
            email=current_user.get("email", ""),
            vector_store_id=vector_store_id,
            session_id=request.session_id
        )
        
        # Créer l'agent approprié
        if request.agent_type == "knowledge_assistant":
            agent = agent_service.create_knowledge_assistant(
                vector_store_id=vector_store_id,
                instructions=request.custom_instructions,
                max_results=request.max_results or 5
            )
        elif request.agent_type == "research_specialist":
            agent = agent_service.create_research_specialist(
                vector_store_id=vector_store_id
            )
        elif request.agent_type == "multi_agent":
            agent = agent_service.create_multi_agent_system(
                vector_store_id=vector_store_id
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Type d'agent inconnu: {request.agent_type}"
            )
        
        # Fonction génératrice pour le streaming
        async def generate():
            try:
                async for chunk in agent_service.stream_agent(
                    agent=agent,
                    query=request.query,
                    context=context,
                    session_id=request.session_id
                ):
                    yield f"data: {json.dumps(chunk)}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
        
        return StreamingResponse(
            generate(),
            media_type="text/event-stream"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors du streaming: {str(e)}"
        )


@app.delete("/agents/sessions/{session_id}")
async def clear_agent_session(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Efface une session de conversation avec un agent
    
    Args:
        session_id: ID de la session à effacer
        current_user: Utilisateur authentifié
        
    Returns:
        Message de confirmation
    """
    try:
        success = agent_service.clear_session(session_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session {session_id} introuvable"
            )
        
        return {
            "message": "Session effacée avec succès",
            "session_id": session_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'effacement de la session: {str(e)}"
        )


@app.get("/agents/sessions/stats")
async def get_sessions_stats(
    current_user: dict = Depends(get_current_user)
):
    """
    Obtient les statistiques des sessions actives
    
    Args:
        current_user: Utilisateur authentifié
        
    Returns:
        Statistiques des sessions
    """
    try:
        session_count = agent_service.get_session_count()
        
        return {
            "active_sessions": session_count,
            "user_id": current_user["id"]
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération des statistiques: {str(e)}"
        )


# ============================================================================
# ENDPOINTS POUR LES AUTRES MICROSERVICES (Inter-services)
# ============================================================================

@app.get("/api/v1/users/{user_id}/info", response_model=UserInfoResponse)
async def get_user_info_for_microservices(user_id: str):
    """
    🔗 ENDPOINT MICROSERVICES
    Récupère les informations d'un utilisateur pour les autres microservices
    
    Usage depuis un autre microservice:
    ```python
    response = requests.get(f"http://knowledge-base:8000/api/v1/users/{user_id}/info")
    user_info = response.json()
    ```
    
    Args:
        user_id: ID de l'utilisateur à rechercher
        
    Returns:
        UserInfoResponse: Informations complètes de l'utilisateur
    """
    try:
        # Récupérer le profil utilisateur
        profile = await db_service.get_user_profile(user_id)
        
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur {user_id} non trouvé"
            )
        
        # Compter les documents dans le vector store
        document_count = 0
        has_documents = False
        
        if profile.vector_store_id:
            files_info = await vector_store_service.list_vector_store_files(
                vector_store_id=profile.vector_store_id,
                limit=100
            )
            if files_info:
                document_count = files_info["total"]
                has_documents = document_count > 0
        
        return UserInfoResponse(
            user_id=profile.id,
            email=profile.email,
            vector_store_id=profile.vector_store_id,
            has_documents=has_documents,
            document_count=document_count,
            created_at=profile.created_at.isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération des infos utilisateur: {str(e)}"
        )


@app.post("/api/v1/sync-users")
async def sync_auth_users_to_db():
    """
    🔧 ENDPOINT TEMPORAIRE DE SYNCHRONISATION
    Synchronise manuellement les utilisateurs de Auth vers la table users
    
    À utiliser une fois pour corriger le problème de synchronisation
    """
    try:
        if not supabase_admin:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="SUPABASE_SERVICE_ROLE_KEY non configurée"
            )
        
        # Récupérer tous les utilisateurs depuis Auth avec le client admin
        auth_response = supabase_admin.auth.admin.list_users()
        
        synced_count = 0
        errors = []
        
        for auth_user in auth_response:
            try:
                # Créer l'utilisateur dans la table users
                await db_service.create_user(
                    user_id=auth_user.id,
                    email=auth_user.email
                )
                synced_count += 1
            except Exception as e:
                errors.append(f"Erreur pour {auth_user.email}: {str(e)}")
        
        return {
            "success": True,
            "synced_count": synced_count,
            "total_auth_users": len(auth_response),
            "errors": errors if errors else None
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la synchronisation: {str(e)}"
        )


@app.post("/api/v1/query", response_model=MicroserviceQueryResponse)
async def query_knowledge_base_for_microservices(request: MicroserviceQueryRequest):
    """
    🔗 ENDPOINT MICROSERVICES
    Interroge la base de connaissances d'un utilisateur depuis un autre microservice
    
    Usage depuis un autre microservice:
    ```python
    response = requests.post(
        "http://knowledge-base:8000/api/v1/query",
        json={
            "user_id": "abc123",
            "query": "Quelles sont mes compétences ?",
            "agent_type": "knowledge_assistant"
        }
    )
    result = response.json()
    answer = result["answer"]
    ```
    
    Args:
        request: Requête contenant user_id et query
        
    Returns:
        MicroserviceQueryResponse: Réponse de l'agent avec l'information demandée
    """
    try:
        # 1. Vérifier que l'utilisateur existe
        profile = await db_service.get_user_profile(request.user_id)
        
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur {request.user_id} non trouvé"
            )
        
        # 2. Vérifier que l'utilisateur a un vector store
        if not profile.vector_store_id:
            return MicroserviceQueryResponse(
                success=False,
                answer="",
                user_id=request.user_id,
                timestamp=datetime.utcnow().isoformat(),
                error="Aucune base de connaissances trouvée pour cet utilisateur"
            )
        
        # 3. Créer le contexte utilisateur
        context = UserContext(
            user_id=request.user_id,
            email=profile.email,
            vector_store_id=profile.vector_store_id
        )
        
        # 4. Créer l'agent approprié
        if request.agent_type == "knowledge_assistant":
            agent = agent_service.create_knowledge_assistant(
                vector_store_id=profile.vector_store_id,
                max_results=request.max_results or 5
            )
        elif request.agent_type == "research_specialist":
            agent = agent_service.create_research_specialist(
                vector_store_id=profile.vector_store_id
            )
        else:
            agent = agent_service.create_knowledge_assistant(
                vector_store_id=profile.vector_store_id,
                max_results=request.max_results or 5
            )
        
        # 5. Exécuter l'agent
        result = await agent_service.run_agent(
            agent=agent,
            query=request.query,
            context=context
        )
        
        if not result.get("success"):
            return MicroserviceQueryResponse(
                success=False,
                answer="",
                user_id=request.user_id,
                timestamp=datetime.utcnow().isoformat(),
                error=result.get("error", "Erreur lors de l'exécution de l'agent")
            )
        
        # 6. Retourner la réponse formatée pour les microservices
        return MicroserviceQueryResponse(
            success=True,
            answer=result.get("output", ""),
            user_id=request.user_id,
            timestamp=result.get("timestamp", datetime.utcnow().isoformat())
        )
        
    except HTTPException:
        raise
    except Exception as e:
        return MicroserviceQueryResponse(
            success=False,
            answer="",
            user_id=request.user_id,
            timestamp=datetime.utcnow().isoformat(),
            error=f"Erreur lors de la requête: {str(e)}"
        )


# ============================================================================
# FONCTION D'INDEXATION DES FICHIERS GITHUB
# ============================================================================

async def index_repository_files(
    github_service,
    vector_store_service,
    access_token: str,
    repo_owner: str,
    repo_name: str,
    vector_store_id: str,
    file_patterns: List[str],
    max_file_size_kb: int
) -> tuple[int, int]:
    """
    Indexe les fichiers d'un repository GitHub dans le vector store
    
    Args:
        github_service: Instance de GitHubService
        vector_store_service: Instance de VectorStoreService
        access_token: Token d'accès GitHub
        repo_owner: Propriétaire du repository
        repo_name: Nom du repository
        vector_store_id: ID du vector store
        file_patterns: Patterns de fichiers à indexer (ex: ["*.md", "*.py"])
        max_file_size_kb: Taille maximale de fichier en KB
        
    Returns:
        Tuple (files_indexed, total_bytes)
    """
    import fnmatch
    import base64
    
    files_indexed = 0
    total_bytes = 0
    
    try:
        logger.info(f"Début de l'indexation de {repo_owner}/{repo_name}")
        
        # Fonction récursive pour parcourir l'arborescence
        async def process_directory(path: str = ""):
            nonlocal files_indexed, total_bytes
            
            try:
                contents = await github_service.get_repo_contents(
                    access_token, repo_owner, repo_name, path
                )
                
                for item in contents:
                    item_path = item.get("path", "")
                    item_type = item.get("type", "")
                    item_size = item.get("size", 0)
                    
                    # Si c'est un répertoire, descendre récursivement
                    if item_type == "dir":
                        await process_directory(item_path)
                        continue
                    
                    # Si c'est un fichier, vérifier les patterns
                    if item_type == "file":
                        # Vérifier si le fichier correspond aux patterns
                        matches_pattern = any(
                            fnmatch.fnmatch(item_path, pattern) 
                            for pattern in file_patterns
                        )
                        
                        if not matches_pattern:
                            continue
                        
                        # Vérifier la taille
                        if item_size > max_file_size_kb * 1024:
                            logger.warning(f"Fichier {item_path} trop volumineux ({item_size} bytes), ignoré")
                            continue
                        
                        # Télécharger le contenu du fichier
                        try:
                            file_content = await github_service.get_file_content(
                                access_token, repo_owner, repo_name, item_path
                            )
                            
                            # Créer un fichier temporaire
                            import tempfile
                            with tempfile.NamedTemporaryFile(mode='w', suffix=f"_{item_path.split('/')[-1]}", delete=False) as tmp_file:
                                tmp_file.write(file_content)
                                tmp_file_path = tmp_file.name
                            
                            # Uploader dans le vector store
                            try:
                                result = await vector_store_service.upload_file_to_vector_store(
                                    file_path=tmp_file_path,
                                    vector_store_id=vector_store_id,
                                    filename=item_path  # Utiliser le chemin relatif comme nom
                                )
                                
                                if result:
                                    files_indexed += 1
                                    total_bytes += item_size
                                    logger.info(f"✅ Indexé: {item_path} ({item_size} bytes)")
                                
                            finally:
                                # Supprimer le fichier temporaire
                                import os
                                try:
                                    os.unlink(tmp_file_path)
                                except:
                                    pass
                                    
                        except Exception as e:
                            logger.error(f"Erreur lors du traitement de {item_path}: {str(e)}")
                            continue
                            
            except Exception as e:
                logger.error(f"Erreur lors du parcours du répertoire {path}: {str(e)}")
        
        # Démarrer le parcours depuis la racine
        await process_directory("")
        
        logger.info(f"Indexation terminée: {files_indexed} fichiers, {total_bytes} bytes")
        return files_indexed, total_bytes
        
    except Exception as e:
        logger.error(f"Erreur globale lors de l'indexation: {str(e)}")
        raise


# ============================================================================
# ENDPOINTS GITHUB OAUTH INTEGRATION
# ============================================================================

@app.get("/api/v1/github/connect", response_model=GitHubAuthResponse, tags=["GitHub"])
async def connect_github(authorization: str = Header(...)):
    """
    Initier la connexion GitHub OAuth
    
    Génère une URL d'autorisation GitHub pour l'utilisateur
    """
    try:
        # Extraire le token du header
        token = authorization.replace("Bearer ", "")
        
        # Récupérer l'utilisateur depuis le token
        user_response = supabase.auth.get_user(token)
        user_id = user_response.user.id
        
        # Générer l'URL d'autorisation GitHub
        auth_url = github_service.get_authorization_url(user_id)
        state = f"{user_id}:{int(datetime.utcnow().timestamp())}"
        
        return GitHubAuthResponse(
            authorization_url=auth_url,
            state=state
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la connexion GitHub: {str(e)}"
        )


@app.get("/api/v1/github/callback", tags=["GitHub"])
async def github_callback(code: str, state: str):
    """
    Callback GitHub OAuth
    
    Échange le code d'autorisation contre un access token, stocke l'intégration
    et indexe automatiquement les 3 projets phares dans le Vector Store
    """
    try:
        # Extraire user_id du state
        user_id = state.split(":")[0]
        
        # Échanger le code contre un token
        token_data = await github_service.exchange_code_for_token(code)
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Impossible d'obtenir le token d'accès GitHub"
            )
        
        # Récupérer les infos de l'utilisateur GitHub
        github_user = await github_service.get_user_info(access_token)
        github_user_id = github_user.get("id")
        github_username = github_user.get("login")
        
        # Stocker l'intégration dans la base de données
        await github_service.store_integration(
            user_id=user_id,
            access_token=access_token,
            refresh_token=refresh_token,
            github_user_id=github_user_id,
            github_username=github_username
        )
        
        # 🚀 INDEXATION AUTOMATIQUE DES 3 PROJETS PHARES
        indexed_count = 0
        try:
            # Récupérer le vector_store_id de l'utilisateur
            vs_id = await db_service.get_vector_store_id(user_id)
            
            if not vs_id:
                logger.warning(f"⚠️ Pas de vector store pour {user_id}, skip indexation GitHub")
            else:
                # Récupérer les 3 projets avec le plus de stars
                top_repos = await github_service.get_top_repos(access_token, limit=3)
                
                # Pour chaque repo, récupérer le README
                repos_data = []
                for repo in top_repos:
                    owner = repo.get("owner", {}).get("login", github_username)
                    repo_name = repo.get("name")
                    
                    readme = await github_service.get_readme(access_token, owner, repo_name)
                    repos_data.append({
                        "repo": repo,
                        "readme": readme
                    })
                
                # Générer le document consolidé
                profile_doc = github_service.generate_profile_document(
                    username=github_username,
                    repos_data=repos_data
                )
                
                # Uploader dans le Vector Store via le service existant
                import tempfile
                with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
                    f.write(profile_doc)
                    temp_path = f.name
                
                try:
                    # Upload via le Vector Store service
                    result = await vector_store_service.upload_file_to_vector_store(
                        file_path=temp_path,
                        vector_store_id=vs_id,
                        filename=f"github_profile_{github_username}.md"
                    )
                    indexed_count = len(repos_data)
                    logger.info(f"✅ Indexed {indexed_count} repos for @{github_username}")
                finally:
                    # Nettoyer le fichier temporaire
                    os.remove(temp_path)
                
        except Exception as index_error:
            # Ne pas bloquer le callback si l'indexation échoue
            logger.error(f"⚠️ Erreur lors de l'indexation GitHub: {str(index_error)}")
        
        # Récupérer le nombre total de repos
        all_repos = await github_service.get_user_repos(access_token, per_page=100)
        
        return GitHubCallbackResponse(
            success=True,
            message=f"GitHub connecté avec succès ! {indexed_count} projets phares indexés.",
            github_username=github_username,
            github_user_id=github_user_id,
            repos_count=len(all_repos) if all_repos else 0
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors du callback GitHub: {str(e)}"
        )


@app.get("/api/v1/github/status", response_model=GitHubIntegrationInfo, tags=["GitHub"])
async def get_github_status(authorization: str = Header(...)):
    """
    Vérifier le statut de l'intégration GitHub
    
    Retourne les informations sur l'intégration GitHub de l'utilisateur
    """
    try:
        # Extraire le token du header
        token = authorization.replace("Bearer ", "")
        
        # Récupérer l'utilisateur depuis le token
        user_response = supabase.auth.get_user(token)
        user_id = user_response.user.id
        
        # Récupérer l'intégration GitHub
        integration = await github_service.get_integration(user_id)
        
        if not integration:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucune intégration GitHub trouvée"
            )
        
        return GitHubIntegrationInfo(
            user_id=integration["user_id"],
            provider=integration["provider"],
            github_username=integration["provider_username"],
            github_user_id=integration["provider_user_id"],
            connected_at=integration["created_at"],
            is_active=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération du statut GitHub: {str(e)}"
        )


@app.delete("/api/v1/github/disconnect", tags=["GitHub"])
async def disconnect_github(authorization: str = Header(...)):
    """
    Déconnecter GitHub
    
    Supprime l'intégration GitHub de l'utilisateur
    """
    try:
        # Extraire le token du header
        token = authorization.replace("Bearer ", "")
        
        # Récupérer l'utilisateur depuis le token
        user_response = supabase.auth.get_user(token)
        user_id = user_response.user.id
        
        # Supprimer l'intégration GitHub
        await github_service.delete_integration(user_id)
        
        return {"success": True, "message": "GitHub déconnecté avec succès"}
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la déconnexion GitHub: {str(e)}"
        )


@app.get("/api/v1/github/repos", response_model=GitHubReposResponse, tags=["GitHub"])
async def get_github_repos(
    authorization: str = Header(...),
    page: int = 1,
    per_page: int = 30
):
    """
    Récupérer les repositories GitHub de l'utilisateur
    
    Liste tous les repositories accessibles avec le token GitHub
    """
    try:
        # Extraire le token du header
        token = authorization.replace("Bearer ", "")
        
        # Récupérer l'utilisateur depuis le token
        user_response = supabase.auth.get_user(token)
        user_id = user_response.user.id
        
        # Récupérer l'intégration GitHub
        integration = await github_service.get_integration(user_id)
        
        if not integration:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucune intégration GitHub trouvée. Veuillez connecter votre compte GitHub."
            )
        
        access_token = integration["access_token"]
        
        # Récupérer les repositories
        try:
            repos = await github_service.get_user_repos(access_token, page, per_page)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                # Token GitHub expiré ou invalide
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token GitHub expiré. Veuillez reconnecter votre compte GitHub."
                )
            raise
        
        # Formater les repositories
        repo_list = [
            GitHubRepoInfo(
                id=repo["id"],
                name=repo["name"],
                full_name=repo["full_name"],
                owner=repo["owner"]["login"],
                description=repo.get("description"),
                private=repo["private"],
                language=repo.get("language"),
                stars=repo["stargazers_count"],
                forks=repo["forks_count"],
                updated_at=repo["updated_at"],
                url=repo["html_url"]
            )
            for repo in repos
        ]
        
        return GitHubReposResponse(
            success=True,
            repos=repo_list,
            total=len(repo_list)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la récupération des repositories: {str(e)}"
        )


@app.get("/api/v1/github/indexed-repos", response_model=IndexedReposListResponse, tags=["GitHub"])
async def get_indexed_repos(
    current_user: dict = Depends(get_current_user)
):
    """
    Récupérer la liste des repositories GitHub indexés par l'utilisateur
    
    Retourne tous les repositories avec leur statut d'indexation (pending, indexing, completed, failed)
    """
    try:
        user_id = current_user["id"]
        
        # Récupérer tous les repos indexés (sauf 'removed')
        indexed_repos = await repo_indexing_service.get_indexed_repos(user_id)
        
        # Filtrer les repos removed
        indexed_repos = [r for r in indexed_repos if r.get("status") != "removed"]
        
        # Formatter la réponse
        repos_status = [
            IndexedRepoStatus(
                id=repo["id"],
                repo_owner=repo["repo_owner"],
                repo_name=repo["repo_name"],
                repo_full_name=repo["repo_full_name"],
                status=repo["status"],
                files_indexed=repo.get("files_indexed", 0),
                total_bytes=repo.get("total_bytes", 0),
                error_message=repo.get("error_message"),
                indexed_at=repo.get("indexed_at"),
                last_updated=repo["last_updated"],
                created_at=repo["created_at"]
            )
            for repo in indexed_repos
        ]
        
        return IndexedReposListResponse(
            success=True,
            indexed_repos=repos_status,
            total=len(repos_status)
        )
        
    except Exception as e:
        logger.error(f"Erreur lors de la récupération des repos indexés: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur: {str(e)}"
        )


@app.post("/api/v1/github/index-repo", response_model=IndexRepoResponse, tags=["GitHub"])
async def index_github_repo(
    request: IndexRepoRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Indexer un repository GitHub dans le Vector Store
    
    Crée un enregistrement d'indexation et lance le processus asynchrone
    """
    try:
        user_id = current_user["id"]
        
        # Récupérer l'intégration GitHub
        integration = await github_service.get_integration(user_id)
        
        if not integration:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucune intégration GitHub trouvée. Veuillez connecter votre compte GitHub."
            )
        
        # Récupérer le vector store de l'utilisateur
        user_profile = await db_service.get_user_by_id(user_id)
        
        if not user_profile or not user_profile.get("vector_store_id"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vector store non trouvé. Veuillez créer un vector store d'abord."
            )
        
        # Créer l'enregistrement d'indexation
        indexed_record = await repo_indexing_service.create_indexing_record(
            user_id=user_id,
            repo_owner=request.repo_owner,
            repo_name=request.repo_name
        )
        
        if not indexed_record:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erreur lors de la création de l'enregistrement d'indexation"
            )
        
        # Marquer comme "indexing"
        await repo_indexing_service.update_indexing_status(
            record_id=indexed_record["id"],
            status="indexing"
        )
        
        # Lancer l'indexation en arrière-plan
        from fastapi import BackgroundTasks
        import asyncio
        
        # Créer une tâche pour l'indexation asynchrone
        async def index_repo_background():
            try:
                access_token = integration["access_token"]
                vector_store_id = user_profile["vector_store_id"]
                
                # Télécharger et indexer les fichiers (seulement README par défaut)
                files_indexed, total_bytes = await index_repository_files(
                    github_service=github_service,
                    vector_store_service=vector_store_service,
                    access_token=access_token,
                    repo_owner=request.repo_owner,
                    repo_name=request.repo_name,
                    vector_store_id=vector_store_id,
                    file_patterns=request.file_patterns or ["README.md", "readme.md"],
                    max_file_size_kb=request.max_file_size_kb or 500
                )
                
                # Mettre à jour le statut comme completed
                await repo_indexing_service.update_indexing_status(
                    record_id=indexed_record["id"],
                    status="completed",
                    files_indexed=files_indexed,
                    total_bytes=total_bytes
                )
                
                logger.info(f"Indexation terminée: {files_indexed} fichiers, {total_bytes} bytes")
                
            except Exception as e:
                logger.error(f"Erreur lors de l'indexation: {str(e)}")
                await repo_indexing_service.update_indexing_status(
                    record_id=indexed_record["id"],
                    status="failed",
                    error_message=str(e)
                )
        
        # Lancer la tâche en arrière-plan
        asyncio.create_task(index_repo_background())
        
        return IndexRepoResponse(
            success=True,
            message=f"Indexation du repository {request.repo_name} lancée",
            repo_name=request.repo_name,
            files_indexed=0,
            total_bytes=0,
            indexed_repo_id=indexed_record["id"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'indexation du repository: {str(e)}"
        )


@app.post("/api/v1/cv-data", response_model=CVDataResponse, tags=["Microservices"])
async def get_cv_data_for_job_offer(request: CVDataRequest):
    """
    🔗 ENDPOINT MICROSERVICES - CV GENERATOR
    Récupère toutes les données CV d'un utilisateur pour une offre d'emploi spécifique
    
    Cet endpoint est conçu pour être appelé par le microservice de génération de CV.
    Il analyse le profil de l'utilisateur et matche ses compétences/expériences avec l'offre.
    
    Usage depuis le MS CV Generator:
    ```python
    response = requests.post(
        "http://knowledge-base:8000/api/v1/cv-data",
        json={
            "user_id": "abc-123",
            "job_offer": {
                "company": "VINCI",
                "title": "Architecte IA",
                "required_skills": ["Python", "Azure AI", "ML"],
                "missions": ["Concevoir des solutions IA"],
                "description": "..."
            }
        }
    )
    cv_data = response.json()
    # Utiliser cv_data pour générer CV + lettre de motivation
    ```
    
    Args:
        request: CVDataRequest avec user_id et job_offer
        
    Returns:
        CVDataResponse: Données structurées prêtes pour la génération de CV
    """
    try:
        # 1. Vérifier que l'utilisateur existe
        profile = await db_service.get_user_profile(request.user_id)
        
        if not profile:
            return CVDataResponse(
                success=False,
                profile={},
                matched_skills=[],
                relevant_experiences=[],
                relevant_projects=[],
                education=[],
                certifications=[],
                timestamp=datetime.utcnow().isoformat(),
                error=f"Utilisateur {request.user_id} non trouvé"
            )
        
        # 2. Vérifier que l'utilisateur a un vector store avec des documents
        if not profile.vector_store_id:
            return CVDataResponse(
                success=False,
                profile={
                    "user_id": request.user_id,
                    "email": profile.email
                },
                matched_skills=[],
                relevant_experiences=[],
                relevant_projects=[],
                education=[],
                certifications=[],
                timestamp=datetime.utcnow().isoformat(),
                error="Aucune base de connaissances trouvée. L'utilisateur doit d'abord uploader son CV."
            )
        
        # 3. Construire la query pour l'agent avec le contexte de l'offre
        job_context = f"""
        Analyse le profil de l'utilisateur pour l'offre d'emploi suivante :
        
        Entreprise : {request.job_offer.company}
        Poste : {request.job_offer.title}
        Compétences requises : {', '.join(request.job_offer.required_skills)}
        Missions : {', '.join(request.job_offer.missions)}
        
        {f"Description complète : {request.job_offer.description}" if request.job_offer.description else ""}
        
        Extrais et structure les informations suivantes du CV de l'utilisateur :
        
        1. PROFIL : Nom, email, résumé professionnel
        2. COMPÉTENCES MATCHÉES : Pour chaque compétence requise, indique si l'utilisateur la possède, son niveau, et des preuves concrètes
        3. EXPÉRIENCES PERTINENTES : Les expériences professionnelles qui correspondent aux missions demandées
        4. PROJETS PERTINENTS : Les projets qui démontrent les compétences requises
        5. FORMATION : Diplômes et formations pertinentes
        6. CERTIFICATIONS : Certifications en lien avec le poste
        7. RECOMMANDATION : Une synthèse du match entre le profil et l'offre
        
        Sois précis et structure bien les informations pour faciliter la génération du CV.
        """
        
        # 4. Créer le contexte utilisateur
        context = UserContext(
            user_id=request.user_id,
            email=profile.email,
            vector_store_id=profile.vector_store_id
        )
        
        # 5. Créer un agent spécialisé pour l'analyse CV
        agent = agent_service.create_knowledge_assistant(
            vector_store_id=profile.vector_store_id,
            instructions="""
            Tu es un expert en analyse de CV et matching de compétences.
            
            Ton rôle est d'extraire et structurer les informations d'un CV en fonction d'une offre d'emploi.
            
            - Sois factuel et précis
            - Pour chaque compétence, trouve des preuves concrètes dans le CV
            - Priorise les expériences et projets les plus pertinents
            - Structure tes réponses de manière claire
            - Si une information n'est pas disponible, dis-le explicitement
            """,
            max_results=10  # Plus de résultats pour avoir une vue complète
        )
        
        # 6. Exécuter l'agent
        result = await agent_service.run_agent(
            agent=agent,
            query=job_context,
            context=context
        )
        
        if not result.get("success"):
            return CVDataResponse(
                success=False,
                profile={"user_id": request.user_id, "email": profile.email},
                matched_skills=[],
                relevant_experiences=[],
                relevant_projects=[],
                education=[],
                certifications=[],
                timestamp=datetime.utcnow().isoformat(),
                error=result.get("error", "Erreur lors de l'analyse du CV")
            )
        
        # 7. Parser la réponse de l'agent (pour l'instant on retourne le texte brut)
        # TODO: Implémenter un parsing plus sophistiqué avec structured outputs
        agent_output = result.get("output", "")
        
        # 8. Retourner la réponse structurée
        # NOTE: Pour l'instant, on retourne une structure basique
        # Dans une prochaine itération, on utilisera structured outputs de l'agent
        return CVDataResponse(
            success=True,
            profile={
                "user_id": request.user_id,
                "email": profile.email,
                "summary": agent_output[:500] if len(agent_output) > 500 else agent_output
            },
            matched_skills=[
                # TODO: Parser les compétences depuis la réponse de l'agent
                # Pour l'instant, retourner une liste vide, l'agent retourne du texte structuré
            ],
            relevant_experiences=[
                # TODO: Parser les expériences depuis la réponse de l'agent
            ],
            relevant_projects=[
                # TODO: Parser les projets depuis la réponse de l'agent
            ],
            education=[],
            certifications=[],
            recommendations=agent_output,  # Pour l'instant, toute la réponse de l'agent
            timestamp=datetime.utcnow().isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur lors de la récupération des données CV: {str(e)}")
        return CVDataResponse(
            success=False,
            profile={},
            matched_skills=[],
            relevant_experiences=[],
            relevant_projects=[],
            education=[],
            certifications=[],
            timestamp=datetime.utcnow().isoformat(),
            error=f"Erreur interne: {str(e)}"
        )


# ============================================================================
# ENDPOINTS DE GESTION DES MÉMOIRES UTILISATEUR
# ============================================================================

@app.get("/api/v1/memories", response_model=MemorySearchResponse, tags=["Memories"])
async def get_user_memories(
    category: Optional[str] = Query(None, description="Filtrer par catégorie"),
    current_user: dict = Depends(get_current_user)
):
    """
    Récupère toutes les mémoires de l'utilisateur connecté
    
    - **category**: Optionnel - Filtrer par catégorie spécifique
    """
    try:
        user_id = current_user["id"]
        
        # Utiliser search_memories avec une requête vide pour récupérer toutes les mémoires
        memories = await memory_service.search_memories(
            user_id=user_id,
            query=None,  # Pas de recherche textuelle
            category=category,
            limit=100  # Limite raisonnable
        )
        
        # Convertir en MemoryResponse
        memory_responses = [MemoryResponse(**memory) for memory in memories]
        
        return MemorySearchResponse(
            success=True,
            memories=memory_responses,
            total=len(memory_responses),
            timestamp=datetime.now().isoformat()
        )
    
    except Exception as e:
        logger.error(f"Erreur get_user_memories: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors de la récupération des mémoires"
        )


@app.post("/api/v1/memories", response_model=MemoryResponse, tags=["Memories"])
async def create_memory(
    memory_data: MemoryCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Crée une nouvelle mémoire pour l'utilisateur
    
    - **memory_data**: Données de la mémoire à créer
    - **current_user**: Utilisateur authentifié (automatique)
    """
    try:
        # Vérifier que l'utilisateur créé sa propre mémoire
        if memory_data.user_id != current_user["id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Vous ne pouvez créer des mémoires que pour vous-même"
            )
        
        result = await memory_service.create_memory(
            user_id=memory_data.user_id,
            content=memory_data.content,
            category_primary=memory_data.category_primary,
            is_career_aspiration=memory_data.is_career_aspiration,
            is_work_preference=memory_data.is_work_preference,
            importance_score=memory_data.importance_score,
            confidence_score=memory_data.confidence_score,
            source=memory_data.source,
            tags=memory_data.tags
        )
        
        if not result:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erreur lors de la création de la mémoire"
            )
        
        return MemoryResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur create_memory: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur interne: {str(e)}"
        )


@app.put("/api/v1/memories/{memory_id}", response_model=MemoryResponse, tags=["Memories"])
async def update_memory(
    memory_id: str,
    memory_update: MemoryUpdate,
    current_user: dict = Depends(get_current_user)
):
    """
    Met à jour une mémoire existante
    
    - **memory_id**: ID de la mémoire à mettre à jour
    - **memory_update**: Champs à mettre à jour
    """
    try:
        updates = memory_update.model_dump(exclude_none=True)
        
        result = await memory_service.update_memory(
            memory_id=memory_id,
            user_id=current_user["id"],
            **updates
        )
        
        if not result:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Mémoire non trouvée"
            )
        
        return MemoryResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur update_memory: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur interne: {str(e)}"
        )


@app.delete("/api/v1/memories/{memory_id}", tags=["Memories"])
async def delete_memory(
    memory_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Supprime une mémoire
    
    - **memory_id**: ID de la mémoire à supprimer
    """
    try:
        success = await memory_service.delete_memory(
            memory_id=memory_id,
            user_id=current_user["id"]
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Mémoire non trouvée"
            )
        
        return {"success": True, "message": "Mémoire supprimée"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur delete_memory: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur interne: {str(e)}"
        )


@app.post("/api/v1/memories/search", response_model=MemorySearchResponse, tags=["Memories"])
async def search_memories(
    search_request: MemorySearchRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Recherche des mémoires avec filtres
    
    - **search_request**: Critères de recherche
    """
    try:
        # Vérifier que l'utilisateur cherche ses propres mémoires
        if search_request.user_id != current_user["id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Vous ne pouvez rechercher que vos propres mémoires"
            )
        
        memories = await memory_service.search_memories(
            user_id=search_request.user_id,
            query=search_request.query,
            category=search_request.category,
            min_importance=search_request.min_importance,
            tags=search_request.tags,
            limit=search_request.limit
        )
        
        memory_responses = [MemoryResponse(**m) for m in memories]
        
        return MemorySearchResponse(
            success=True,
            memories=memory_responses,
            total=len(memory_responses),
            timestamp=datetime.utcnow().isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur search_memories: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur interne: {str(e)}"
        )


@app.get("/api/v1/user-context/{user_id}", response_model=UserContextResponse, tags=["Microservices"])
async def get_user_context_for_microservice(
    user_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Récupère le contexte complet d'un utilisateur pour les microservices (Job Search MS)
    
    - **user_id**: ID de l'utilisateur
    
    Retourne toutes les mémoires structurées par catégories:
    - career_aspirations: Aspirations de carrière
    - work_preferences: Préférences de travail
    - salary_expectations: Attentes salariales
    - skills: Compétences
    - location_preferences: Préférences de localisation
    """
    try:
        # Vérifier que l'utilisateur demande son propre contexte
        if user_id != current_user["id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Vous ne pouvez accéder qu'à votre propre contexte"
            )
        
        # Récupérer l'utilisateur
        user = await db_service.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Utilisateur non trouvé"
            )
        
        # Récupérer le contexte structuré
        context = await memory_service.get_user_context(user_id)
        
        # Convertir en MemoryResponse
        def to_memory_responses(memories_list):
            return [MemoryResponse(**m) for m in memories_list]
        
        return UserContextResponse(
            user_id=user_id,
            email=user["email"],
            career_aspirations=to_memory_responses(context["career_aspirations"]),
            work_preferences=to_memory_responses(context["work_preferences"]),
            salary_expectations=to_memory_responses(context["salary_expectations"]),
            skills=to_memory_responses(context["skills"]),
            location_preferences=to_memory_responses(context["location_preferences"]),
            all_memories_count=context["all_memories_count"],
            last_updated=context["last_updated"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur get_user_context: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur interne: {str(e)}"
        )


# ============================================================================
# ENDPOINT UNIFIÉ POUR MICROSERVICES (CV GENERATOR + JOB SEARCH)
# ============================================================================

@app.post("/api/v1/unified-user-data", response_model=UnifiedUserDataResponse, tags=["Microservices"])
async def get_unified_user_data(
    request: UnifiedUserDataRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    🎯 ENDPOINT UNIFIÉ MICROSERVICES - Données complètes utilisateur
    
    Récupère EN UNE SEULE REQUÊTE :
    - ✅ Données CV (profil, compétences, expériences) si job_offer fourni
    - ✅ Aspirations de carrière (ce que l'utilisateur veut faire)
    - ✅ Préférences de travail (télétravail, localisation, etc.)
    - ✅ Attentes salariales
    - ✅ Préférences de localisation
    - ✅ Autres mémoires pertinentes
    
    Usage depuis CV Generator:
    ```python
    response = requests.post(
        "http://knowledge-base:8000/api/v1/unified-user-data",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "user_id": "abc-123",
            "job_offer": {
                "company": "VINCI",
                "title": "Architecte IA",
                "required_skills": ["Python", "Azure AI"],
                "missions": ["Concevoir solutions IA"]
            }
        }
    )
    data = response.json()
    # Tout est là : CV + aspirations + préférences
    ```
    
    Usage depuis Job Search MS (sans job_offer):
    ```python
    response = requests.post(
        "http://knowledge-base:8000/api/v1/unified-user-data",
        headers={"Authorization": f"Bearer {token}"},
        json={"user_id": "abc-123"}
    )
    data = response.json()
    # Aspirations + préférences pour matcher des offres
    ```
    
    Args:
        request: UnifiedUserDataRequest avec user_id et job_offer optionnel
        
    Returns:
        UnifiedUserDataResponse: Toutes les données en une réponse
    """
    try:
        # Vérifier que l'utilisateur demande ses propres données
        if request.user_id != current_user["id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Vous ne pouvez accéder qu'à vos propres données"
            )
        
        # Récupérer le profil utilisateur
        profile = await db_service.get_user_profile(request.user_id)
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Utilisateur {request.user_id} non trouvé"
            )
        
        # 1️⃣ RÉCUPÉRER LES MÉMOIRES PAR CATÉGORIE
        logger.info(f"📋 Récupération mémoires pour user {request.user_id}")
        
        career_aspirations = await memory_service.search_memories(
            user_id=request.user_id,
            category="career_aspiration",
            limit=20
        )
        
        work_preferences = await memory_service.search_memories(
            user_id=request.user_id,
            category="work_preference",
            limit=20
        )
        
        salary_expectations = await memory_service.search_memories(
            user_id=request.user_id,
            category="salary_expectation",
            limit=10
        )
        
        location_preferences = await memory_service.search_memories(
            user_id=request.user_id,
            category="location_preference",
            limit=10
        )
        
        # Récupérer autres mémoires
        all_memories = await memory_service.search_memories(
            user_id=request.user_id,
            limit=100
        )
        
        # Exclure les catégories déjà récupérées
        excluded_categories = {"career_aspiration", "work_preference", "salary_expectation", "location_preference"}
        other_memories = [m for m in all_memories if m.get("category_primary") not in excluded_categories]
        
        # 2️⃣ RÉCUPÉRER CV DATA SI JOB_OFFER FOURNI
        cv_data = None
        if request.job_offer and profile.vector_store_id:
            logger.info(f"🔍 Analyse CV pour offre: {request.job_offer.title} chez {request.job_offer.company}")
            
            # Construire query pour l'agent
            job_context = f"""
            Analyse le profil pour l'offre :
            - Entreprise : {request.job_offer.company}
            - Poste : {request.job_offer.title}
            - Compétences : {', '.join(request.job_offer.required_skills)}
            - Missions : {', '.join(request.job_offer.missions)}
            
            Extrais : profil, compétences matchées, expériences, projets, formation, certifications
            """
            
            # Créer contexte et agent
            context = UserContext(
                user_id=request.user_id,
                email=profile.email,
                vector_store_id=profile.vector_store_id
            )
            
            cv_agent = agent_service.create_knowledge_assistant(
                vector_store_id=profile.vector_store_id,
                instructions="Tu es un expert en analyse de CV. Extrais les informations de manière structurée."
            )
            
            # Exécuter l'agent
            cv_result = await agent_service.run_agent(
                agent=cv_agent,
                query=job_context,
                context=context
            )
            
            if cv_result.get("success"):
                cv_data = {
                    "raw_analysis": cv_result.get("output"),
                    "vector_store_id": profile.vector_store_id
                }
        
        # 3️⃣ VÉRIFIER INTÉGRATIONS
        github_integration = await github_service.get_integration(request.user_id)
        
        # 4️⃣ CONSTRUIRE LA RÉPONSE UNIFIÉE
        return UnifiedUserDataResponse(
            success=True,
            user_id=request.user_id,
            email=profile.email,
            cv_data=cv_data,
            career_aspirations=career_aspirations,
            work_preferences=work_preferences,
            salary_expectations=salary_expectations,
            location_preferences=location_preferences,
            other_memories=other_memories[:10],  # Limiter à 10
            total_memories=len(all_memories),
            has_cv=bool(profile.vector_store_id),
            has_github=bool(github_integration),
            vector_store_id=profile.vector_store_id,
            timestamp=datetime.utcnow().isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur unified-user-data: {str(e)}")
        return UnifiedUserDataResponse(
            success=False,
            user_id=request.user_id,
            email="",
            career_aspirations=[],
            work_preferences=[],
            salary_expectations=[],
            location_preferences=[],
            other_memories=[],
            total_memories=0,
            has_cv=False,
            has_github=False,
            timestamp=datetime.utcnow().isoformat(),
            error=str(e)
        )


# ============================================================================
# ENDPOINTS AGENTS (MEMORY CHAT)
# ============================================================================

@app.post("/api/v1/agents/memory-chat", response_model=AgentChatResponse, tags=["Agents"])
async def chat_with_memory_manager(
    chat_request: AgentChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Chat avec le Memory Manager Agent pour gérer les mémoires via conversation
    
    - **query**: Message de l'utilisateur
    - **session_id**: ID de session pour maintenir la conversation (optionnel)
    
    Le Memory Manager détecte automatiquement les aspirations et préférences
    et les sauvegarde après confirmation.
    
    VERSION NON-STREAMING (pour compatibilité)
    Pour le streaming, utiliser /api/v1/agents/memory-chat/stream
    """
    try:
        # Vérifier l'utilisateur
        user = await db_service.get_user_by_id(current_user["id"])
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Utilisateur non trouvé"
            )
        
        # Créer le Memory Manager Agent
        memory_agent = create_memory_manager_agent(memory_service)
        
        # 🧠 ENRICHISSEMENT CONTEXTE : Récupérer le résumé des mémoires existantes
        memory_summary = await memory_service.get_user_memory_summary(current_user["id"])
        
        # Enrichir le message avec le contexte
        enriched_query = f"{memory_summary}\n\n[MESSAGE UTILISATEUR]\n{chat_request.query}"
        
        logger.info(f"Contexte mémoire injecté pour user {current_user['id']}")
        
        # Créer le contexte utilisateur avec memory_service directement dans l'objet
        context = UserContext(
            user_id=current_user["id"],
            email=user["email"],
            vector_store_id=user.get("vector_store_id", ""),
            session_id=chat_request.session_id,
            memory_service=memory_service  # Passer directement dans le contexte
        )
        
        # Exécuter l'agent avec le message enrichi
        result = await agent_service.run_agent(
            agent=memory_agent,
            query=enriched_query,
            context=context,
            session_id=chat_request.session_id
        )
        
        return AgentChatResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur chat_with_memory_manager: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors du chat: {str(e)}"
        )


@app.post("/api/v1/agents/memory-chat/stream", tags=["Agents"])
async def stream_chat_with_memory_manager(
    chat_request: AgentChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    🚀 STREAMING VERSION - Chat en temps réel avec le Memory Manager
    
    Retourne les réponses de l'IA en temps réel via Server-Sent Events (SSE).
    
    - **query**: Message de l'utilisateur
    - **session_id**: ID de session pour maintenir la conversation (optionnel)
    
    Format des events SSE:
    - `data: {"type": "token", "content": "texte"}` - Token de texte
    - `data: {"type": "tool_call", "tool": "save_career_aspiration", "args": {...}}` - Appel d'outil détecté
    - `data: {"type": "done", "session_id": "xxx"}` - Fin du stream
    """
    
    async def event_generator():
        try:
            # Vérifier l'utilisateur
            user = await db_service.get_user_by_id(current_user["id"])
            if not user:
                yield f"data: {json.dumps({'error': 'Utilisateur non trouvé'})}\n\n"
                return
            
            # Générer ou récupérer session_id
            session_id = chat_request.session_id or str(uuid.uuid4())
            
            # Créer le Memory Manager Agent
            memory_agent = create_memory_manager_agent(memory_service)
            
            # 🧠 ENRICHISSEMENT CONTEXTE : Récupérer le résumé des mémoires
            memory_summary = await memory_service.get_user_memory_summary(current_user["id"])
            
            # Enrichir le message avec le contexte
            enriched_query = f"{memory_summary}\n\n[MESSAGE UTILISATEUR]\n{chat_request.query}"
            
            logger.info(f"[STREAM] Contexte mémoire injecté pour user {current_user['id']}")
            
            # Créer le contexte utilisateur
            context = UserContext(
                user_id=current_user["id"],
                email=user["email"],
                vector_store_id=user.get("vector_store_id", ""),
                session_id=session_id,
                memory_service=memory_service
            )
            
            # 🎬 Streamer l'agent
            async for event in agent_service.stream_agent(
                agent=memory_agent,
                query=enriched_query,
                context=context,
                session_id=session_id
            ):
                # Traiter les différents types d'événements
                if event.type == "raw_response_event":
                    # Extraire les deltas de texte
                    if isinstance(event.data, ResponseTextDeltaEvent):
                        chunk_data = {
                            "type": "token",
                            "content": event.data.delta,
                            "session_id": session_id
                        }
                        yield f"data: {json.dumps(chunk_data)}\n\n"
                
                elif event.type == "run_item_stream_event":
                    # Événements d'items (tool calls, messages complets)
                    if event.item.type == "tool_call_item":
                        chunk_data = {
                            "type": "tool_call_start",
                            "tool": event.item.name,
                            "session_id": session_id
                        }
                        yield f"data: {json.dumps(chunk_data)}\n\n"
                    
                    elif event.item.type == "tool_call_output_item":
                        chunk_data = {
                            "type": "tool_call_end",
                            "tool": event.item.name if hasattr(event.item, 'name') else 'unknown',
                            "result": event.item.output,
                            "session_id": session_id
                        }
                        yield f"data: {json.dumps(chunk_data)}\n\n"
                
                elif event.type == "agent_updated_stream_event":
                    # Un handoff s'est produit
                    chunk_data = {
                        "type": "agent_updated",
                        "agent": event.new_agent.name,
                        "session_id": session_id
                    }
                    yield f"data: {json.dumps(chunk_data)}\n\n"
            
            # Envoyer l'event de fin
            yield f"data: {json.dumps({'type': 'done', 'session_id': session_id})}\n\n"
            
        except Exception as e:
            logger.error(f"[STREAM] Erreur: {str(e)}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Désactiver buffering nginx
        }
    )


if __name__ == "__main__":
    import uvicorn
    # Lancer le serveur en mode développement
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True  # Rechargement automatique lors des modifications
    )
