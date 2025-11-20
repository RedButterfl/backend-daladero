"""
Service de gestion de l'indexation des repositories GitHub
Gère l'état et le processus d'indexation des repos dans le vector store
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class RepoIndexingService:
    """Service pour gérer l'indexation des repositories GitHub"""
    
    def __init__(self, supabase_client):
        """
        Initialise le service d'indexation
        
        Args:
            supabase_client: Client Supabase (admin role pour bypass RLS)
        """
        self.supabase = supabase_client
        logger.info("RepoIndexingService initialisé")
    
    
    async def create_indexing_record(
        self,
        user_id: str,
        repo_owner: str,
        repo_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Crée un enregistrement d'indexation pour un repository
        
        Args:
            user_id: ID de l'utilisateur
            repo_owner: Propriétaire du repo
            repo_name: Nom du repo
            
        Returns:
            Dict avec l'enregistrement créé ou None si erreur
        """
        try:
            repo_full_name = f"{repo_owner}/{repo_name}"
            
            data = {
                "user_id": user_id,
                "repo_owner": repo_owner,
                "repo_name": repo_name,
                "repo_full_name": repo_full_name,
                "status": "pending",
                "files_indexed": 0,
                "total_bytes": 0
            }
            
            # Upsert pour éviter les doublons
            result = self.supabase.table("indexed_repos").upsert(
                data,
                on_conflict="user_id,repo_full_name"
            ).execute()
            
            if result.data:
                logger.info(f"Enregistrement d'indexation créé pour {repo_full_name}")
                return result.data[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Erreur lors de la création de l'enregistrement: {str(e)}")
            return None
    
    
    async def update_indexing_status(
        self,
        record_id: str,
        status: str,
        files_indexed: Optional[int] = None,
        total_bytes: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Met à jour le statut d'indexation d'un repository
        
        Args:
            record_id: ID de l'enregistrement
            status: Nouveau statut (pending, indexing, completed, failed, removed)
            files_indexed: Nombre de fichiers indexés
            total_bytes: Taille totale des fichiers
            error_message: Message d'erreur si échec
            
        Returns:
            Dict avec l'enregistrement mis à jour ou None si erreur
        """
        try:
            updates = {"status": status}
            
            if files_indexed is not None:
                updates["files_indexed"] = files_indexed
            
            if total_bytes is not None:
                updates["total_bytes"] = total_bytes
            
            if error_message:
                updates["error_message"] = error_message
            
            if status == "completed":
                updates["indexed_at"] = datetime.utcnow().isoformat()
            
            result = self.supabase.table("indexed_repos")\
                .update(updates)\
                .eq("id", record_id)\
                .execute()
            
            if result.data:
                logger.info(f"Statut d'indexation mis à jour: {status}")
                return result.data[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Erreur lors de la mise à jour du statut: {str(e)}")
            return None
    
    
    async def get_indexed_repos(
        self,
        user_id: str,
        status_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Récupère la liste des repositories indexés par un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            status_filter: Filtrer par statut (optionnel)
            
        Returns:
            Liste des repositories indexés
        """
        try:
            query = self.supabase.table("indexed_repos")\
                .select("*")\
                .eq("user_id", user_id)
            
            if status_filter:
                query = query.eq("status", status_filter)
            
            result = query.execute()
            
            repos = result.data if result.data else []
            
            # Trier par date de mise à jour
            repos = sorted(repos, key=lambda x: x.get('last_updated', ''), reverse=True)
            
            logger.info(f"Récupéré {len(repos)} repositories indexés pour user {user_id}")
            return repos
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des repos: {str(e)}")
            return []
    
    
    async def get_indexed_repo_by_name(
        self,
        user_id: str,
        repo_full_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Récupère un repository indexé par son nom complet
        
        Args:
            user_id: ID de l'utilisateur
            repo_full_name: Nom complet du repo (owner/name)
            
        Returns:
            Dict avec le repository ou None si non trouvé
        """
        try:
            result = self.supabase.table("indexed_repos")\
                .select("*")\
                .eq("user_id", user_id)\
                .eq("repo_full_name", repo_full_name)\
                .execute()
            
            if result.data:
                return result.data[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération du repo: {str(e)}")
            return None
    
    
    async def delete_indexed_repo(
        self,
        user_id: str,
        repo_full_name: str
    ) -> bool:
        """
        Supprime un repository indexé (marque comme 'removed')
        
        Args:
            user_id: ID de l'utilisateur
            repo_full_name: Nom complet du repo (owner/name)
            
        Returns:
            True si supprimé avec succès
        """
        try:
            # Plutôt que de supprimer, on marque comme 'removed'
            result = self.supabase.table("indexed_repos")\
                .update({"status": "removed"})\
                .eq("user_id", user_id)\
                .eq("repo_full_name", repo_full_name)\
                .execute()
            
            if result.data:
                logger.info(f"Repository {repo_full_name} marqué comme removed")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Erreur lors de la suppression: {str(e)}")
            return False
    
    
    async def get_indexing_stats(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Récupère les statistiques d'indexation pour un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            Dict avec les statistiques
        """
        try:
            repos = await self.get_indexed_repos(user_id)
            
            stats = {
                "total_repos": len(repos),
                "completed": sum(1 for r in repos if r["status"] == "completed"),
                "indexing": sum(1 for r in repos if r["status"] == "indexing"),
                "pending": sum(1 for r in repos if r["status"] == "pending"),
                "failed": sum(1 for r in repos if r["status"] == "failed"),
                "total_files": sum(r.get("files_indexed", 0) for r in repos),
                "total_bytes": sum(r.get("total_bytes", 0) for r in repos)
            }
            
            logger.info(f"Statistiques d'indexation pour user {user_id}: {stats['total_repos']} repos")
            return stats
            
        except Exception as e:
            logger.error(f"Erreur lors du calcul des statistiques: {str(e)}")
            return {
                "total_repos": 0,
                "completed": 0,
                "indexing": 0,
                "pending": 0,
                "failed": 0,
                "total_files": 0,
                "total_bytes": 0
            }
