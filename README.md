# Backend - API d'Authentification & Vector Store

## Description

API RESTful complète construite avec FastAPI et Supabase. Fournit des endpoints pour :
- **Authentification** : Inscription, connexion, gestion des utilisateurs
- **Vector Stores** : Gestion des vector stores OpenAI par utilisateur
- **Base de données** : PostgreSQL via Supabase avec RLS

## Fonctionnalités

### Authentification
- ✅ Inscription avec email et mot de passe
- ✅ Connexion sécurisée
- ✅ Gestion des sessions avec JWT
- ✅ Validation des données avec Pydantic
- ✅ Documentation API automatique (Swagger/OpenAPI)
- ✅ Support CORS pour le frontend

### Vector Stores
- ✅ Création automatique de vector store par utilisateur
- ✅ Stockage du vector_store_id dans la base de données
- ✅ Récupération du vector store existant
- ✅ Intégration avec OpenAI API

### Base de données
- ✅ Schéma PostgreSQL optimisé
- ✅ Row Level Security (RLS)
- ✅ Triggers automatiques
- ✅ Index pour performance

## Structure des fichiers

```
backend/
├── main.py                 # Application FastAPI principale
├── models.py               # Modèles Pydantic
├── database.py             # Service de base de données
├── schema.sql              # Schéma SQL
├── test_api.py             # Tests automatisés
├── requirements.txt        # Dépendances Python
├── .env.example           # Exemple de configuration
├── .env                   # Configuration (à configurer)
├── README.md              # Ce fichier
├── DATABASE.md            # Documentation base de données
├── API_VECTORSTORE.md     # Guide API vector stores
└── SETUP_COMPLETE.md      # Checklist complète
```

## Prérequis

