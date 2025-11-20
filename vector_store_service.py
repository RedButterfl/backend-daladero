"""
Service de gestion des Vector Stores OpenAI
Ce module gère la création, la récupération et la gestion des vector stores
en utilisant l'API OpenAI (PAS le SDK Agents pour cette partie)
"""

from openai import OpenAI, OpenAIError
from typing import Optional, Dict, Any
from datetime import datetime
import logging

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VectorStoreService:
    """Service de gestion des vector stores OpenAI"""
    
    def __init__(self, openai_client: OpenAI):
        """
        Initialise le service de vector stores
        
        Args:
            openai_client: Client OpenAI authentifié
        """
        self.client = openai_client
    
    
    async def create_vector_store(
        self, 
        user_id: str, 
        user_email: str,
        name: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Crée un nouveau vector store pour un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            user_email: Email de l'utilisateur (pour le nommage)
            name: Nom optionnel du vector store
            
        Returns:
            Dict contenant les infos du vector store créé ou None en cas d'erreur
        """
        try:
            # Générer un nom descriptif si aucun nom n'est fourni
            if not name:
                name = f"Knowledge Base - {user_email}"
            
            # Créer le vector store via l'API OpenAI
            logger.info(f"Création d'un vector store pour l'utilisateur {user_id}")
            
            vector_store = self.client.vector_stores.create(
                name=name,
                metadata={
                    "user_id": user_id,
                    "user_email": user_email,
                    "created_by": "knowledge_base_api",
                    "created_at": datetime.utcnow().isoformat()
                }
            )
            
            logger.info(f"Vector store créé avec succès: {vector_store.id}")
            
            return {
                "id": vector_store.id,
                "name": vector_store.name,
                "status": vector_store.status,
                "file_counts": vector_store.file_counts.model_dump(),
                "created_at": vector_store.created_at,
                "metadata": vector_store.metadata
            }
            
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de la création du vector store: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la création du vector store: {str(e)}")
            return None
    
    
    async def get_vector_store(self, vector_store_id: str) -> Optional[Dict[str, Any]]:
        """
        Récupère les informations d'un vector store existant
        
        Args:
            vector_store_id: ID du vector store
            
        Returns:
            Dict contenant les infos du vector store ou None
        """
        try:
            logger.info(f"Récupération du vector store {vector_store_id}")
            
            vector_store = self.client.vector_stores.retrieve(
                vector_store_id=vector_store_id
            )
            
            return {
                "id": vector_store.id,
                "name": vector_store.name,
                "status": vector_store.status,
                "file_counts": vector_store.file_counts.model_dump(),
                "created_at": vector_store.created_at,
                "metadata": vector_store.metadata,
                "usage_bytes": vector_store.usage_bytes
            }
            
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de la récupération du vector store: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la récupération du vector store: {str(e)}")
            return None
    
    
    async def delete_vector_store(self, vector_store_id: str) -> bool:
        """
        Supprime un vector store
        
        Args:
            vector_store_id: ID du vector store à supprimer
            
        Returns:
            True si la suppression a réussi, False sinon
        """
        try:
            logger.info(f"Suppression du vector store {vector_store_id}")
            
            result = self.client.vector_stores.delete(
                vector_store_id=vector_store_id
            )
            
            if result.deleted:
                logger.info(f"Vector store {vector_store_id} supprimé avec succès")
                return True
            else:
                logger.warning(f"La suppression du vector store {vector_store_id} a échoué")
                return False
                
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de la suppression du vector store: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la suppression du vector store: {str(e)}")
            return False
    
    
    async def list_vector_store_files(
        self, 
        vector_store_id: str,
        limit: int = 20
    ) -> Optional[Dict[str, Any]]:
        """
        Liste les fichiers d'un vector store
        
        Args:
            vector_store_id: ID du vector store
            limit: Nombre maximum de fichiers à retourner
            
        Returns:
            Dict contenant la liste des fichiers ou None
        """
        try:
            logger.info(f"Récupération des fichiers du vector store {vector_store_id}")
            
            files = self.client.vector_stores.files.list(
                vector_store_id=vector_store_id,
                limit=limit
            )
            
            return {
                "vector_store_id": vector_store_id,
                "files": [
                    {
                        "id": file.id,
                        "status": file.status,
                        "created_at": file.created_at
                    }
                    for file in files.data
                ],
                "total": len(files.data)
            }
            
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de la récupération des fichiers: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la récupération des fichiers: {str(e)}")
            return None
    
    
    async def update_vector_store_metadata(
        self,
        vector_store_id: str,
        metadata: Dict[str, str]
    ) -> Optional[Dict[str, Any]]:
        """
        Met à jour les métadonnées d'un vector store
        
        Args:
            vector_store_id: ID du vector store
            metadata: Nouvelles métadonnées
            
        Returns:
            Dict contenant les infos mises à jour ou None
        """
        try:
            logger.info(f"Mise à jour des métadonnées du vector store {vector_store_id}")
            
            vector_store = self.client.vector_stores.update(
                vector_store_id=vector_store_id,
                metadata=metadata
            )
            
            return {
                "id": vector_store.id,
                "name": vector_store.name,
                "metadata": vector_store.metadata
            }
            
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de la mise à jour des métadonnées: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la mise à jour des métadonnées: {str(e)}")
            return None
    
    
    async def upload_file_to_vector_store(
        self,
        file_path: str,
        vector_store_id: str,
        filename: str
    ) -> Optional[Dict[str, Any]]:
        """
        Upload un fichier vers OpenAI et l'ajoute au vector store
        
        Args:
            file_path: Chemin local du fichier à uploader
            vector_store_id: ID du vector store cible
            filename: Nom du fichier
            
        Returns:
            Dict contenant les infos du fichier uploadé ou None
        """
        try:
            logger.info(f"Upload du fichier {filename} vers OpenAI")
            
            # 1. Upload le fichier vers OpenAI Files API
            with open(file_path, "rb") as file:
                openai_file = self.client.files.create(
                    file=file,
                    purpose="assistants"
                )
            
            logger.info(f"Fichier uploadé sur OpenAI: {openai_file.id}")
            
            # 2. Ajouter le fichier au vector store
            vector_store_file = self.client.vector_stores.files.create(
                vector_store_id=vector_store_id,
                file_id=openai_file.id
            )
            
            logger.info(f"Fichier ajouté au vector store {vector_store_id}")
            
            return {
                "id": vector_store_file.id,
                "file_id": openai_file.id,
                "vector_store_id": vector_store_id,
                "status": vector_store_file.status,
                "created_at": vector_store_file.created_at,
                "filename": filename
            }
            
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de l'upload du fichier: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Erreur inattendue lors de l'upload du fichier: {str(e)}")
            return None
    
    
    async def get_vector_store_file(
        self,
        vector_store_id: str,
        file_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Récupère les informations d'un fichier dans le vector store
        
        Args:
            vector_store_id: ID du vector store
            file_id: ID du fichier
            
        Returns:
            Dict contenant les infos du fichier ou None
        """
        try:
            logger.info(f"Récupération du fichier {file_id} du vector store {vector_store_id}")
            
            file = self.client.vector_stores.files.retrieve(
                vector_store_id=vector_store_id,
                file_id=file_id
            )
            
            return {
                "id": file.id,
                "status": file.status,
                "created_at": file.created_at,
                "usage_bytes": file.usage_bytes,
                "vector_store_id": file.vector_store_id
            }
            
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de la récupération du fichier: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la récupération du fichier: {str(e)}")
            return None
    
    
    async def delete_vector_store_file(
        self,
        vector_store_id: str,
        file_id: str
    ) -> bool:
        """
        Supprime un fichier du vector store
        
        Args:
            vector_store_id: ID du vector store
            file_id: ID du fichier à supprimer
            
        Returns:
            True si la suppression a réussi, False sinon
        """
        try:
            logger.info(f"Suppression du fichier {file_id} du vector store {vector_store_id}")
            
            result = self.client.vector_stores.files.delete(
                vector_store_id=vector_store_id,
                file_id=file_id
            )
            
            if result.deleted:
                logger.info(f"Fichier {file_id} supprimé avec succès")
                return True
            else:
                logger.warning(f"La suppression du fichier {file_id} a échoué")
                return False
                
        except OpenAIError as e:
            logger.error(f"Erreur OpenAI lors de la suppression du fichier: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la suppression du fichier: {str(e)}")
            return False
