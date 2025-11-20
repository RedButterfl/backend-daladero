# 💬 Memory Chat MVP - Documentation

## 🎯 Vue d'ensemble

Le **Memory Chat** est une interface conversationnelle intelligente qui permet aux utilisateurs de :
- Discuter naturellement de leurs aspirations professionnelles
- Sauvegarder automatiquement leurs préférences de travail
- Consulter, modifier et supprimer leurs mémoires via conversation
- Bénéficier d'un contexte adaptatif (l'IA se souvient des conversations précédentes)

## 🚀 Fonctionnalités implémentées

### ✅ Phase 1 - Backend Core (TERMINÉ)

1. **Endpoint non-streaming** : `POST /api/v1/agents/memory-chat`
   - Conversation classique (réponse complète)
   - Injection automatique du contexte mémoire
   - Support des sessions (session_id optionnel)

2. **Endpoint streaming** : `POST /api/v1/agents/memory-chat/stream`
   - Réponse en temps réel (Server-Sent Events)
   - Détection des appels d'outils (save, update, delete)
   - Format SSE standard pour intégration frontend

3. **Contexte mémoire adaptatif**
   - Résumé automatique des mémoires existantes injecté dans le prompt
   - Détection première visite vs utilisateur récurrent
   - Catégorisation : aspirations, préférences, salaire, localisation

4. **Instructions IA conversationnelles**
   - Ton chaleureux et empathique
   - Questions progressives (une à la fois)
   - Confirmation avant sauvegarde
   - Détection automatique aspirations/préférences

## 📐 Architecture technique

```
┌─────────────────────────────────────────────────────────┐
│                    FRONTEND (React)                     │
│  - Interface chat                                       │
│  - Appel API /memory-chat/stream (SSE)                 │
│  - Affichage mémoires sidebar                           │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│                 FASTAPI BACKEND (main.py)               │
│  POST /api/v1/agents/memory-chat        (non-streaming) │
│  POST /api/v1/agents/memory-chat/stream (streaming)     │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│              AGENT SERVICE (agent_service.py)           │
│  - create_memory_manager_agent()                        │
│  - run_agent() / stream_agent()                         │
│  - Gestion sessions SQLite                              │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│           MEMORY SERVICE (memory_service.py)            │
│  - get_user_memory_summary() → Contexte adaptatif       │
│  - create_memory(), update_memory(), delete_memory()    │
│  - search_memories()                                    │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│              SUPABASE (user_memories table)             │
│  - Stockage persistant                                  │
│  - RLS (Row Level Security)                             │
└─────────────────────────────────────────────────────────┘
```

## 🔌 API Endpoints

### 1. Chat Non-Streaming

**Endpoint** : `POST /api/v1/agents/memory-chat`

**Headers** :
```http
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

**Body** :
```json
{
  "query": "Salut, je cherche un nouveau job",
  "session_id": "optional-uuid-for-context"
}
```

**Response** :
```json
{
  "success": true,
  "output": "Salut ! 👋 Je suis là pour t'aider...",
  "agent_name": "Memory Manager",
  "session_id": "generated-or-provided-uuid",
  "timestamp": "2025-11-17T10:30:00Z",
  "metadata": {
    "user_id": "xxx",
    "vector_store_id": "vs_xxx"
  }
}
```

---

### 2. Chat Streaming (SSE)

**Endpoint** : `POST /api/v1/agents/memory-chat/stream`

**Headers** :
```http
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
Accept: text/event-stream
```

**Body** :
```json
{
  "query": "Je veux devenir data scientist",
  "session_id": "optional-uuid"
}
```

**Response (Server-Sent Events)** :
```
data: {"type": "token", "content": "Super", "session_id": "xxx"}

data: {"type": "token", "content": " objectif", "session_id": "xxx"}

data: {"type": "tool_call_start", "tool": "save_career_aspiration", "session_id": "xxx"}

data: {"type": "tool_call_end", "tool": "save_career_aspiration", "result": "✅ Aspiration sauvegardée", "session_id": "xxx"}

data: {"type": "token", "content": "!", "session_id": "xxx"}

