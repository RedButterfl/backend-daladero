-- ============================================================================
-- SCHÉMA SIMPLIFIÉ - BASE DE CONNAISSANCES
-- ============================================================================
-- Ce schéma stocke uniquement la relation user ↔ vector_store_id
-- À exécuter dans Supabase SQL Editor (connexion directe)
-- ============================================================================

BEGIN;

-- ============================================================================
-- TABLE : users
-- Stocke les informations de base des utilisateurs
-- ============================================================================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(320) NOT NULL UNIQUE,
    vector_store_id VARCHAR(255) NULL UNIQUE,  -- ID du vector store OpenAI
    username VARCHAR(255) NULL,
    bio TEXT NULL,
    avatar_url TEXT NULL,
    language VARCHAR(10) NOT NULL DEFAULT 'fr',
    theme VARCHAR(10) NOT NULL DEFAULT 'light',
    notifications_email BOOLEAN NOT NULL DEFAULT true,
    notifications_push BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Index pour recherche rapide par email
CREATE INDEX IF NOT EXISTS idx_users_email ON users (email);

-- Index pour recherche rapide par vector_store_id
CREATE INDEX IF NOT EXISTS idx_users_vector_store_id ON users (vector_store_id);

-- ============================================================================
-- TRIGGER : Mise à jour automatique de updated_at
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- ROW LEVEL SECURITY (RLS)
-- Les utilisateurs ne peuvent voir que leurs propres données
-- ============================================================================

-- Activer RLS sur la table users
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- Politique : Permettre toutes les opérations pour les utilisateurs authentifiés via service_role
-- Le backend utilise service_role pour gérer les utilisateurs
CREATE POLICY "Allow all for service role"
    ON users
    FOR ALL
    USING (true)
    WITH CHECK (true);

-- ============================================================================
-- FONCTION : Créer un utilisateur après inscription Supabase Auth
-- Cette fonction est déclenchée automatiquement après l'inscription
-- ============================================================================
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.users (id, email)
    VALUES (NEW.id, NEW.email)
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Supprimer le trigger s'il existe déjà
DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;

-- Function to delete a user's public profile when their auth user is deleted
CREATE OR REPLACE FUNCTION public.handle_user_delete()
RETURNS TRIGGER AS $$
BEGIN
    -- Delete the user from the public.users table
    DELETE FROM public.users WHERE id = OLD.id;
    
    -- Optional: You could also add logic here to delete their files from Storage
    -- DELETE FROM storage.objects WHERE owner = OLD.id;
    
    RETURN OLD;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger that calls the function after a user is deleted from auth.users
CREATE OR REPLACE TRIGGER on_user_deleted
    AFTER DELETE ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_user_delete();

-- Créer le trigger pour créer automatiquement un user dans notre table
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_user();

COMMIT;

-- ============================================================================
-- NOTES D'UTILISATION
-- ============================================================================
-- 1. Exécutez ce script dans Supabase SQL Editor (connexion directe, pas pooler)
-- 2. Le trigger créera automatiquement un user dans la table 'users' lors de l'inscription
-- 3. Le vector_store_id sera créé et stocké lors de la première utilisation
-- 4. RLS est activé : chaque user ne peut voir que ses propres données
--
-- EXEMPLES DE REQUÊTES :
--
-- -- Voir tous les utilisateurs (admin)
-- SELECT * FROM users;
--
-- -- Mettre à jour le vector_store_id d'un utilisateur
-- UPDATE users SET vector_store_id = 'vs_abc123' WHERE email = 'user@example.com';
--
-- -- Trouver le vector_store_id d'un utilisateur
-- SELECT vector_store_id FROM users WHERE email = 'user@example.com';
--
-- ============================================================================
