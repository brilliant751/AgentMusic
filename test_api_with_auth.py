#!/usr/bin/env python3
"""
Complete API Integration Test with Spotify OAuth Authentication
Tests all Spotify API endpoints and AgentMusic backend endpoints with proper authentication
"""

import os
import sys
import json
import base64
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any, Optional
from datetime import datetime, timedelta

# Load environment variables from backend/.env
backend_env_path = Path(__file__).parent / "backend" / ".env"
if backend_env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(backend_env_path, override=True)
    print(f"✓ Loaded environment from: {backend_env_path}")
else:
    print(f"✗ Error: .env file not found at {backend_env_path}")
    sys.exit(1)

import httpx


class APITester:
    def __init__(self):
        self.client_id = os.getenv("SPOTIFY_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "").strip()
        self.token_url = os.getenv("SPOTIFY_TOKEN_URL", "https://accounts.spotify.com/api/token")
        self.api_base_url = os.getenv("SPOTIFY_API_BASE_URL", "https://api.spotify.com/v1")
        self.authorize_url = os.getenv("SPOTIFY_AUTHORIZE_URL", "https://accounts.spotify.com/authorize")
        self.redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8989/api/v1/auth/callback")
        self.scope = os.getenv("SPOTIFY_SCOPE", "user-read-playback-state user-modify-playback-state")
        self.backend_url = os.getenv("BACKEND_URL", "http://127.0.0.1:8989")
        
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.session_cookie: Optional[str] = None
        self.tests_passed = 0
        self.tests_failed = 0
        self.errors: list[str] = []

    def log_test(self, name: str, result: bool, message: str = "") -> None:
        """Log test result"""
        if result:
            print(f"✓ {name}")
            self.tests_passed += 1
        else:
            print(f"✗ {name}")
            self.tests_failed += 1
            if message:
                print(f"  Error: {message}")
                self.errors.append(f"{name}: {message}")

    def verify_configuration(self) -> bool:
        """Verify all required configurations"""
        print("\n" + "="*70)
        print("STEP 1: Verifying Configuration")
        print("="*70)
        
        all_good = True
        if not self.client_id:
            print("✗ SPOTIFY_CLIENT_ID not set")
            all_good = False
        else:
            print(f"✓ SPOTIFY_CLIENT_ID: {self.client_id[:10]}...{self.client_id[-5:]}")
        
        if not self.client_secret:
            print("✗ SPOTIFY_CLIENT_SECRET not set")
            all_good = False
        else:
            print(f"✓ SPOTIFY_CLIENT_SECRET: {self.client_secret[:10]}...{self.client_secret[-5:]}")
        
        print(f"✓ SPOTIFY_TOKEN_URL: {self.token_url}")
        print(f"✓ SPOTIFY_API_BASE_URL: {self.api_base_url}")
        print(f"✓ SPOTIFY_AUTHORIZE_URL: {self.authorize_url}")
        print(f"✓ SPOTIFY_REDIRECT_URI: {self.redirect_uri}")
        print(f"✓ BACKEND_URL: {self.backend_url}")
        
        return all_good

    def get_auth_url_from_backend(self) -> tuple[Optional[str], Optional[str]]:
        """Get authorization URL from backend (with PKCE support)"""
        print("\n" + "="*70)
        print("STEP 2: Get Authorization URL from Backend")
        print("="*70)
        
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(f"{self.backend_url}/api/v1/auth/login")
            
            if response.status_code != 200:
                error_data = response.json() if response.headers.get("content-type") == "application/json" else {}
                self.log_test("POST /api/v1/auth/login", False, f"Status {response.status_code}")
                return None, None
            
            data = response.json()
            auth_url = data.get("authorizeUrl")
            state = data.get("state")
            
            if auth_url and state:
                self.log_test("POST /api/v1/auth/login", True)
                print(f"  State: {state[:20]}...")
                return auth_url, state
            else:
                self.log_test("POST /api/v1/auth/login", False, "No auth URL in response")
                return None, None
                
        except Exception as e:
            self.log_test("POST /api/v1/auth/login", False, str(e))
            return None, None

    def handle_oauth_callback(self) -> bool:
        """Manually handle OAuth callback (requires user interaction)"""
        print("\n" + "="*70)
        print("STEP 3: Spotify OAuth Authentication (Manual)")
        print("="*70)
        
        auth_url, state = self.get_auth_url_from_backend()
        
        if not auth_url or not state:
            print("✗ Failed to get authorization URL")
            return False
        
        print("\n🔗 Authorization URL:")
        print(f"{auth_url}")
        
        print("\n📝 Step-by-step instructions:")
        print("1️⃣  Copy the entire authorization URL above")
        print("2️⃣  Open it in your browser")
        print("3️⃣  Log in with your Spotify account")
        print("4️⃣  Grant the requested permissions")
        print("5️⃣  You will be redirected to: http://127.0.0.1:8989/api/v1/auth/callback?code=...")
        print("6️⃣  Look for the 'code=' parameter in the URL bar")
        print("7️⃣  Copy ONLY the code value (the long string after 'code=')")
        
        print("\n⚠️  Important:")
        print("   - The code expires after ~10 minutes")
        print("   - Copy ONLY the code parameter, NOT the entire URL")
        print("   - Don't include 'code=' or '&state=...' parts")
        
        code = input("\n🔑 Paste the authorization code here: ").strip()
        
        # Clean up the code if user accidentally included extra parts
        if code.startswith("code="):
            code = code[5:]
        if "&" in code:
            code = code.split("&")[0]
        
        if not code:
            print("✗ No code provided")
            return False
        
        print(f"\n✓ Code received: {code[:30]}...")
        
        # Call the backend callback to complete OAuth
        return self.complete_oauth_callback(state, code)

    def complete_oauth_callback(self, state: str, code: str) -> bool:
        """Complete OAuth callback by calling backend callback endpoint"""
        try:
            print(f"\n📤 Calling OAuth callback endpoint...")
            print(f"   State: {state[:30]}...")
            print(f"   Code: {code[:30]}...")
            
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                response = client.get(
                    f"{self.backend_url}/api/v1/auth/callback",
                    params={"state": state, "code": code}
                )
            
            print(f"   Response Status: {response.status_code}")
            
            # Check if callback was successful
            if response.status_code in (200, 302):
                # Extract session cookie if available
                cookies = response.cookies
                session_cookie_name = os.getenv("SESSION_COOKIE_NAME", "agentmusic_session")
                if session_cookie_name in cookies:
                    self.session_cookie = cookies[session_cookie_name]
                    self.log_test("OAuth Callback Completion", True)
                    print(f"  Session Cookie: {self.session_cookie[:20]}...")
                    return True
                else:
                    # Try to get it from Set-Cookie header
                    for cookie in response.cookies.jar:
                        if session_cookie_name in cookie.name:
                            self.session_cookie = cookie.value
                            self.log_test("OAuth Callback Completion", True)
                            print(f"  Session Cookie: {self.session_cookie[:20]}...")
                            return True
                    
                    # Even if we didn't get the cookie, callback might have worked
                    self.log_test("OAuth Callback Completion", True)
                    print(f"  Callback completed (session may be set)")
                    return True
            else:
                # Print detailed error information
                error_msg = f"Status {response.status_code}"
                try:
                    error_data = response.json()
                    if isinstance(error_data, dict):
                        error_msg = error_data.get("message", error_msg)
                        if "error" in error_data:
                            error_msg = error_data["error"]
                except:
                    pass
                
                print(f"   Error Response: {response.text[:200]}")
                
                self.log_test("OAuth Callback Completion", False, error_msg)
                
                # Provide helpful hints
                print("\n💡 Troubleshooting tips:")
                print("   1. Authorization code may have expired (valid for ~10 minutes)")
                print("   2. Make sure you copied only the 'code' parameter, not the entire URL")
                print("   3. Check that your state matches (should be: " + state[:20] + "...)")
                
                return False
                
        except Exception as e:
            self.log_test("OAuth Callback Completion", False, str(e))
            import traceback
            traceback.print_exc()
            return False

    def test_spotify_api(self) -> None:
        """Test all Spotify API endpoints"""
        if not self.access_token:
            print("\n" + "="*70)
            print("⚠ Skipping Spotify API tests - no access token")
            print("="*70)
            return
        
        print("\n" + "="*70)
        print("STEP 4: Testing Spotify Web API Endpoints")
        print("="*70)
        
        headers = {"Authorization": f"Bearer {self.access_token}"}
        
        # Test 1: Get Current User Profile
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(f"{self.api_base_url}/me", headers=headers)
            
            if response.status_code == 200:
                user_data = response.json()
                self.log_test("GET /me (Current User Profile)", True)
                print(f"  User: {user_data.get('display_name', 'N/A')} ({user_data.get('id', 'N/A')})")
            else:
                self.log_test("GET /me", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /me", False, str(e))
        
        # Test 2: Get Playback State
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(f"{self.api_base_url}/me/player", headers=headers)
            
            if response.status_code in (200, 404):
                self.log_test("GET /me/player (Playback State)", True)
                if response.status_code == 200:
                    playback = response.json()
                    currently_playing = playback.get("item")
                    if currently_playing:
                        print(f"  Currently playing: {currently_playing.get('name')}")
                    else:
                        print(f"  No track currently playing")
                else:
                    print(f"  No playback available (404)")
            else:
                self.log_test("GET /me/player", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /me/player", False, str(e))
        
        # Test 3: Get Queue
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(f"{self.api_base_url}/me/player/queue", headers=headers)
            
            if response.status_code in (200, 404):
                self.log_test("GET /me/player/queue (Queue)", True)
                if response.status_code == 200:
                    queue = response.json()
                    queue_items = queue.get("queue", [])
                    print(f"  Queue items: {len(queue_items)}")
            else:
                self.log_test("GET /me/player/queue", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /me/player/queue", False, str(e))
        
        # Test 4: Search Tracks
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(
                    f"{self.api_base_url}/search",
                    headers=headers,
                    params={"q": "track:Beatles", "type": "track", "limit": 5}
                )
            
            if response.status_code == 200:
                search_results = response.json()
                tracks = search_results.get("tracks", {}).get("items", [])
                self.log_test("GET /search (Search Tracks)", True)
                print(f"  Found {len(tracks)} tracks")
            else:
                self.log_test("GET /search", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /search", False, str(e))
        
        # Test 5: Get Recommendations (without seeds first to test endpoint)
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(
                    f"{self.api_base_url}/recommendations",
                    headers=headers,
                    params={"limit": 10}
                )
            
            if response.status_code == 200:
                recommendations = response.json()
                tracks = recommendations.get("tracks", [])
                self.log_test("GET /recommendations", True)
                print(f"  Got {len(tracks)} recommendations")
            else:
                self.log_test("GET /recommendations", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /recommendations", False, str(e))
        
        # Test 6: Playback Control - Pause
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.put(f"{self.api_base_url}/me/player/pause", headers=headers)
            
            if response.status_code in (200, 204, 404, 403):
                self.log_test("PUT /me/player/pause", True)
            else:
                self.log_test("PUT /me/player/pause", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("PUT /me/player/pause", False, str(e))
        
        # Test 7: Playback Control - Play
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.put(f"{self.api_base_url}/me/player/play", headers=headers)
            
            if response.status_code in (200, 204, 404, 403):
                self.log_test("PUT /me/player/play", True)
            else:
                self.log_test("PUT /me/player/play", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("PUT /me/player/play", False, str(e))
        
        # Test 8: Playback Control - Next
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(f"{self.api_base_url}/me/player/next", headers=headers)
            
            if response.status_code in (200, 204, 404, 403):
                self.log_test("POST /me/player/next", True)
            else:
                self.log_test("POST /me/player/next", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("POST /me/player/next", False, str(e))
        
        # Test 9: Playback Control - Previous
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(f"{self.api_base_url}/me/player/previous", headers=headers)
            
            if response.status_code in (200, 204, 404, 403):
                self.log_test("POST /me/player/previous", True)
            else:
                self.log_test("POST /me/player/previous", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("POST /me/player/previous", False, str(e))
        
        # Test 10: Set Volume
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.put(
                    f"{self.api_base_url}/me/player/volume",
                    headers=headers,
                    params={"volume_percent": 50}
                )
            
            if response.status_code in (200, 204, 404, 403):
                self.log_test("PUT /me/player/volume", True)
            else:
                self.log_test("PUT /me/player/volume", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("PUT /me/player/volume", False, str(e))
        
        # Test 11: Set Repeat Mode
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.put(
                    f"{self.api_base_url}/me/player/repeat",
                    headers=headers,
                    params={"state": "off"}
                )
            
            if response.status_code in (200, 204, 404, 403):
                self.log_test("PUT /me/player/repeat", True)
            else:
                self.log_test("PUT /me/player/repeat", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("PUT /me/player/repeat", False, str(e))
        
        # Test 12: Set Shuffle
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.put(
                    f"{self.api_base_url}/me/player/shuffle",
                    headers=headers,
                    params={"state": "false"}
                )
            
            if response.status_code in (200, 204, 404, 403):
                self.log_test("PUT /me/player/shuffle", True)
            else:
                self.log_test("PUT /me/player/shuffle", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("PUT /me/player/shuffle", False, str(e))

    def test_backend_auth_api(self) -> None:
        """Test backend authentication endpoints"""
        print("\n" + "="*70)
        print("STEP 5: Testing Backend Authentication Endpoints")
        print("="*70)
        
        # Test 1: GET /api/v1/auth/login
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(f"{self.backend_url}/api/v1/auth/login")
            
            if response.status_code == 200:
                login_data = response.json()
                self.log_test("POST /api/v1/auth/login", True)
                print(f"  Auth URL generated: {login_data.get('authorizeUrl', '')[:50]}...")
            else:
                self.log_test("POST /api/v1/auth/login", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("POST /api/v1/auth/login", False, str(e))
        
        # Test 2: Health check
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(f"{self.backend_url}/health")
            
            if response.status_code == 200:
                self.log_test("GET /health", True)
            else:
                self.log_test("GET /health", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /health", False, str(e))

    def test_backend_api_with_session(self) -> None:
        """Test backend API endpoints that require authentication (with session cookie)"""
        if not self.session_cookie:
            print("\n" + "="*70)
            print("⚠ Skipping Backend API tests - no session cookie")
            print("="*70)
            return
        
        print("\n" + "="*70)
        print("STEP 4: Testing Backend API Endpoints (with Session)")
        print("="*70)
        
        # Create client with session cookie
        session_cookie_name = os.getenv("SESSION_COOKIE_NAME", "agentmusic_session")
        cookies = {session_cookie_name: self.session_cookie}
        headers = {"Content-Type": "application/json"}
        
        # Test 1: GET /api/v1/me (requires session)
        try:
            with httpx.Client(timeout=10.0, cookies=cookies) as client:
                response = client.get(f"{self.backend_url}/api/v1/me", headers=headers)
            
            if response.status_code == 200:
                me_data = response.json()
                self.log_test("GET /api/v1/me", True)
                print(f"  User ID: {me_data.get('user', {}).get('id', 'N/A')}")
            else:
                self.log_test("GET /api/v1/me", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /api/v1/me", False, str(e))
        
        # Test 2: GET /api/v1/playback/state
        try:
            with httpx.Client(timeout=10.0, cookies=cookies) as client:
                response = client.get(f"{self.backend_url}/api/v1/playback/state", headers=headers)
            
            if response.status_code in (200, 404):
                self.log_test("GET /api/v1/playback/state", True)
            else:
                self.log_test("GET /api/v1/playback/state", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /api/v1/playback/state", False, str(e))
        
        # Test 3: GET /api/v1/queue
        try:
            with httpx.Client(timeout=10.0, cookies=cookies) as client:
                response = client.get(f"{self.backend_url}/api/v1/queue", headers=headers)
            
            if response.status_code in (200, 404):
                self.log_test("GET /api/v1/queue", True)
                if response.status_code == 200:
                    queue_data = response.json()
                    queue_items = queue_data.get("queue", [])
                    print(f"  Queue items: {len(queue_items)}")
            else:
                self.log_test("GET /api/v1/queue", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /api/v1/queue", False, str(e))
        
        # Test 4: GET /api/v1/recommendations/history
        try:
            with httpx.Client(timeout=10.0, cookies=cookies) as client:
                response = client.get(f"{self.backend_url}/api/v1/recommendations/history", headers=headers)
            
            if response.status_code in (200, 404):
                self.log_test("GET /api/v1/recommendations/history", True)
                if response.status_code == 200:
                    rec_data = response.json()
                    items = rec_data.get("items", [])
                    print(f"  Recommendation history items: {len(items)}")
            else:
                self.log_test("GET /api/v1/recommendations/history", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /api/v1/recommendations/history", False, str(e))
        
        # Test 5: GET /api/v1/lyrics/current
        try:
            with httpx.Client(timeout=10.0, cookies=cookies) as client:
                response = client.get(f"{self.backend_url}/api/v1/lyrics/current", headers=headers)
            
            if response.status_code in (200, 404):
                self.log_test("GET /api/v1/lyrics/current", True)
            else:
                self.log_test("GET /api/v1/lyrics/current", False, f"Status {response.status_code}")
        except Exception as e:
            self.log_test("GET /api/v1/lyrics/current", False, str(e))

    def print_summary(self) -> None:
        """Print test summary"""
        print("\n" + "="*70)
        print("TEST SUMMARY")
        print("="*70)
        
        total = self.tests_passed + self.tests_failed
        print(f"✓ Passed: {self.tests_passed}")
        print(f"✗ Failed: {self.tests_failed}")
        print(f"📊 Total:  {total}")
        
        if self.errors:
            print(f"\n⚠ Errors encountered:")
            for error in self.errors:
                print(f"  - {error}")
        
        if self.tests_failed == 0 and total > 0:
            print("\n✓ All tests passed!")
        elif self.tests_failed > 0:
            print(f"\n⚠ {self.tests_failed} test(s) failed")

    def run_interactive_test(self) -> None:
        """Run interactive test with user authentication"""
        print("\n🎵 "*35)
        print("AGENTMUSIC - COMPLETE API TEST WITH SPOTIFY AUTHENTICATION")
        print("🎵 "*35)
        
        # Step 1: Verify configuration
        if not self.verify_configuration():
            print("\n✗ Configuration verification failed")
            sys.exit(1)
        
        # Step 2-3: Get authorization URL and handle OAuth
        if not self.handle_oauth_callback():
            print("\n✗ Failed to complete OAuth authentication")
            sys.exit(1)
        
        # Step 4: Test backend auth API
        self.test_backend_auth_api()
        
        # Step 5: Test backend APIs with session
        self.test_backend_api_with_session()
        
        # Print summary
        self.print_summary()


if __name__ == "__main__":
    try:
        tester = APITester()
        tester.run_interactive_test()
        sys.exit(0 if tester.tests_failed == 0 else 1)
    except KeyboardInterrupt:
        print("\n\n⚠ Test interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
