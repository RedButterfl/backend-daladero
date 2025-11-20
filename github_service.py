"""
GitHub OAuth Integration Service
Handles GitHub App OAuth flow, token management, and repository access
"""

import os
import time
import jwt
import httpx
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from loguru import logger
from supabase import Client

class GitHubService:
    """Service for GitHub OAuth integration and repository access"""
    
    def __init__(self, supabase_client: Client):
        self.supabase = supabase_client
        self.client_id = os.getenv("GITHUB_CLIENT_ID")
        self.client_secret = os.getenv("GITHUB_CLIENT_SECRET")
        self.private_key_path = os.getenv("GITHUB_PRIVATE_KEY_PATH")
        self.app_id = os.getenv("GITHUB_APP_ID")
        self.callback_url = os.getenv("GITHUB_CALLBACK_URL")
        
        logger.info(f"GitHubService initialized with client_id={self.client_id}")
    
    def _load_private_key(self) -> str:
        """Load GitHub App private key from file"""
        try:
            with open(self.private_key_path, 'r') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to load private key: {e}")
            raise
    
    def get_authorization_url(self, user_id: str, state: Optional[str] = None) -> str:
        """
        Generate GitHub OAuth authorization URL
        
        Args:
            user_id: User ID to associate with the OAuth flow
            state: Optional state parameter for CSRF protection
            
        Returns:
            Authorization URL to redirect user to
        """
        if not state:
            state = f"{user_id}:{int(time.time())}"
        
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.callback_url,
            "state": state,
            "scope": "repo read:user user:email"  # Request necessary scopes
        }
        
        query_string = "&".join([f"{k}={v}" for k, v in params.items()])
        auth_url = f"https://github.com/login/oauth/authorize?{query_string}"
        
        logger.info(f"Generated GitHub auth URL for user {user_id}")
        return auth_url
    
    async def exchange_code_for_token(self, code: str) -> Dict[str, Any]:
        """
        Exchange authorization code for access token
        
        Args:
            code: Authorization code from GitHub callback
            
        Returns:
            Token response containing access_token, refresh_token, etc.
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://github.com/login/oauth/access_token",
                json={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "code": code,
                    "redirect_uri": self.callback_url
                },
                headers={"Accept": "application/json"}
            )
            response.raise_for_status()
            token_data = response.json()
            
            logger.info(f"Successfully exchanged code for GitHub access token")
            return token_data
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """
        Get GitHub user information using access token
        
        Args:
            access_token: GitHub OAuth access token
            
        Returns:
            User information from GitHub API
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.github.com/user",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28"
                }
            )
            response.raise_for_status()
            user_data = response.json()
            
            logger.info(f"Retrieved GitHub user info: {user_data.get('login')}")
            return user_data
    
    async def get_user_repos(self, access_token: str, page: int = 1, per_page: int = 30) -> List[Dict[str, Any]]:
        """
        Get user's GitHub repositories
        
        Args:
            access_token: GitHub OAuth access token
            page: Page number for pagination
            per_page: Number of repos per page
            
        Returns:
            List of repository information
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"https://api.github.com/user/repos?page={page}&per_page={per_page}&sort=updated",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28"
                }
            )
            response.raise_for_status()
            repos = response.json()
            
            logger.info(f"Retrieved {len(repos)} GitHub repositories")
            return repos
    
    async def get_repo_contents(
        self, 
        access_token: str, 
        owner: str, 
        repo: str, 
        path: str = ""
    ) -> List[Dict[str, Any]]:
        """
        Get repository contents at a specific path
        
        Args:
            access_token: GitHub OAuth access token
            owner: Repository owner
            repo: Repository name
            path: Path within repository (default: root)
            
        Returns:
            List of files/directories at the path
        """
        async with httpx.AsyncClient() as client:
            url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
            response = await client.get(
                url,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28"
                }
            )
            response.raise_for_status()
            contents = response.json()
            
            if isinstance(contents, dict):
                contents = [contents]
            
            logger.info(f"Retrieved {len(contents)} items from {owner}/{repo}/{path}")
            return contents
    
    async def get_file_content(
        self, 
        access_token: str, 
        owner: str, 
        repo: str, 
        path: str
    ) -> str:
        """
        Get raw file content from repository
        
        Args:
            access_token: GitHub OAuth access token
            owner: Repository owner
            repo: Repository name
            path: File path in repository
            
        Returns:
            Raw file content as string
        """
        async with httpx.AsyncClient() as client:
            # Use raw content URL
            url = f"https://raw.githubusercontent.com/{owner}/{repo}/main/{path}"
            response = await client.get(
                url,
                headers={"Authorization": f"Bearer {access_token}"}
            )
            
            if response.status_code == 404:
                # Try master branch if main doesn't exist
                url = f"https://raw.githubusercontent.com/{owner}/{repo}/master/{path}"
                response = await client.get(
                    url,
                    headers={"Authorization": f"Bearer {access_token}"}
                )
            
            response.raise_for_status()
            content = response.text
            
            logger.info(f"Retrieved file content from {owner}/{repo}/{path} ({len(content)} bytes)")
            return content
    
    async def store_integration(
        self, 
        user_id: str, 
        access_token: str, 
        refresh_token: Optional[str],
        github_user_id: int,
        github_username: str,
        expires_at: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Store GitHub integration in database
        
        Args:
            user_id: Supabase user ID
            access_token: GitHub OAuth access token
            refresh_token: GitHub refresh token (if available)
            github_user_id: GitHub user ID
            github_username: GitHub username
            expires_at: Token expiration time
            
        Returns:
            Stored integration record
        """
        integration_data = {
            "user_id": user_id,
            "provider": "github",
            "provider_user_id": str(github_user_id),
            "provider_username": github_username,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": expires_at.isoformat() if expires_at else None,
            "updated_at": datetime.utcnow().isoformat()
        }
        
        # Upsert integration (update if exists, insert if not)
        result = self.supabase.table("user_integrations").upsert(
            integration_data,
            on_conflict="user_id,provider"
        ).execute()
        
        logger.info(f"Stored GitHub integration for user {user_id}")
        return result.data[0] if result.data else {}
    
    async def get_integration(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get stored GitHub integration for user
        
        Args:
            user_id: Supabase user ID
            
        Returns:
            Integration record or None if not found
        """
        result = self.supabase.table("user_integrations").select("*").eq(
            "user_id", user_id
        ).eq("provider", "github").execute()
        
        if result.data:
            logger.info(f"Found GitHub integration for user {user_id}")
            return result.data[0]
        
        logger.info(f"No GitHub integration found for user {user_id}")
        return None
    
    async def delete_integration(self, user_id: str) -> bool:
        """
        Delete GitHub integration for user
        
        Args:
            user_id: Supabase user ID
            
        Returns:
            True if deleted successfully
        """
        result = self.supabase.table("user_integrations").delete().eq(
            "user_id", user_id
        ).eq("provider", "github").execute()
        
        logger.info(f"Deleted GitHub integration for user {user_id}")
        return True
    
    async def get_readme(self, access_token: str, owner: str, repo: str) -> Optional[str]:
        """
        Get README content from a repository
        
        Args:
            access_token: GitHub OAuth access token
            owner: Repository owner
            repo: Repository name
            
        Returns:
            README content as string or None if not found
        """
        readme_files = ["README.md", "README.MD", "readme.md", "Readme.md"]
        
        for readme_name in readme_files:
            try:
                content = await self.get_file_content(access_token, owner, repo, readme_name)
                logger.info(f"Found README for {owner}/{repo}: {readme_name}")
                return content
            except Exception as e:
                continue
        
        logger.warning(f"No README found for {owner}/{repo}")
        return None
    
    async def get_top_repos(self, access_token: str, limit: int = 3) -> List[Dict[str, Any]]:
        """
        Get user's top repositories by stars, then by recent update
        
        Args:
            access_token: GitHub OAuth access token
            limit: Number of top repos to return
            
        Returns:
            List of top repositories
        """
        # Get all repos (max 100 to avoid pagination)
        repos = await self.get_user_repos(access_token, per_page=100)
        
        # Sort by stars first, then by update date for ties
        sorted_repos = sorted(
            repos, 
            key=lambda r: (
                r.get("stargazers_count", 0),  # Primary: stars
                r.get("updated_at", "")         # Secondary: recent update
            ), 
            reverse=True
        )
        top_repos = sorted_repos[:limit]
        
        logger.info(f"Selected top {len(top_repos)} repos (stars + recency)")
        return top_repos
    
    def generate_profile_document(
        self, 
        username: str, 
        repos_data: List[Dict[str, Any]]
    ) -> str:
        """
        Generate consolidated markdown document with user's GitHub profile
        
        Args:
            username: GitHub username
            repos_data: List of dicts containing repo info and readme content
            
        Returns:
            Formatted markdown document
        """
        doc = f"""# 👤 Profil GitHub - @{username}

**Dernière mise à jour**: {datetime.utcnow().strftime("%Y-%m-%d")}
**Nombre de projets phares**: {len(repos_data)}

---

"""
        
        for i, repo_data in enumerate(repos_data, 1):
            repo = repo_data["repo"]
            readme = repo_data.get("readme", "")
            
            # Extract metadata
            name = repo.get("name", "Unknown")
            description = repo.get("description", "Pas de description")
            url = repo.get("html_url", "")
            language = repo.get("language", "Non spécifié")
            stars = repo.get("stargazers_count", 0)
            forks = repo.get("forks_count", 0)
            created_at = repo.get("created_at", "")
            updated_at = repo.get("updated_at", "")
            homepage = repo.get("homepage", "")
            topics = repo.get("topics", [])
            
            # Determine role (owner vs contributor)
            is_owner = not repo.get("fork", False)
            role = "Créateur et mainteneur principal" if is_owner else "Contributeur"
            
            doc += f"""## {i}. {name} {'⭐' * min(stars // 5 + 1, 5)}

**Rôle**: {role}
**Description**: {description}
**URL**: {url}
**Langage principal**: {language}
**Métriques**: ⭐ {stars} stars | 🍴 {forks} forks
**Création**: {created_at[:10] if created_at else 'N/A'}
**Dernière mise à jour**: {updated_at[:10] if updated_at else 'N/A'}
"""
            
            if homepage:
                doc += f"**Site web**: {homepage}\n"
            
            if topics:
                doc += f"**Technologies/Topics**: {', '.join(topics)}\n"
            
            doc += "\n### README\n\n"
            
            if readme:
                doc += readme
            else:
                doc += "*Pas de README disponible*"
            
            doc += "\n\n---\n\n"
        
        # Add summary section
        doc += f"""## 📊 Résumé des Compétences Techniques

**Langages principaux**: {', '.join(set(r['repo'].get('language', 'N/A') for r in repos_data if r['repo'].get('language')))}

**Projets avec le plus d'impact**:
"""
        for repo_data in repos_data:
            repo = repo_data["repo"]
            doc += f"- **{repo['name']}**: {repo.get('stargazers_count', 0)} ⭐\n"
        
        logger.info(f"Generated profile document for @{username} ({len(doc)} chars)")
        return doc
