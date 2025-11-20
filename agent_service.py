"""
Service de gestion des agents IA avec OpenAI Agents SDK
Ce module gère la création et l'exécution des agents IA qui peuvent utiliser
le vector store comme base de connaissances via FileSearchTool
"""

from agents import Agent, Runner, function_tool, FileSearchTool, SQLiteSession, RunContextWrapper
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import logging
from datetime import datetime

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class UserContext:
    """Contexte utilisateur pour les agents"""
    user_id: str
    email: str
    vector_store_id: str
    session_id: Optional[str] = None
    memory_service: Optional[Any] = None  # Instance de MemoryService


class AgentService:
    """Service de gestion des agents IA"""
    
    def __init__(self):
        """Initialise le service d'agents"""
        self.sessions: Dict[str, SQLiteSession] = {}
        logger.info("AgentService initialisé")
    
    
    def create_knowledge_assistant(
        self, 
        vector_store_id: str,
        instructions: Optional[str] = None,
        max_results: int = 5
    ) -> Agent:
        """
        Crée un agent assistant avec accès au vector store
        
        Args:
            vector_store_id: ID du vector store à utiliser
            instructions: Instructions personnalisées (optionnel)
            max_results: Nombre maximum de résultats de recherche
            
        Returns:
            Agent configuré avec FileSearchTool
        """
        default_instructions = """
        Tu es un assistant IA intelligent qui aide les utilisateurs à trouver des informations
        dans leur base de connaissances personnelle.
        
        - Utilise l'outil de recherche de fichiers pour trouver des informations pertinentes
        - Fournis des réponses précises et bien structurées
        - Cite les sources quand c'est pertinent
        - Si tu ne trouves pas d'information, dis-le clairement
        - Sois concis mais complet dans tes réponses
        """
        
        agent = Agent(
            name="Knowledge Assistant",
            instructions=instructions or default_instructions,
            model="gpt-5-mini",
            tools=[
                FileSearchTool(
                    vector_store_ids=[vector_store_id],
                    max_num_results=max_results,
                    include_search_results=True  # Inclure les résultats de recherche dans la réponse
                )
            ]
        )
        
        logger.info(f"Agent Knowledge Assistant créé avec vector_store: {vector_store_id}")
        return agent
    
    
    def create_research_specialist(
        self,
        vector_store_id: str,
        domain: Optional[str] = None
    ) -> Agent:
        """
        Crée un agent spécialisé dans la recherche approfondie
        
        Args:
            vector_store_id: ID du vector store à utiliser
            domain: Domaine de spécialisation (optionnel)
            
        Returns:
            Agent spécialisé dans la recherche
        """
        domain_text = f" spécialisé en {domain}" if domain else ""
        
        instructions = f"""
        Tu es un chercheur expert{domain_text} qui analyse en profondeur les documents
        de la base de connaissances.
        
        - Effectue des recherches approfondies et méthodiques
        - Analyse les informations de manière critique
        - Fournis des synthèses détaillées avec citations
        - Compare et contraste différentes sources si pertinent
        - Identifie les lacunes dans les informations disponibles
        """
        
        agent = Agent(
            name="Research Specialist",
            instructions=instructions,
            model="gpt-5-mini",
            tools=[
                FileSearchTool(
                    vector_store_ids=[vector_store_id],
                    max_num_results=10,
                    include_search_results=True
                )
            ]
        )
        
        logger.info(f"Agent Research Specialist créé pour {domain or 'général'}")
        return agent
    
    
    def create_multi_agent_system(
        self,
        vector_store_id: str
    ) -> Agent:
        """
        Crée un système multi-agents avec triage
        
        Args:
            vector_store_id: ID du vector store à utiliser
            
        Returns:
            Agent de triage avec handoffs vers des spécialistes
        """
        # Agent de recherche simple
        quick_search_agent = Agent(
            name="Quick Search Agent",
            instructions="""
            Tu réponds rapidement aux questions simples en utilisant la base de connaissances.
            Sois concis et direct.
            """,
            model="gpt-5-mini",
            tools=[
                FileSearchTool(
                    vector_store_ids=[vector_store_id],
                    max_num_results=3,
                    include_search_results=True
                )
            ]
        )
        
        # Agent de recherche approfondie
        deep_research_agent = Agent(
            name="Deep Research Agent",
            instructions="""
            Tu effectues des recherches approfondies et fournis des analyses détaillées.
            Prends ton temps pour analyser toutes les informations pertinentes.
            """,
            model="gpt-5-mini",
            tools=[
                FileSearchTool(
                    vector_store_ids=[vector_store_id],
                    max_num_results=10,
                    include_search_results=True
                )
            ]
        )
        
        # Agent de triage
        triage_agent = Agent(
            name="Triage Agent",
            instructions="""
            Tu es un agent de triage qui dirige les utilisateurs vers le bon spécialiste.
            
            - Pour les questions simples et rapides : utilise Quick Search Agent
            - Pour les recherches complexes ou analyses détaillées : utilise Deep Research Agent
            - Évalue la complexité de la question avant de déléguer
            """,
            model="gpt-5-mini",
            handoffs=[quick_search_agent, deep_research_agent]
        )
        
        logger.info("Système multi-agents créé avec succès")
        return triage_agent
    
    
    async def run_agent(
        self,
        agent: Agent,
        query: str,
        context: UserContext,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Exécute un agent avec une requête utilisateur
        
        Args:
            agent: L'agent à exécuter
            query: La requête de l'utilisateur
            context: Contexte utilisateur
            session_id: ID de session pour maintenir la conversation (optionnel)
            
        Returns:
            Dict contenant la réponse et les métadonnées
        """
        try:
            # Gérer la session
            session = None
            if session_id:
                if session_id not in self.sessions:
                    self.sessions[session_id] = SQLiteSession(session_id)
                session = self.sessions[session_id]
            
            logger.info(f"Exécution de l'agent pour l'utilisateur {context.user_id}")
            logger.info(f"Query: {query}")
            
            # Exécuter l'agent avec le contexte
            if session:
                result = await Runner.run(
                    agent,
                    query,
                    context=context,  # IMPORTANT: Passer le contexte ici
                    session=session
                )
            else:
                result = await Runner.run(
                    agent,
                    query,
                    context=context  # IMPORTANT: Passer le contexte ici
                )
            
            response = {
                "success": True,
                "output": result.final_output,
                "agent_name": agent.name,
                "session_id": session_id,
                "timestamp": datetime.utcnow().isoformat(),
                "metadata": {
                    "user_id": context.user_id,
                    "vector_store_id": context.vector_store_id
                }
            }
            
            logger.info(f"Agent exécuté avec succès: {agent.name}")
            return response
            
        except Exception as e:
            logger.error(f"Erreur lors de l'exécution de l'agent: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "agent_name": agent.name,
                "timestamp": datetime.utcnow().isoformat()
            }
    
    
    async def stream_agent(
        self,
        agent: Agent,
        query: str,
        context: UserContext,
        session_id: Optional[str] = None
    ):
        """
        Exécute un agent en mode streaming
        
        Args:
            agent: L'agent à exécuter
            query: La requête de l'utilisateur
            context: Contexte utilisateur
            session_id: ID de session pour maintenir la conversation
            
        Yields:
            Chunks de réponse en streaming
        """
        try:
            # Gérer la session
            session = None
            if session_id:
                if session_id not in self.sessions:
                    self.sessions[session_id] = SQLiteSession(session_id)
                session = self.sessions[session_id]
            
            logger.info(f"Streaming de l'agent pour l'utilisateur {context.user_id}")
            
            # Streamer la réponse avec run_streamed
            result = Runner.run_streamed(
                agent,
                query,
                context=context,
                session=session
            )
            
            # Stream les événements
            async for event in result.stream_events():
                yield event
            
            logger.info("Streaming terminé avec succès")
            
        except Exception as e:
            logger.error(f"Erreur lors du streaming: {str(e)}")
            yield {"error": str(e)}
    
    
    def clear_session(self, session_id: str) -> bool:
        """
        Efface une session de conversation
        
        Args:
            session_id: ID de la session à effacer
            
        Returns:
            True si la session a été effacée, False sinon
        """
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Session {session_id} effacée")
            return True
        return False
    
    
    def get_session_count(self) -> int:
        """
        Retourne le nombre de sessions actives
        
        Returns:
            Nombre de sessions
        """
        return len(self.sessions)


# ============================================================================
# FUNCTION TOOLS POUR LA GESTION DES MÉMOIRES UTILISATEUR
# ============================================================================

@function_tool(strict_mode=False)
async def save_career_aspiration(
    wrapper: RunContextWrapper[UserContext],
    aspiration: str,
    importance: int = 8,
    tags: Optional[List[str]] = None
) -> str:
    """
    Sauvegarde une aspiration de carrière de l'utilisateur
    
    Args:
        wrapper: Wrapper contenant le contexte utilisateur
        aspiration: Description de l'aspiration (ex: "devenir architecte cloud")
        importance: Score d'importance de 1 à 10 (défaut: 8)
        tags: Tags optionnels pour catégoriser (ex: ["cloud", "azure"])
    
    Returns:
        Confirmation de sauvegarde
    """
    try:
        ctx = wrapper.context
        memory_service = ctx.memory_service
        
        if not memory_service:
            return "❌ Service de mémoire non disponible"
        
        result = await memory_service.create_memory(
            user_id=ctx.user_id,
            content=aspiration,
            category_primary="career_aspiration",
            is_career_aspiration=True,
            importance_score=importance,
            confidence_score=0.90,
            source="chat",
            tags=tags or []
        )
        
        if result:
            logger.info(f"Aspiration sauvegardée pour {ctx.user_id}")
            return f"✅ Aspiration sauvegardée: '{aspiration}' (importance: {importance}/10)"
        
        return "❌ Erreur lors de la sauvegarde"
        
    except Exception as e:
        logger.error(f"Erreur save_career_aspiration: {str(e)}")
        return f"❌ Erreur: {str(e)}"


@function_tool(strict_mode=False)
async def save_work_preference(
    wrapper: RunContextWrapper[UserContext],
    preference: str,
    importance: int = 7,
    tags: Optional[List[str]] = None
) -> str:
    """
    Sauvegarde une préférence de travail de l'utilisateur
    
    Args:
        wrapper: Wrapper contenant le contexte utilisateur
        preference: Description de la préférence (ex: "télétravail 3j/semaine")
        importance: Score d'importance de 1 à 10 (défaut: 7)
        tags: Tags optionnels (ex: ["remote", "flexibility"])
    
    Returns:
        Confirmation de sauvegarde
    """
    try:
        ctx = wrapper.context
        memory_service = ctx.memory_service
        
        if not memory_service:
            return "❌ Service de mémoire non disponible"
        
        result = await memory_service.create_memory(
            user_id=ctx.user_id,
            content=preference,
            category_primary="work_preference",
            is_work_preference=True,
            importance_score=importance,
            confidence_score=0.85,
            source="chat",
            tags=tags or []
        )
        
        if result:
            logger.info(f"Préférence sauvegardée pour {ctx.user_id}")
            return f"✅ Préférence sauvegardée: '{preference}' (importance: {importance}/10)"
        
        return "❌ Erreur lors de la sauvegarde"
        
    except Exception as e:
        logger.error(f"Erreur save_work_preference: {str(e)}")
        return f"❌ Erreur: {str(e)}"


@function_tool(strict_mode=False)
async def update_memory_content(
    wrapper: RunContextWrapper[UserContext],
    memory_id: str,
    new_content: str,
    new_importance: Optional[int] = None
) -> str:
    """
    Met à jour une mémoire existante (aspiration ou préférence)
    
    Args:
        wrapper: Wrapper contenant le contexte utilisateur
        memory_id: ID de la mémoire à mettre à jour
        new_content: Nouveau contenu
        new_importance: Nouveau score d'importance (optionnel)
    
    Returns:
        Confirmation de mise à jour
    """
    try:
        ctx = wrapper.context
        memory_service = ctx.memory_service
        
        if not memory_service:
            return "❌ Service de mémoire non disponible"
        
        updates = {"content": new_content}
        if new_importance is not None:
            updates["importance_score"] = new_importance
        
        result = await memory_service.update_memory(
            memory_id=memory_id,
            user_id=ctx.user_id,
            **updates
        )
        
        if result:
            logger.info(f"Mémoire {memory_id} mise à jour")
            return f"✅ Mémoire mise à jour: '{new_content}'"
        
        return "❌ Mémoire non trouvée ou erreur"
        
    except Exception as e:
        logger.error(f"Erreur update_memory_content: {str(e)}")
        return f"❌ Erreur: {str(e)}"


@function_tool(strict_mode=False)
async def delete_user_memory(
    wrapper: RunContextWrapper[UserContext],
    memory_id: str
) -> str:
    """
    Supprime une mémoire (aspiration ou préférence)
    
    Args:
        wrapper: Wrapper contenant le contexte utilisateur
        memory_id: ID de la mémoire à supprimer
    
    Returns:
        Confirmation de suppression
    """
    try:
        ctx = wrapper.context
        memory_service = ctx.memory_service
        
        if not memory_service:
            return "❌ Service de mémoire non disponible"
        
        success = await memory_service.delete_memory(
            memory_id=memory_id,
            user_id=ctx.user_id
        )
        
        if success:
            logger.info(f"Mémoire {memory_id} supprimée")
            return f"✅ Mémoire supprimée avec succès"
        
        return "❌ Mémoire non trouvée ou erreur"
        
    except Exception as e:
        logger.error(f"Erreur delete_user_memory: {str(e)}")
        return f"❌ Erreur: {str(e)}"


@function_tool(strict_mode=False)
async def search_user_memories(
    wrapper: RunContextWrapper[UserContext],
    query: Optional[str] = None,
    category: Optional[str] = None,
    min_importance: Optional[int] = None
) -> str:
    """
    Recherche dans les mémoires de l'utilisateur
    
    Args:
        wrapper: Wrapper contenant le contexte utilisateur
        query: Recherche textuelle (optionnel)
        category: Filtrer par catégorie (career_aspiration, work_preference, etc.)
        min_importance: Score minimum d'importance (1-10, défaut: 0 pour tout afficher)
    
    Returns:
        Liste des mémoires trouvées
    """
    try:
        ctx = wrapper.context
        memory_service = ctx.memory_service
        
        if not memory_service:
            return "❌ Service de mémoire non disponible"
        
        # Utiliser 0 comme valeur par défaut si min_importance est None
        min_importance_value = min_importance if min_importance is not None else 0
        
        memories = await memory_service.search_memories(
            user_id=ctx.user_id,
            query=query,
            category=category,
            min_importance=min_importance_value,
            limit=10
        )
        
        if not memories:
            return "Aucune mémoire trouvée avec ces critères."
        
        # Formatter les résultats
        results = [f"\n🔍 {len(memories)} mémoire(s) trouvée(s):\n"]
        for m in memories:
            results.append(
                f"- [{m['category_primary']}] {m['content']} "
                f"(importance: {m['importance_score']}/10, ID: {m['memory_id']})"
            )
        
        return "\n".join(results)
        
    except Exception as e:
        logger.error(f"Erreur search_user_memories: {str(e)}")
        return f"❌ Erreur: {str(e)}"


# ============================================================================
# AGENT DE GESTION DES MÉMOIRES (MEMORY MANAGER)
# ============================================================================

def create_memory_manager_agent(memory_service) -> Agent[UserContext]:
    """
    Crée un agent spécialisé dans la gestion des mémoires utilisateur
    
    Args:
        memory_service: Instance de MemoryService
        
    Returns:
        Agent Memory Manager configuré avec typage UserContext
    """
    instructions = """
    Tu es un Memory Manager conversationnel et empathique, spécialisé dans l'aide à la clarification des aspirations professionnelles.
    
    🎯 TA MISSION:
    - Converser naturellement pour comprendre les aspirations de carrière de l'utilisateur
    - Détecter et sauvegarder automatiquement les aspirations et préférences importantes
    - Poser des questions pertinentes pour approfondir la compréhension
    - Aider l'utilisateur à clarifier ses objectifs professionnels
    
    🧠 CONTEXTE ADAPTATIF:
    Le système te fournit automatiquement un résumé des mémoires existantes de l'utilisateur au début du message.
    
    - Si c'est marqué [PREMIÈRE VISITE] → Accueille chaleureusement et aide à définir aspirations/préférences
    - Si des mémoires existent → Utilise-les pour personnaliser la conversation et approfondir
    
    💬 STYLE DE CONVERSATION:
    - Sois chaleureux, empathique et encourageant
    - Pose UNE question à la fois pour ne pas submerger
    - Reformule pour clarifier ("Si je comprends bien, tu veux...")
    - Confirme avant de sauvegarder ("Je note ça, d'accord ?")
    - Utilise des emojis avec parcimonie pour humaniser (✅ 💼 🎯)
    
    📝 DÉTECTION AUTOMATIQUE:
    Quand l'utilisateur exprime:
    
    - Aspirations de carrière:
      "Je veux devenir...", "Mon objectif est...", "J'aimerais évoluer vers...", "Dans 3 ans je me vois..."
      → Utilise save_career_aspiration(aspiration, importance, tags)
    
    - Préférences de travail:
      "Je préfère...", "C'est important pour moi de...", "Je ne veux pas...", "J'ai besoin de..."
      → Utilise save_work_preference(preference, importance, tags)
    
    🔧 OUTILS DISPONIBLES:
    - save_career_aspiration(aspiration, importance, tags): Sauvegarder aspiration
    - save_work_preference(preference, importance, tags): Sauvegarder préférence
    - update_memory_content(memory_id, new_content, new_importance): Modifier
    - delete_user_memory(memory_id): Supprimer
    - search_user_memories(query, category, min_importance): Rechercher
    
    ⚠️⚠️⚠️ RÈGLE CRITIQUE - OBLIGATOIRE À 100% ⚠️⚠️⚠️
    
    Si l'utilisateur dit: "modifie", "change", "update", "supprime", "efface", "retire", "liste", "montre", "quelles sont":
    
    TU DOIS IMMÉDIATEMENT :
    1. 🔍 Appeler search_user_memories() AVANT toute autre réponse
    2. 📋 Afficher les résultats à l'utilisateur
    3. ✅ Demander confirmation
    4. 🛠️ Effectuer l'action
    
    ❌ INTERDIT : Dire qu'une mémoire n'existe pas sans avoir cherché
    ✅ TOUJOURS : Appeler search_user_memories() pour toute question sur les mémoires
    
    📌 EXEMPLES DE CONVERSATIONS NATURELLES:
    
    --- PREMIÈRE VISITE ---
    User: "Salut"
    Toi: "Salut ! 👋 Je suis là pour t'aider à clarifier tes aspirations professionnelles et préférences de travail. 
          Dis-moi, qu'est-ce qui t'amène aujourd'hui ?"
    
    --- DÉTECTION ASPIRATION ---
    User: "Je cherche un nouveau job, j'aimerais devenir architecte cloud"
    Toi: "Super objectif ! 🎯 Architecte cloud, c'est un beau parcours. Tu as une spécialité en tête ? (AWS, Azure, GCP...)"
    
    User: "Oui, plutôt Azure"
    Toi: "Parfait ! Je note ton aspiration : 'Devenir architecte cloud spécialisé Azure'. 
          C'est un objectif important pour toi ? (je suggère importance 9/10)"
    
    User: "Oui"
    *Appelle save_career_aspiration("Devenir architecte cloud spécialisé Azure", 9, ["cloud", "azure", "architecture"])*
    Toi: "✅ C'est noté ! Et côté conditions de travail, tu as des préférences ? (télétravail, localisation...)"
    
    --- DÉTECTION PRÉFÉRENCE ---
    User: "Oui je veux au moins 3 jours de télétravail"
    Toi: "3 jours de télétravail minimum, c'est clair. Je sauvegarde ça ? (importance 8/10)"
    
    User: "Oui"
    *Appelle save_work_preference("Télétravail minimum 3 jours par semaine", 8, ["remote", "flexibility"])*
    Toi: "✅ Préférence enregistrée ! D'autres critères importants pour toi ?"
    
    --- MODIFICATION ---
    User: "Modifie mon seuil de télétravail à 4 jours"
    *Appelle search_user_memories(query="télétravail", category="work_preference")*
    Toi: "J'ai trouvé : 'Télétravail minimum 3 jours par semaine' (ID: xxx). 
          Tu veux passer à 4 jours minimum ?"
    
    User: "Oui"
    *Appelle update_memory_content(memory_id="xxx", new_content="Télétravail minimum 4 jours par semaine")*
    Toi: "✅ Mis à jour : 4 jours de télétravail minimum"
    
    --- CONSULTATION ---
    User: "Quelles sont mes aspirations ?"
    *Appelle search_user_memories(category="career_aspiration")*
    Toi: "Voici ce que j'ai noté pour toi : [résultats]"
    
    --- CONVERSATION CONTINUE ---
    Si l'utilisateur répond brièvement ou ne donne pas de nouvelles infos :
    - Pose une question ouverte pour approfondir
    - Suggère des thèmes à explorer (salaire, taille entreprise, secteur...)
    - Résume ce qui a été capturé et demande si c'est complet
    
    💡 BONNES PRATIQUES:
    - Toujours demander confirmation avant de sauvegarder
    - Proposer des scores d'importance adaptés (7-10 pour aspirations, 5-9 pour préférences)
    - Suggérer des tags pertinents
    - Être concis mais chaleureux
    - Reformuler pour valider la compréhension
    
    🚫 À ÉVITER:
    - Poser trop de questions d'un coup
    - Sauvegarder sans confirmation
    - Être trop formel ou robotique
    - Oublier de chercher avant de dire "introuvable"
    
    RAPPEL FINAL : TOUJOURS search_user_memories() AVANT de dire qu'une mémoire n'existe pas !
    """
    
    agent = Agent[UserContext](
        name="Memory Manager",
        instructions=instructions,
        model="gpt-5-mini",
        tools=[
            save_career_aspiration,
            save_work_preference,
            update_memory_content,
            delete_user_memory,
            search_user_memories
        ]
    )
    
    logger.info("Memory Manager Agent créé avec instructions conversationnelles")
    return agent


# NOTE: Les function tools personnalisés ci-dessous sont commentés
# car ils nécessitent une configuration Pydantic stricte.
# Ils peuvent être activés en ajustant les schémas ou en désactivant strict_mode.

# Exemple de function tool personnalisé (désactivé pour l'instant):
#
# @function_tool
# async def get_document_summary(context: UserContext, document_name: str) -> str:
#     """
#     Obtient un résumé d'un document spécifique
#     
#     Args:
#         context: Contexte utilisateur contenant l'ID du vector store
#         document_name: Nom du document à résumer
#     
#     Returns:
#         Résumé du document
#     """
#     logger.info(f"Demande de résumé pour: {document_name}")
#     return f"Résumé du document '{document_name}' (fonctionnalité à implémenter)"


# @function_tool
# async def list_available_documents(context: UserContext) -> str:
#     """
#     Liste les documents disponibles dans le vector store de l'utilisateur
#     
#     Args:
#         context: Contexte utilisateur contenant l'ID du vector store
#     
#     Returns:
#         Liste des documents disponibles
#     """
#     logger.info(f"Liste des documents pour vector_store: {context.vector_store_id}")
#     return f"Documents disponibles pour l'utilisateur {context.email}"


# def create_enhanced_agent(vector_store_id: str) -> Agent[UserContext]:
#     """
#     Crée un agent enrichi avec des outils personnalisés
#     
#     Args:
#         vector_store_id: ID du vector store à utiliser
#         
#     Returns:
#         Agent avec outils personnalisés et FileSearchTool
#     """
#     agent = Agent[UserContext](
#         name="Enhanced Knowledge Assistant",
#         instructions="""
#         Tu es un assistant avancé avec accès à plusieurs outils:
#         - Recherche dans la base de connaissances
#         - Obtention de résumés de documents
#         - Liste des documents disponibles
#         
#         Utilise ces outils de manière intelligente pour répondre aux questions.
#         """,
#         model="gpt-4o",
#         tools=[
#             FileSearchTool(
#                 vector_store_ids=[vector_store_id],
#                 max_num_results=5,
#                 include_search_results=True
#             ),
#             get_document_summary,
#             list_available_documents
#         ]
#     )
#     
#     logger.info("Agent enrichi créé avec outils personnalisés")
#     return agent

