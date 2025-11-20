"""
Service de gestion des mémoires utilisateur
Gère les préférences, aspirations de carrière et contexte utilisateur
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class MemoryService:
    """Service pour gérer les mémoires utilisateur dans Supabase"""
    
    def __init__(self, supabase_client):
        """
        Initialise le service de mémoire
        
        Args:
            supabase_client: Client Supabase (admin role pour bypass RLS)
        """
        self.supabase = supabase_client
        logger.info("MemoryService initialisé")
    
    
    async def create_memory(
        self,
        user_id: str,
        content: str,
        category_primary: str,
        is_career_aspiration: bool = False,
        is_work_preference: bool = False,
        importance_score: int = 5,
        confidence_score: float = 0.80,
        source: str = "chat",
        tags: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Crée une nouvelle mémoire pour un utilisateur
        
        Args:
            user_id: ID de l'utilisateur
            content: Contenu textuel de la mémoire
            category_primary: Catégorie principale
            is_career_aspiration: Flag aspiration de carrière
            is_work_preference: Flag préférence de travail
            importance_score: Score d'importance (1-10)
            confidence_score: Score de confiance (0.00-1.00)
            source: Source de la mémoire (chat, profile, cv, manual)
            tags: Liste de tags optionnels
            
        Returns:
            Dict avec la mémoire créée ou None si erreur
        """
        try:
            data = {
                "user_id": user_id,
                "content": content,
                "category_primary": category_primary,
                "is_career_aspiration": is_career_aspiration,
                "is_work_preference": is_work_preference,
                "importance_score": importance_score,
                "confidence_score": confidence_score,
                "source": source,
                "tags": tags or []
            }
            
            result = self.supabase.table("user_memories").insert(data).execute()
            
            if result.data:
                logger.info(f"Mémoire créée pour user {user_id}: {category_primary}")
                return result.data[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Erreur lors de la création de mémoire: {str(e)}")
            return None
    
    
    async def update_memory(
        self,
        memory_id: str,
        user_id: str,
        **updates
    ) -> Optional[Dict[str, Any]]:
        """
        Met à jour une mémoire existante
        
        Args:
            memory_id: ID de la mémoire
            user_id: ID de l'utilisateur (pour sécurité)
            **updates: Champs à mettre à jour
            
        Returns:
            Dict avec la mémoire mise à jour ou None si erreur
        """
        try:
            # Vérifier que la mémoire appartient à l'utilisateur
            existing = self.supabase.table("user_memories")\
                .select("*")\
                .eq("memory_id", memory_id)\
                .eq("user_id", user_id)\
                .execute()
            
            if not existing.data:
                logger.warning(f"Mémoire {memory_id} non trouvée pour user {user_id}")
                return None
            
            # Mettre à jour
            result = self.supabase.table("user_memories")\
                .update(updates)\
                .eq("memory_id", memory_id)\
                .execute()
            
            if result.data:
                logger.info(f"Mémoire {memory_id} mise à jour")
                return result.data[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Erreur lors de la mise à jour: {str(e)}")
            return None
    
    
    async def delete_memory(
        self,
        memory_id: str,
        user_id: str
    ) -> bool:
        """
        Supprime une mémoire
        
        Args:
            memory_id: ID de la mémoire
            user_id: ID de l'utilisateur (pour sécurité)
            
        Returns:
            True si supprimée, False sinon
        """
        try:
            result = self.supabase.table("user_memories")\
                .delete()\
                .eq("memory_id", memory_id)\
                .eq("user_id", user_id)\
                .execute()
            
            if result.data:
                logger.info(f"Mémoire {memory_id} supprimée")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Erreur lors de la suppression: {str(e)}")
            return False
    
    
    async def search_memories(
        self,
        user_id: str,
        query: Optional[str] = None,
        category: Optional[str] = None,
        min_importance: Optional[int] = None,
        tags: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Recherche des mémoires avec filtres
        
        Args:
            user_id: ID de l'utilisateur
            query: Recherche textuelle (full-text search)
            category: Filtrer par catégorie
            min_importance: Score d'importance minimum
            tags: Filtrer par tags
            limit: Nombre maximum de résultats
            
        Returns:
            Liste de mémoires
        """
        try:
            # Construction de la requête
            query_builder = self.supabase.table("user_memories")\
                .select("*")\
                .eq("user_id", user_id)
            
            # Filtres optionnels
            if category:
                query_builder = query_builder.eq("category_primary", category)
            
            if min_importance:
                query_builder = query_builder.gte("importance_score", min_importance)
            
            if tags:
                # Recherche avec overlap sur array PostgreSQL
                query_builder = query_builder.overlaps("tags", tags)
            
            if query:
                # Tokeniser la requête en mots individuels
                # Ex: "salaire 38000" → cherche "salaire" ET "38" (ou "38000")
                words = query.lower().split()
                
                # Pour chaque mot, on cherche avec ilike
                # On utilise .or_() pour créer des conditions OR entre les mots
                # mais PostgreSQL Supabase ne supporte pas facilement les OR multiples
                # Solution : chercher le mot le plus spécifique ou tous les mots
                
                # Approche simple : chercher chaque mot séparément avec OR
                # Si on a "salaire 38000", on cherche content qui contient "salaire" OU "38000"
                # Mais pour être plus pertinent : chercher "38" qui matchera "38 000"
                
                # Construction d'une condition OR entre les mots
                if len(words) == 1:
                    # Un seul mot : recherche simple
                    query_builder = query_builder.ilike("content", f"%{words[0]}%")
                else:
                    # Plusieurs mots : on cherche si AU MOINS UN mot est présent
                    # Note: .or_() n'est pas directement disponible, donc on fait plusieurs requêtes
                    # Alternative : enlever les espaces des nombres (38000 → 38)
                    
                    # Pour gérer "38000" vs "38 000", on normalise
                    normalized_words = []
                    for word in words:
                        # Si c'est un nombre, prendre les 2-3 premiers chiffres
                        if word.isdigit() and len(word) >= 4:
                            normalized_words.append(word[:2])  # "38000" → "38"
                        else:
                            normalized_words.append(word)
                    
                    # Chercher le mot le plus long (plus spécifique)
                    main_word = max(normalized_words, key=len)
                    query_builder = query_builder.ilike("content", f"%{main_word}%")
            
            # Limite (l'ordre sera fait après si nécessaire)
            query_builder = query_builder.limit(limit)
            
            result = query_builder.execute()
            
            # Trier les résultats en Python si nécessaire
            if result.data:
                result.data = sorted(
                    result.data, 
                    key=lambda x: (x.get('importance_score', 0), x.get('created_at', '')),
                    reverse=True
                )
            
            if result.data:
                logger.info(f"Trouvé {len(result.data)} mémoires pour user {user_id}")
                return result.data
            
            return []
            
        except Exception as e:
            logger.error(f"Erreur lors de la recherche: {str(e)}")
            return []
    
    
    async def get_user_context(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Récupère le contexte complet d'un utilisateur pour microservices
        
        Args:
            user_id: ID de l'utilisateur
            
        Returns:
            Dict avec toutes les catégories de mémoires structurées
        """
        try:
            # Récupérer toutes les mémoires
            result = self.supabase.table("user_memories")\
                .select("*")\
                .eq("user_id", user_id)\
                .execute()
            
            memories = result.data if result.data else []
            
            # Trier par importance en Python
            memories = sorted(memories, key=lambda x: x.get('importance_score', 0), reverse=True)
            
            # Structurer par catégories
            context = {
                "career_aspirations": [
                    m for m in memories 
                    if m["category_primary"] == "career_aspiration" or m["is_career_aspiration"]
                ],
                "work_preferences": [
                    m for m in memories 
                    if m["category_primary"] == "work_preference" or m["is_work_preference"]
                ],
                "salary_expectations": [
                    m for m in memories 
                    if m["category_primary"] == "salary_expectation"
                ],
                "skills": [
                    m for m in memories 
                    if m["category_primary"] == "skill"
                ],
                "location_preferences": [
                    m for m in memories 
                    if m["category_primary"] == "location_preference"
                ],
                "all_memories_count": len(memories),
                "last_updated": memories[0]["updated_at"] if memories else None
            }
            
            logger.info(f"Contexte récupéré pour user {user_id}: {len(memories)} mémoires")
            return context
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération du contexte: {str(e)}")
            return {
                "career_aspirations": [],
                "work_preferences": [],
                "salary_expectations": [],
                "skills": [],
                "location_preferences": [],
                "all_memories_count": 0,
                "last_updated": None
            }
    
    
    async def get_memory_by_id(
        self,
        memory_id: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Récupère une mémoire par son ID
        
        Args:
            memory_id: ID de la mémoire
            user_id: ID de l'utilisateur
            
        Returns:
            Dict avec la mémoire ou None
        """
        try:
            result = self.supabase.table("user_memories")\
                .select("*")\
                .eq("memory_id", memory_id)\
                .eq("user_id", user_id)\
                .execute()
            
            if result.data:
                return result.data[0]
            
            return None
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération: {str(e)}")
            return None
    
    
    async def get_memories_by_category(
        self,
        user_id: str,
        category: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Récupère toutes les mémoires d'une catégorie
        
        Args:
            user_id: ID de l'utilisateur
            category: Catégorie à récupérer
            limit: Nombre maximum de résultats
            
        Returns:
            Liste de mémoires
        """
        try:
            result = self.supabase.table("user_memories")\
                .select("*")\
                .eq("user_id", user_id)\
                .eq("category_primary", category)\
                .limit(limit)\
                .execute()
            
            # Trier en Python
            if result.data:
                result.data = sorted(
                    result.data,
                    key=lambda x: (x.get('importance_score', 0), x.get('created_at', '')),
                    reverse=True
                )
            
            return result.data if result.data else []
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération par catégorie: {str(e)}")
            return []
    
    
    async def get_user_memory_summary(
        self,
        user_id: str,
        max_items_per_category: int = 3
    ) -> str:
        """
        Génère un résumé textuel des mémoires utilisateur pour enrichir le contexte de l'IA
        
        Args:
            user_id: ID de l'utilisateur
            max_items_per_category: Nombre max d'items par catégorie
            
        Returns:
            Résumé textuel formaté pour injection dans le prompt
        """
        try:
            context = await self.get_user_context(user_id)
            
            # Si aucune mémoire, retourner message de première visite
            if context["all_memories_count"] == 0:
                return "[PREMIÈRE VISITE] L'utilisateur n'a encore aucune mémoire sauvegardée. Accueille-le chaleureusement et aide-le à définir ses aspirations et préférences."
            
            # Construire le résumé
            summary_parts = [
                f"[CONTEXTE UTILISATEUR] Total: {context['all_memories_count']} mémoires sauvegardées\n"
            ]
            
            # Aspirations de carrière
            if context["career_aspirations"]:
                summary_parts.append("🎯 ASPIRATIONS DE CARRIÈRE:")
                for aspiration in context["career_aspirations"][:max_items_per_category]:
                    summary_parts.append(
                        f"  - {aspiration['content']} (importance: {aspiration['importance_score']}/10)"
                    )
            
            # Préférences de travail
            if context["work_preferences"]:
                summary_parts.append("\n💼 PRÉFÉRENCES DE TRAVAIL:")
                for pref in context["work_preferences"][:max_items_per_category]:
                    summary_parts.append(
                        f"  - {pref['content']} (importance: {pref['importance_score']}/10)"
                    )
            
            # Attentes salariales
            if context["salary_expectations"]:
                summary_parts.append("\n💰 ATTENTES SALARIALES:")
                for salary in context["salary_expectations"][:max_items_per_category]:
                    summary_parts.append(
                        f"  - {salary['content']} (importance: {salary['importance_score']}/10)"
                    )
            
            # Localisation
            if context["location_preferences"]:
                summary_parts.append("\n📍 PRÉFÉRENCES DE LOCALISATION:")
                for loc in context["location_preferences"][:max_items_per_category]:
                    summary_parts.append(
                        f"  - {loc['content']} (importance: {loc['importance_score']}/10)"
                    )
            
            summary_parts.append(
                "\n[INSTRUCTION] Utilise ces informations pour personnaliser ta conversation et détecter de nouvelles informations à sauvegarder."
            )
            
            return "\n".join(summary_parts)
            
        except Exception as e:
            logger.error(f"Erreur génération résumé: {str(e)}")
            return "[ERREUR] Impossible de charger le contexte utilisateur."
