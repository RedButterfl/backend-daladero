"""
Exemple simple d'utilisation des agents IA
Ce script montre comment utiliser les agents de manière programmatique
"""

import asyncio
from agent_service import AgentService, UserContext


async def example_basic_usage():
    """Exemple d'utilisation basique"""
    
    print("="*70)
    print("🤖 Exemple d'Utilisation des Agents IA")
    print("="*70)
    
    # Initialiser le service
    agent_service = AgentService()
    
    # Créer un contexte utilisateur (exemple)
    context = UserContext(
        user_id="example_user_123",
        email="user@example.com",
        vector_store_id="vs_example123456789"  # Remplacez par un vrai ID
    )
    
    # Exemple 1: Agent simple
    print("\n📝 Exemple 1: Knowledge Assistant")
    print("-" * 70)
    
    agent = agent_service.create_knowledge_assistant(
        vector_store_id=context.vector_store_id,
        max_results=5
    )
    
    print(f"Agent créé: {agent.name}")
    print(f"Modèle: {agent.model}")
    print(f"Outils: {[tool.name if hasattr(tool, 'name') else type(tool).__name__ for tool in agent.tools]}")
    
    # Pour exécuter l'agent (nécessite une connexion OpenAI valide):
    # result = await agent_service.run_agent(
    #     agent=agent,
    #     query="Quelles sont les informations principales ?",
    #     context=context
    # )
    # print(f"\nRéponse: {result['output']}")
    
    
    # Exemple 2: Research Specialist
    print("\n\n📝 Exemple 2: Research Specialist")
    print("-" * 70)
    
    research_agent = agent_service.create_research_specialist(
        vector_store_id=context.vector_store_id,
        domain="data science"
    )
    
    print(f"Agent créé: {research_agent.name}")
    print(f"Modèle: {research_agent.model}")
    
    
    # Exemple 3: Multi-Agent System
    print("\n\n📝 Exemple 3: Système Multi-Agents")
    print("-" * 70)
    
    multi_agent = agent_service.create_multi_agent_system(
        vector_store_id=context.vector_store_id
    )
    
    print(f"Agent de triage créé: {multi_agent.name}")
    print(f"Agents spécialisés disponibles: {len(multi_agent.handoffs)}")
    for handoff in multi_agent.handoffs:
        print(f"  - {handoff.name}")
    
    
    # Exemple 4: Sessions
    print("\n\n📝 Exemple 4: Gestion des Sessions")
    print("-" * 70)
    
    session_id = "conversation_exemple_123"
    print(f"Session ID: {session_id}")
    print(f"Sessions actives: {agent_service.get_session_count()}")
    
    # Pour utiliser avec une session:
    # result = await agent_service.run_agent(
    #     agent=agent,
    #     query="Première question",
    #     context=context,
    #     session_id=session_id
    # )
    
    # result2 = await agent_service.run_agent(
    #     agent=agent,
    #     query="Question de suivi",
    #     context=context,
    #     session_id=session_id  # Même session = contexte maintenu
    # )
    
    
    print("\n\n" + "="*70)
    print("✅ Exemples terminés !")
    print("="*70)
    print("\n💡 Pour exécuter réellement les agents:")
    print("   1. Assurez-vous d'avoir un vector_store_id valide")
    print("   2. Configurez OPENAI_API_KEY dans .env")
    print("   3. Décommentez les appels à run_agent()")
    print("\n📖 Documentation complète: AGENTS_GUIDE.md")


async def example_with_custom_instructions():
    """Exemple avec instructions personnalisées"""
    
    print("\n" + "="*70)
    print("⚙️  Exemple: Instructions Personnalisées")
    print("="*70)
    
    agent_service = AgentService()
    
    custom_instructions = """
    Tu es un expert en synthèse de documents.
    Règles strictes:
    - Réponds TOUJOURS en 3 points numérotés maximum
    - Sois extrêmement concis (max 50 mots par point)
    - Utilise des emojis pour rendre la réponse plus claire
    - Cite les sources entre [crochets]
    """
    
    agent = agent_service.create_knowledge_assistant(
        vector_store_id="vs_example",
        instructions=custom_instructions,
        max_results=3
    )
    
    print(f"Agent créé avec instructions personnalisées")
    print(f"Instructions: {custom_instructions[:100]}...")


def example_api_usage():
    """Exemple d'utilisation via API"""
    
    print("\n" + "="*70)
    print("🌐 Exemple: Utilisation via API")
    print("="*70)
    
    print("\n1. Requête simple:")
    print("""
    curl -X POST http://127.0.0.1:8000/agents/chat \\
      -H "Authorization: Bearer YOUR_TOKEN" \\
      -H "Content-Type: application/json" \\
      -d '{
        "query": "Résume mes documents",
        "agent_type": "knowledge_assistant"
      }'
    """)
    
    print("\n2. Avec session (conversation):")
    print("""
    curl -X POST http://127.0.0.1:8000/agents/chat \\
      -H "Authorization: Bearer YOUR_TOKEN" \\
      -H "Content-Type: application/json" \\
      -d '{
        "query": "Continue la discussion",
        "agent_type": "knowledge_assistant",
        "session_id": "ma_conversation"
      }'
    """)
    
    print("\n3. Streaming:")
    print("""
    curl -X POST http://127.0.0.1:8000/agents/stream \\
      -H "Authorization: Bearer YOUR_TOKEN" \\
      -H "Content-Type: application/json" \\
      -d '{
        "query": "Explique en détail",
        "agent_type": "research_specialist"
      }'
    """)


async def main():
    """Fonction principale"""
    
    # Exécuter les exemples
    await example_basic_usage()
    await example_with_custom_instructions()
    example_api_usage()
    
    print("\n\n🎉 Tous les exemples ont été affichés !")
    print("📝 Pour des tests complets: python3 test_agents.py")


if __name__ == "__main__":
    asyncio.run(main())