- Python 3.8 ou supérieur
- pip (gestionnaire de paquets Python)
- Un compte [Supabase](https://supabase.com) avec un projet configuré
- Une clé API [OpenAI](https://platform.openai.com)

## Installation

### 1. Créer un environnement virtuel Python

```bash
# Se placer dans le dossier backend
cd backend

# Créer l'environnement virtuel
python3 -m venv .venv

# Activer l'environnement virtuel
# Sur macOS/Linux :
source .venv/bin/activate

# Sur Windows :
# .venv\Scripts\activate
```

### 2. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 3. Configuration de Supabase

#### Obtenir vos clés Supabase :

1. Connectez-vous à [Supabase](https://supabase.com)
2. Créez un nouveau projet ou sélectionnez un projet existant
3. Allez dans **Settings** > **API**
4. Copiez :
   - **URL** : votre URL de projet
   - **anon public** : votre clé publique

#### Configurer les variables d'environnement :

```bash
# Copier le fichier d'exemple
cp .env.example .env

# Éditer le fichier .env avec vos clés
nano .env
# ou
code .env
```

Contenu du fichier `.env` :
```env
SUPABASE_URL=https://votre-projet.supabase.co
SUPABASE_ANON_KEY=votre_cle_anon_ici
```

### 4. Configuration de l'authentification Supabase (optionnel)

Par défaut, Supabase envoie un email de confirmation lors de l'inscription. Pour désactiver cette fonctionnalité en développement :

1. Allez dans **Authentication** > **Providers** > **Email**
2. Désactivez "Confirm email"

## Lancement du serveur

### Mode développement (avec rechargement automatique)

```bash
# Assurez-vous que l'environnement virtuel est activé
source .venv/bin/activate  # macOS/Linux

# Lancer le serveur
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Mode production

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Le serveur sera accessible sur `http://localhost:8000`

## Documentation API

Une fois le serveur lancé, accédez à la documentation interactive :

- **Swagger UI** : http://localhost:8000/docs
- **ReDoc** : http://localhost:8000/redoc

## Endpoints disponibles

### GET `/`
Endpoint racine pour vérifier l'état de l'API

**Réponse :**
```json
{
  "message": "API d'Authentification",
  "status": "running",
  "endpoints": {
    "signup": "/auth/signup",
    "login": "/auth/login",
    "health": "/health"
  }
}
```

### GET `/health`
Vérifier l'état de santé de l'API et la connexion Supabase

**Réponse :**
```json
{
  "status": "healthy",
  "supabase": "connected"
}
```

### POST `/auth/signup`
Inscription d'un nouvel utilisateur

**Requête :**
```json
{
  "email": "user@example.com",
  "password": "motdepasse123"
}
```

**Réponse (201 Created) :**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": "uuid-de-l-utilisateur",
    "email": "user@example.com",
    "created_at": "2024-01-01T00:00:00"
  }
}
```

### POST `/auth/login`
Connexion d'un utilisateur existant

**Requête :**
```json
{
  "email": "user@example.com",
  "password": "motdepasse123"
}
```

**Réponse (200 OK) :**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": "uuid-de-l-utilisateur",
    "email": "user@example.com",
    "created_at": "2024-01-01T00:00:00"
  }
}
```

### POST `/auth/logout`
Déconnexion de l'utilisateur

**Réponse :**
```json
{
  "message": "Déconnexion réussie"
}
```

## Tests avec curl

```bash
# Test de santé
curl http://localhost:8000/health

# Inscription
curl -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"password123"}'

# Connexion
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"password123"}'
```

## Gestion des erreurs

L'API retourne des codes HTTP standards :

- **200** : Succès
- **201** : Créé avec succès
- **400** : Requête invalide
- **401** : Non autorisé
- **500** : Erreur serveur

Exemple de réponse d'erreur :
```json
{
  "detail": "Email ou mot de passe incorrect"
}
```

## Sécurité

⚠️ **Important pour la production** :

1. **HTTPS** : Utilisez toujours HTTPS en production
2. **CORS** : Limitez les origines autorisées dans `CORSMiddleware`
3. **Variables d'environnement** : Ne committez JAMAIS le fichier `.env`
4. **Validation** : Les mots de passe doivent contenir au moins 6 caractères (ajustez selon vos besoins)
5. **Rate limiting** : Ajoutez un rate limiter pour éviter les attaques par force brute
6. **Logging** : Implémentez un système de logging robuste

## Dépannage

### Erreur "Module not found"
```bash
# Vérifiez que l'environnement virtuel est activé
source .venv/bin/activate

# Réinstallez les dépendances
pip install -r requirements.txt
```

### Erreur "Les variables d'environnement doivent être définies"
```bash
# Vérifiez que le fichier .env existe et contient les bonnes valeurs
cat .env
```

### Erreur CORS
Si le frontend ne peut pas se connecter au backend :
- Vérifiez que le backend est bien lancé sur le port 8000
- Vérifiez la configuration CORS dans `main.py`
- Vérifiez l'URL dans le frontend (`app.js`)

### Erreur de connexion Supabase
- Vérifiez que vos clés Supabase sont correctes
- Vérifiez que votre projet Supabase est actif
- Testez l'endpoint `/health` pour diagnostiquer

## Développement

### Ajouter de nouvelles fonctionnalités

1. Créez de nouveaux endpoints dans `main.py`
2. Ajoutez les modèles Pydantic nécessaires
3. Mettez à jour la documentation

### Structure recommandée pour un projet plus grand

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models.py       # Modèles Pydantic
│   ├── database.py     # Configuration DB
│   ├── auth.py         # Logique d'authentification
│   └── routers/
│       └── auth.py     # Routes d'authentification
├── tests/
│   └── test_auth.py
├── requirements.txt
└── .env
```

## Ressources

- [Documentation FastAPI](https://fastapi.tiangolo.com/)
- [Documentation Supabase Python](https://supabase.com/docs/reference/python/introduction)
- [Pydantic Documentation](https://docs.pydantic.dev/)
#   b a c k e n d - d a l a d e r o  
 