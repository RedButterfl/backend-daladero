# 📊 Guide de Configuration de la Base de Données

## Vue d'ensemble

Ce projet utilise une base de données PostgreSQL via Supabase pour stocker la relation entre les utilisateurs et leurs vector stores OpenAI.

---

## 🗃️ Schéma de Base de Données

### Table `users`

Stocke les informations de base des utilisateurs et leur vector_store_id.

| Colonne           | Type         | Description                                         |
|-------------------|--------------|-----------------------------------------------------|
| `id`              | UUID         | ID unique (synchronisé avec Supabase Auth)          |
| `email`           | VARCHAR(320) | Email unique de l'utilisateur                       |
| `vector_store_id` | VARCHAR(255) | ID du vector store OpenAI (NULL si pas encore créé) |
| `created_at`      | TIMESTAMP    | Date de création                                    |
| `updated_at`      | TIMESTAMP    | Date de dernière modification                       |

### Index

- `idx_users_email` : Recherche rapide par email
- `idx_users_vector_store_id` : Recherche rapide par vector_store_id

---

## 🚀 Installation du Schéma

### Étape 1 : Se connecter à Supabase

1. Allez sur https://supabase.com
2. Sélectionnez votre projet
3. Cliquez sur **SQL Editor** dans la barre latérale

### Étape 2 : Exécuter le script SQL

1. Ouvrez le fichier `schema.sql`
2. Copiez tout le contenu
3. Collez-le dans l'éditeur SQL de Supabase
4. Cliquez sur **Run** (▶️)

✅ Vous devriez voir le message : "Success. No rows returned"

### Étape 3 : Vérifier l'installation

Exécutez cette requête pour vérifier que la table existe :

```sql
SELECT * FROM users;
```

Vous devriez voir une table vide (0 rows).

---

## 🔐 Row Level Security (RLS)

Le schéma inclut des politiques RLS pour la sécurité :

### Politiques configurées :

1. **SELECT** : Les utilisateurs ne peuvent voir que leurs propres données
2. **UPDATE** : Les utilisateurs ne peuvent modifier que leurs propres données
3. **INSERT** : Permet l'insertion lors de l'inscription (via trigger)

### Trigger automatique

Un trigger `on_auth_user_created` crée automatiquement une ligne dans `users` quand un utilisateur s'inscrit via Supabase Auth.

---

## 📝 Opérations CRUD

### Créer un utilisateur (automatique)

Lors de l'inscription via `/auth/signup`, le trigger crée automatiquement l'entrée.

### Lire le profil d'un utilisateur

```python
# Via l'API
GET /user/profile
Authorization: Bearer <token>
```

### Mettre à jour le vector_store_id

```python
# Via l'API (automatique lors de la création du vector store)
POST /vectorstore/create
Authorization: Bearer <token>
```

### Requêtes SQL directes (admin)

```sql
-- Voir tous les utilisateurs
SELECT id, email, vector_store_id, created_at 
FROM users 
ORDER BY created_at DESC;

-- Trouver un utilisateur par email
SELECT * FROM users WHERE email = 'user@example.com';

-- Compter les utilisateurs avec un vector store
SELECT COUNT(*) FROM users WHERE vector_store_id IS NOT NULL;

-- Mettre à jour manuellement un vector_store_id
UPDATE users 
SET vector_store_id = 'vs_abc123' 
WHERE email = 'user@example.com';
```

---

## 🧪 Tests

### Test 1 : Vérifier la table

```sql
-- Afficher la structure de la table
SELECT 
    column_name, 
    data_type, 
    is_nullable
FROM information_schema.columns
WHERE table_name = 'users'
ORDER BY ordinal_position;
```

### Test 2 : Tester le trigger

```sql
-- Simuler l'insertion d'un utilisateur
INSERT INTO auth.users (id, email)
VALUES (gen_random_uuid(), 'test@example.com')
RETURNING id;

-- Vérifier que l'utilisateur a été créé dans la table users
SELECT * FROM users WHERE email = 'test@example.com';
```

### Test 3 : Tester RLS

```sql
-- Se connecter en tant qu'utilisateur spécifique
SET request.jwt.claim.sub = '<user_id>';

-- Essayer de voir les données (devrait voir uniquement ses données)
SELECT * FROM users;
```

---

## 🔄 Migrations Futures

Pour ajouter de nouvelles colonnes :

```sql
-- Exemple : Ajouter une colonne 'subscription_tier'
ALTER TABLE users 
ADD COLUMN subscription_tier VARCHAR(50) DEFAULT 'free';

-- Créer un index si nécessaire
CREATE INDEX idx_users_subscription_tier 
ON users (subscription_tier);
```

---

## 🛠️ Maintenance

### Nettoyer les utilisateurs sans vector store

```sql
-- Afficher les utilisateurs sans vector store (plus de 30 jours)
SELECT id, email, created_at
FROM users
WHERE vector_store_id IS NULL
AND created_at < NOW() - INTERVAL '30 days';

-- Supprimer (attention !)
DELETE FROM users
WHERE vector_store_id IS NULL
AND created_at < NOW() - INTERVAL '30 days';
```

### Statistiques

```sql
-- Nombre total d'utilisateurs
SELECT COUNT(*) as total_users FROM users;

-- Utilisateurs avec vector store
SELECT 
    COUNT(*) as total,
    COUNT(vector_store_id) as with_vs,
    COUNT(*) - COUNT(vector_store_id) as without_vs
FROM users;

-- Utilisateurs par date
SELECT 
    DATE(created_at) as date,
    COUNT(*) as new_users
FROM users
GROUP BY DATE(created_at)
ORDER BY date DESC
LIMIT 30;
```

---

## 🆘 Dépannage

### Erreur : "relation users does not exist"

✅ **Solution** : Exécutez le fichier `schema.sql` dans Supabase SQL Editor

### Erreur : "permission denied for table users"

✅ **Solution** : Vérifiez que RLS est correctement configuré. Réexécutez les politiques RLS du fichier `schema.sql`

### Le trigger ne crée pas d'utilisateur

✅ **Solution** : Vérifiez que le trigger existe :

```sql
SELECT * FROM pg_trigger WHERE tgname = 'on_auth_user_created';
```

Si absent, réexécutez la partie trigger du fichier `schema.sql`

### Les utilisateurs ne peuvent pas voir leurs données

✅ **Solution** : Vérifiez les politiques RLS :

```sql
SELECT * FROM pg_policies WHERE tablename = 'users';
```

---

## 📚 Ressources

- [Supabase Database Documentation](https://supabase.com/docs/guides/database)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Row Level Security Guide](https://supabase.com/docs/guides/auth/row-level-security)

---

## ✅ Checklist de Configuration

- [ ] Script `schema.sql` exécuté dans Supabase
- [ ] Table `users` créée
- [ ] Index créés
- [ ] Trigger `on_auth_user_created` actif
- [ ] RLS activé et politiques configurées
- [ ] Test d'inscription créé avec succès un utilisateur
- [ ] Variables d'environnement configurées dans `.env`

**🎉 Votre base de données est prête !**
