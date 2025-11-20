"""
Service de gestion du stockage Supabase
Gère l'upload et la gestion des fichiers dans le bucket Supabase
"""

from supabase import Client
from typing import Optional, Dict, Any
import logging
import os

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StorageService:
    """Service de gestion du stockage Supabase"""
    
    BUCKET_NAME = "knowledge"  # Nom du bucket Supabase
    
    def __init__(self, supabase_client: Client):
        """
        Initialise le service de stockage
        
        Args:
            supabase_client: Client Supabase authentifié
        """
        self.supabase = supabase_client
    
    
    async def upload_file(
        self,
        file_content: bytes,
        filename: str,
        user_id: str,
        content_type: str = "application/octet-stream"
    ) -> Optional[str]:
        """
        Upload un fichier dans Supabase Storage
        
        Args:
            file_content: Contenu du fichier en bytes
            filename: Nom du fichier
            user_id: ID de l'utilisateur (pour organiser les fichiers)
            content_type: Type MIME du fichier
            
        Returns:
            Path du fichier uploadé ou None en cas d'erreur
        """
        try:
            # Créer un chemin unique pour l'utilisateur
            file_path = f"{user_id}/{filename}"
            
            logger.info(f"Upload du fichier {filename} vers Supabase Storage")
            
            # Upload vers Supabase
            response = self.supabase.storage.from_(self.BUCKET_NAME).upload(
                path=file_path,
                file=file_content,
                file_options={
                    "content-type": content_type,
                    "upsert": True  # Remplacer si existe déjà (doit être un booléen)
                }
            )
            
            logger.info(f"Fichier uploadé avec succès: {file_path}")
            return file_path
            
        except Exception as e:
            logger.error(f"Erreur lors de l'upload vers Supabase: {str(e)}")
            return None
    
    
    async def get_file_url(
        self,
        file_path: str,
        expires_in: int = 3600
    ) -> Optional[str]:
        """
        Génère une URL signée pour accéder au fichier
        
        Args:
            file_path: Chemin du fichier dans le bucket
            expires_in: Durée de validité de l'URL en secondes
            
        Returns:
            URL signée ou None en cas d'erreur
        """
        try:
            response = self.supabase.storage.from_(self.BUCKET_NAME).create_signed_url(
                path=file_path,
                expires_in=expires_in
            )
            
            return response.get("signedURL")
            
        except Exception as e:
            logger.error(f"Erreur lors de la génération de l'URL: {str(e)}")
            return None
    
    
    async def delete_file(self, file_path: str) -> bool:
        """
        Supprime un fichier du stockage
        
        Args:
            file_path: Chemin du fichier à supprimer
            
        Returns:
            True si la suppression a réussi, False sinon
        """
        try:
            logger.info(f"Suppression du fichier {file_path} de Supabase Storage")
            
            response = self.supabase.storage.from_(self.BUCKET_NAME).remove([file_path])
            
            logger.info(f"Fichier {file_path} supprimé avec succès")
            return True
            
        except Exception as e:
            logger.error(f"Erreur lors de la suppression du fichier: {str(e)}")
            return False
    
    
    async def list_user_files(self, user_id: str) -> list[Dict[str, Any]]:
        """
        Liste tous les fichiers d'un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            Liste des fichiers
        """
        try:
            response = self.supabase.storage.from_(self.BUCKET_NAME).list(
                path=user_id
            )
            
            return response if response else []
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération de la liste des fichiers: {str(e)}")
            return []
    
    
    async def get_file_metadata(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        Récupère les métadonnées d'un fichier
        
        Args:
            file_path: Chemin du fichier
            
        Returns:
            Métadonnées du fichier ou None
        """
        try:
            # Note: Supabase ne fournit pas directement les métadonnées
            # On peut lister le dossier parent et filtrer
            parts = file_path.split("/")
            if len(parts) < 2:
                return None
            
            user_id = parts[0]
            filename = parts[-1]
            
            files = await self.list_user_files(user_id)
            
            for file in files:
                if file.get("name") == filename:
                    return file
            
            return None
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des métadonnées: {str(e)}")
            return None