data: {"type": "done", "session_id": "xxx"}
```

**Types d'events** :
- `token` : Token de texte généré par l'IA
- `tool_call_start` : Début d'un appel d'outil
- `tool_call_end` : Fin d'un appel d'outil avec résultat
- `done` : Fin du streaming
- `error` : Erreur survenue

## 🧠 Contexte mémoire adaptatif

Le système injecte automatiquement un résumé des mémoires avant chaque message :

**Première visite** :
```
[PREMIÈRE VISITE] L'utilisateur n'a encore aucune mémoire sauvegardée. 
Accueille-le chaleureusement et aide-le à définir ses aspirations et préférences.

[MESSAGE UTILISATEUR]
Salut
```

**Utilisateur avec mémoires** :
```
[CONTEXTE UTILISATEUR] Total: 3 mémoires sauvegardées

🎯 ASPIRATIONS DE CARRIÈRE:
  - Devenir architecte cloud spécialisé Azure (importance: 9/10)

💼 PRÉFÉRENCES DE TRAVAIL:
  - Télétravail minimum 3 jours par semaine (importance: 8/10)
  - Ne pas accepter un salaire inférieur à 45 000 euros (importance: 9/10)

[INSTRUCTION] Utilise ces informations pour personnaliser ta conversation.

[MESSAGE UTILISATEUR]
Quelles sont mes préférences déjà enregistrées ?
```

## 💡 Exemples de conversations

### Scénario 1 : Première interaction

```
User: "Salut"
IA: "Salut ! 👋 Je suis là pour t'aider à clarifier tes aspirations 
     professionnelles et préférences de travail. Dis-moi, qu'est-ce 
     qui t'amène aujourd'hui ?"

User: "Je cherche un nouveau job"
IA: "D'accord ! Quel type de poste t'intéresse ?"

User: "J'aimerais évoluer vers de l'architecture cloud"
IA: "Super objectif ! 🎯 Architecte cloud, c'est un beau parcours. 
     Tu as une spécialité en tête ? (AWS, Azure, GCP...)"

User: "Azure principalement"
IA: "Parfait ! Je note ton aspiration : 'Devenir architecte cloud 
     spécialisé Azure'. C'est un objectif important pour toi ? 
     (je suggère importance 9/10)"

User: "Oui, sauvegarde ça"
[Tool call: save_career_aspiration("Devenir architecte cloud...", 9, ["cloud", "azure"])]
IA: "✅ C'est noté ! Et côté conditions de travail, tu as des 
     préférences ? (télétravail, localisation...)"
```

### Scénario 2 : Modification de mémoire

```
User: "Modifie mon seuil de télétravail à 4 jours"
[Tool call: search_user_memories(query="télétravail", category="work_preference")]
IA: "J'ai trouvé : 'Télétravail minimum 3 jours par semaine' (ID: xxx). 
     Tu veux passer à 4 jours minimum ?"

User: "Oui"
[Tool call: update_memory_content(memory_id="xxx", new_content="Télétravail minimum 4 jours...")]
IA: "✅ Mis à jour : 4 jours de télétravail minimum"
```

### Scénario 3 : Consultation

```
User: "Liste mes préférences"
[Tool call: search_user_memories(category="work_preference")]
IA: "Voici tes préférences enregistrées :
     - Télétravail minimum 4 jours par semaine (importance: 8/10)
     - Ne pas accepter un salaire inférieur à 45 000 euros (importance: 9/10)
     
     Tu veux en ajouter d'autres ?"
```

## 🧪 Tests

### Test rapide avec curl

```bash
# 1. Obtenir un token
python3 generate_test_token.py

# 2. Tester l'endpoint non-streaming
curl -X POST http://127.0.0.1:8000/api/v1/agents/memory-chat \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"query": "Salut, je cherche un job"}' | jq '.'

