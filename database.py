"""
Gestion de la base de données et opérations CRUD
Ce module gère toutes les interactions avec Supabase
"""

from supabase import Client
from typing import Optional, Dict, Any
from models import UserProfile, VectorStoreInfo, UserProfileUpdate
from datetime import datetime
from loguru import logger


class DatabaseService:
    """Service de gestion de la base de données"""
    
    def __init__(self, supabase_client: Client):
        """
        Initialise le service de base de données
        
        Args:
            supabase_client: Client Supabase authentifié
        """
        self.supabase = supabase_client
    
    
    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """
        Récupère un utilisateur par son email
        
        Args:
            email: Email de l'utilisateur
            
        Returns:
            Dict contenant les infos de l'utilisateur ou None
        """
        try:
            response = self.supabase.table('users').select('*').eq('email', email).execute()
            
            if response.data and len(response.data) > 0:
                return response.data[0]
            return None
        except Exception as e:
            print(f"Erreur lors de la récupération de l'utilisateur: {e}")
            return None
    
    
    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Récupère un utilisateur par son ID
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            Dict contenant les infos de l'utilisateur ou None
        """
        try:
            response = self.supabase.table('users').select('*').eq('id', user_id).execute()
            
            if response.data and len(response.data) > 0:
                return response.data[0]
            return None
        except Exception as e:
            print(f"Erreur lors de la récupération de l'utilisateur: {e}")
            return None
    
    
    async def create_user(self, user_id: str, email: str) -> Optional[Dict[str, Any]]:
        """
        Crée un nouvel utilisateur dans la base de données
        Note: Normalement créé automatiquement par le trigger, mais utile pour les migrations
        
        Args:
            user_id: ID de l'utilisateur (UUID de Supabase Auth)
            email: Email de l'utilisateur
            
        Returns:
            Dict contenant les infos du nouvel utilisateur ou None
        """
        try:
            response = self.supabase.table('users').insert({
                'id': user_id,
                'email': email
            }).execute()
            
            if response.data and len(response.data) > 0:
                return response.data[0]
            return None
        except Exception as e:
            print(f"Erreur lors de la création de l'utilisateur: {e}")
            return None
    
    
    async def update_vector_store_id(
        self, 
        user_id: str, 
        vector_store_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Met à jour le vector_store_id d'un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            vector_store_id: ID du vector store OpenAI
            
        Returns:
            Dict contenant les infos mises à jour ou None
        """
        try:
            response = self.supabase.table('users').update({
                'vector_store_id': vector_store_id
            }).eq('id', user_id).execute()
            
            if response.data and len(response.data) > 0:
                return response.data[0]
            return None
        except Exception as e:
            print(f"Erreur lors de la mise à jour du vector_store_id: {e}")
            return None
    
    
    async def get_vector_store_id(self, user_id: str) -> Optional[str]:
        """
        Récupère le vector_store_id d'un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            vector_store_id ou None si non trouvé
        """
        user = await self.get_user_by_id(user_id)
        if user:
            return user.get('vector_store_id')
        return None
    
    
    async def get_user_profile(self, user_id: str) -> Optional[UserProfile]:
        """
        Récupère le profil complet d'un utilisateur, incluant les paramètres
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            UserProfile ou None
        """
        user_data = await self.get_user_by_id(user_id)
        logger.info(user_data)
        if user_data:
            return UserProfile(
                id=user_data['id'],
                email=user_data['email'],
                vector_store_id=user_data.get('vector_store_id'),
                
                username=user_data.get('username'),
                bio=user_data.get('bio'),
                avatar_url=user_data.get('avatar_url'),
                language=user_data.get('language', 'fr'),
                theme=user_data.get('theme', 'light'),
                notifications_email=user_data.get('notifications_email', True),
                notifications_push=user_data.get('notifications_push', False),

                created_at=datetime.fromisoformat(user_data['created_at'].replace('Z', '+00:00')),
                updated_at=datetime.fromisoformat(user_data['updated_at'].replace('Z', '+00:00'))
            )
        return None
    
    async def update_user_profile(
        self, 
        user_id: str, 
        profile_update: UserProfileUpdate
    ) -> Optional[UserProfile]:
        """
        Met à jour le profil ou les paramètres d'un utilisateur
        
        Args:
            user_id: L'ID de l'utilisateur à mettre à jour
            profile_update: Un objet UserProfileUpdate avec les champs à modifier
            
        Returns:
            Le profil utilisateur mis à jour ou None en cas d'erreur
        """
        try:
            # exclude_unset=True ensures we only update fields that were actually provided
            update_data = profile_update.model_dump(exclude_unset=True)
            
            if not update_data:
                # If nothing to update, return current profile
                return await self.get_user_profile(user_id)

            response = self.supabase.table('users').update(update_data).eq('id', user_id).execute()
            
            if response.data:
                return await self.get_user_profile(user_id)
            return None
        except Exception as e:
            print(f"Erreur lors de la mise à jour du profil utilisateur: {e}")
            return None
    
    async def get_vector_store_info(self, user_id: str) -> Optional[VectorStoreInfo]:
        """
        Récupère les informations du vector store d'un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            VectorStoreInfo ou None
        """
        user = await self.get_user_by_id(user_id)
        if user:
            return VectorStoreInfo(
                user_id=user['id'],
                email=user['email'],
                vector_store_id=user.get('vector_store_id'),
                created_at=datetime.fromisoformat(user['created_at'].replace('Z', '+00:00'))
            )
        return None
    
    
    async def user_exists(self, email: str) -> bool:
        """
        Vérifie si un utilisateur existe
        
        Args:
            email: Email de l'utilisateur
            
        Returns:
            True si l'utilisateur existe, False sinon
        """
        user = await self.get_user_by_email(email)
        return user is not None