# 3. Tester le streaming
curl -N http://127.0.0.1:8000/api/v1/agents/memory-chat/stream \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"query": "Je veux devenir data scientist"}'
```

### Script de test automatisé

```bash
chmod +x test_memory_chat.sh
./test_memory_chat.sh <access_token>
```

## 🎨 Intégration Frontend (TODO)

### Exemple React avec SSE

```javascript
const chatWithMemoryManager = async (message, sessionId) => {
  const response = await fetch('/api/v1/agents/memory-chat/stream', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ query: message, session_id: sessionId })
  });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    const chunk = decoder.decode(value);
    const lines = chunk.split('\n');

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const data = JSON.parse(line.substring(6));
        
        if (data.type === 'token') {
          // Afficher le token dans le chat
          appendToChat(data.content);
        } else if (data.type === 'tool_call_end') {
          // Afficher un badge "✅ Mémoire sauvegardée"
          showMemorySavedBadge(data.result);
        } else if (data.type === 'done') {
          // Fin du streaming
          break;
        }
      }
    }
  }
};
```

## 📊 Métriques de succès MVP

- ✅ L'utilisateur peut converser naturellement (ton empathique)
- ✅ Les aspirations/préférences sont détectées automatiquement
- ✅ Confirmation avant sauvegarde
- ✅ Le contexte est maintenu entre les messages (sessions)
- ✅ Streaming fonctionne (réponse en temps réel)
- ✅ Recherche avant modification/suppression (règle critique respectée)

## 🔧 Configuration

Les paramètres suivants peuvent être ajustés :

**Dans `memory_service.py::get_user_memory_summary()`** :
- `max_items_per_category` : Nombre max d'items par catégorie (défaut: 3)

**Dans `agent_service.py::create_memory_manager_agent()`** :
- `model` : Modèle GPT à utiliser (défaut: gpt-5-mini)
- Instructions personnalisées selon le cas d'usage

**Limites (TODO)** :
- Session timeout : 30 min inactivité
- Max messages par session : 50
- Rate limiting : 10 req/min par user

## 🚧 Améliorations futures (POST-MVP)

1. **Multi-agents avec handoffs**
   - Triage Agent → Memory Manager / Career Advisor / Profile Builder

2. **Résumé de session**
   - Génération automatique en fin de conversation
   - "Aujourd'hui on a noté : X aspirations, Y préférences"

3. **Questions proactives**
   - Si silence > 30s, proposer des thèmes à explorer
   - "Veux-tu parler de tes attentes salariales ?"

4. **Détection de contradictions**
   - "Tu as dit X mais aussi Y, on clarifie ?"

5. **Export des mémoires**
   - PDF / JSON / Markdown

6. **Analytics**
   - Nombre de mémoires par user
   - Catégories les plus remplies
   - Temps moyen de conversation

## 📚 Documentation SDK OpenAI Agents

Pour aller plus loin :
- `Doc_OpenAIAgentSdk/08_Python_Agents_Guide.md` - Guide complet des agents
- `Doc_OpenAIAgentSdk/23_Python_Sessions_Guide.md` - Gestion des sessions
- `Doc_OpenAIAgentSdk/25_Python_Tools_Guide.md` - Création d'outils personnalisés

## ❓ Troubleshooting

**L'IA ne sauvegarde pas les mémoires** :
- Vérifier que `memory_service` est bien passé dans le `UserContext`
- Vérifier les logs : `logger.info("Aspiration sauvegardée...")`

**Le contexte n'est pas injecté** :
- Vérifier l'appel `await memory_service.get_user_memory_summary(user_id)`
- Vérifier que le message enrichi est bien utilisé dans `Runner.run()`

**Le streaming ne fonctionne pas** :
- Vérifier les headers : `Accept: text/event-stream`
- Utiliser `curl -N` pour désactiver le buffering
- Vérifier que `StreamingResponse` est retourné

**Erreur "Session not found"** :
- Les sessions sont stockées en mémoire (SQLiteSession)
- Redémarrer le serveur efface les sessions
- Pour persister : implémenter un store Redis ou fichier

---

## 🎉 Résumé

Le Memory Chat MVP est **opérationnel** et prêt pour présentation :

✅ Backend complet (non-streaming + streaming)
✅ Contexte adaptatif intelligent
✅ Instructions IA conversationnelles
✅ Tests manuels disponibles
⏳ Frontend minimal à intégrer (next step)

**Pour lancer** :
```bash
cd backend
./start.sh
```

**Pour tester** :
```bash
./test_memory_chat.sh $(python3 generate_test_token.py | grep "access_token" | cut -d'"' -f4)
```

🚀 **Prêt pour la démo !**
